import re
from unittest import mock
from urllib.parse import parse_qs, urlparse

from django.core import mail, signing
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .google import GoogleAuthError
from .models import CustomUser
from .tokens import make_email_verification_token

PASSWORD = 'Statistika#2026'


def token_from_mail(message) -> str:
    url = re.search(r'https?://\S+/verifikasi-email/\?token=\S+', message.body).group(0)
    return parse_qs(urlparse(url).query)['token'][0]


@override_settings(FRONTEND_URL='https://aji-institute.com', GOOGLE_CLIENT_ID='test-client-id')
class AuthTestBase(TestCase):
    def setUp(self):
        cache.clear()  # reset throttle counters
        self.client = APIClient()

    def register(self, email='budi@example.com', password=PASSWORD, name='Budi Santoso'):
        return self.client.post('/api/auth/register/',
                                {'email': email, 'name': name, 'password': password}, format='json')

    def login(self, email='budi@example.com', password=PASSWORD):
        return self.client.post('/api/auth/login/', {'email': email, 'password': password}, format='json')

    def verify(self, token):
        return self.client.post('/api/auth/verify-email/', {'token': token}, format='json')


class RegistrationFlowTests(AuthTestBase):
    def test_register_sends_email_and_returns_no_tokens(self):
        res = self.register(email='Budi@Example.com')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertNotIn('access', res.data)
        self.assertTrue(res.data['email_sent'])

        user = CustomUser.objects.get()
        self.assertEqual(user.email, 'budi@example.com')  # dinormalisasi
        self.assertFalse(user.email_verified)

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['budi@example.com'])
        self.assertIn('https://aji-institute.com/verifikasi-email/?token=', mail.outbox[0].body)

    def test_full_flow_register_verify_login(self):
        self.register()
        res = self.login()
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.data['code'], 'email_not_verified')

        res = self.verify(token_from_mail(mail.outbox[0]))
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIn('access', res.data)
        self.assertTrue(res.data['user']['email_verified'])

        res = self.login(email='BUDI@example.com')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIn('refresh', res.data)

        me = self.client.get('/api/auth/me/', HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data['email'], 'budi@example.com')

    def test_token_is_single_use(self):
        self.register()
        token = token_from_mail(mail.outbox[0])
        self.assertEqual(self.verify(token).status_code, 200)
        res = self.verify(token)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data['code'], 'token_invalid')

    def test_tampered_token_rejected(self):
        self.register()
        token = token_from_mail(mail.outbox[0])
        res = self.verify(token[:-2] + ('AA' if token[-2:] != 'AA' else 'BB'))
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data['code'], 'token_invalid')
        self.assertFalse(CustomUser.objects.get().email_verified)

    def test_expired_token_rejected(self):
        self.register()
        token = token_from_mail(mail.outbox[0])
        with mock.patch('apps.users.tokens.signing.loads', side_effect=signing.SignatureExpired('old')):
            res = self.verify(token)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data['code'], 'token_expired')

    def test_wrong_password_on_unverified_does_not_leak_status(self):
        self.register()
        res = self.login(password='salah-password-123')
        self.assertEqual(res.status_code, 400)
        self.assertNotIn('code', res.data)

    def test_weak_password_rejected(self):
        res = self.register(password='12345678')
        self.assertEqual(res.status_code, 400)
        self.assertIn('password', res.data)
        self.assertFalse(CustomUser.objects.exists())

    def test_duplicate_verified_email_rejected(self):
        CustomUser.objects.create_user(email='budi@example.com', name='Budi', password=PASSWORD,
                                       email_verified=True)
        res = self.register(email='BUDI@example.com')
        self.assertEqual(res.status_code, 400)
        self.assertIn('email', res.data)
        self.assertEqual(len(mail.outbox), 0)

    def test_reregister_unverified_replaces_password_and_invalidates_old_link(self):
        self.register(password='Attacker#Pass99')
        old_token = token_from_mail(mail.outbox[0])
        self.register(password=PASSWORD, name='Budi Asli')
        new_token = token_from_mail(mail.outbox[1])
        self.assertEqual(CustomUser.objects.count(), 1)

        self.assertEqual(self.verify(old_token).status_code, 400)
        self.assertEqual(self.verify(new_token).status_code, 200)
        self.assertEqual(self.login(password='Attacker#Pass99').status_code, 400)
        self.assertEqual(self.login().status_code, 200)

    def test_resend_verification(self):
        self.register()
        res = self.client.post('/api/auth/resend-verification/', {'email': 'budi@example.com'}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(mail.outbox), 2)
        # Token lama dan baru sama-sama valid sampai salah satu dipakai
        self.assertEqual(self.verify(token_from_mail(mail.outbox[1])).status_code, 200)

    def test_resend_unknown_email_same_response(self):
        res = self.client.post('/api/auth/resend-verification/', {'email': 'nobody@example.com'}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_resend_is_throttled(self):
        self.register()
        codes = [self.client.post('/api/auth/resend-verification/', {'email': 'budi@example.com'},
                                  format='json').status_code for _ in range(7)]
        self.assertIn(429, codes)

    def test_me_cannot_change_email(self):
        user = CustomUser.objects.create_user(email='budi@example.com', name='Budi', password=PASSWORD,
                                              email_verified=True)
        access = self.login().data['access']
        res = self.client.patch('/api/auth/me/', {'email': 'lain@example.com', 'name': 'Budi Baru'},
                                format='json', HTTP_AUTHORIZATION=f'Bearer {access}')
        self.assertEqual(res.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.email, 'budi@example.com')
        self.assertEqual(user.name, 'Budi Baru')

    def test_token_invalid_after_email_change(self):
        user = CustomUser.objects.create_user(email='budi@example.com', name='Budi', password=PASSWORD)
        token = make_email_verification_token(user)
        user.email = 'lain@example.com'
        user.save()
        self.assertEqual(self.verify(token).status_code, 400)


def google_claims(**overrides):
    claims = {
        'iss': 'https://accounts.google.com',
        'aud': 'test-client-id',
        'sub': '1234567890',
        'email': 'siti@gmail.com',
        'email_verified': True,
        'name': 'Siti Aminah',
    }
    claims.update(overrides)
    return claims


class GoogleLoginTests(AuthTestBase):
    def google(self, claims=None, side_effect=None):
        target = 'apps.users.views.verify_google_credential'
        kwargs = {'side_effect': side_effect} if side_effect else {'return_value': claims or google_claims()}
        with mock.patch(target, **kwargs):
            return self.client.post('/api/auth/google/', {'credential': 'fake.jwt.token'}, format='json')

    def test_creates_new_verified_user(self):
        res = self.google()
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data['created'])
        self.assertIn('access', res.data)
        user = CustomUser.objects.get()
        self.assertEqual(user.google_sub, '1234567890')
        self.assertEqual(user.name, 'Siti Aminah')
        self.assertTrue(user.email_verified)
        self.assertFalse(user.has_usable_password())
        self.assertFalse(res.data['user']['has_password'])

    def test_second_login_finds_same_user(self):
        self.google()
        res = self.google(google_claims(email='siti.baru@gmail.com'))  # email Google berubah, sub sama
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.data['created'])
        self.assertEqual(CustomUser.objects.count(), 1)

    def test_links_existing_verified_account_keeps_password(self):
        CustomUser.objects.create_user(email='siti@gmail.com', name='Siti', password=PASSWORD,
                                       email_verified=True)
        res = self.google()
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.data['created'])
        user = CustomUser.objects.get()
        self.assertEqual(user.google_sub, '1234567890')
        self.assertTrue(user.check_password(PASSWORD))

    def test_links_unverified_account_and_kills_preset_password(self):
        # Penyerang mendaftarkan email korban lebih dulu
        self.register(email='siti@gmail.com', password='Attacker#Pass99')
        res = self.google()
        self.assertEqual(res.status_code, 200)
        user = CustomUser.objects.get()
        self.assertTrue(user.email_verified)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(self.login(email='siti@gmail.com', password='Attacker#Pass99').status_code, 400)
        # Link verifikasi lama juga mati
        self.assertEqual(self.verify(token_from_mail(mail.outbox[0])).status_code, 400)

    def test_invalid_token_rejected(self):
        res = self.google(side_effect=GoogleAuthError('bad'))
        self.assertEqual(res.status_code, 400)
        self.assertFalse(CustomUser.objects.exists())

    def test_inactive_user_rejected(self):
        CustomUser.objects.create_user(email='siti@gmail.com', name='Siti', password=PASSWORD,
                                       email_verified=True, is_active=False)
        res = self.google()
        self.assertEqual(res.status_code, 403)

    def test_google_user_cannot_register_with_password(self):
        self.google()
        res = self.register(email='siti@gmail.com')
        self.assertEqual(res.status_code, 400)


class GoogleVerifierTests(TestCase):
    """Uji verify_google_credential sendiri (library google-auth di-mock)."""

    @override_settings(GOOGLE_CLIENT_ID='')
    def test_not_configured(self):
        from .google import verify_google_credential
        with self.assertRaises(GoogleAuthError) as ctx:
            verify_google_credential('x')
        self.assertEqual(ctx.exception.code, 'google_not_configured')

    @override_settings(GOOGLE_CLIENT_ID='test-client-id')
    def test_rejects_unverified_google_email(self):
        from .google import verify_google_credential
        with mock.patch('google.oauth2.id_token.verify_oauth2_token',
                        return_value=google_claims(email_verified=False)):
            with self.assertRaises(GoogleAuthError) as ctx:
                verify_google_credential('x')
        self.assertEqual(ctx.exception.code, 'google_email_unverified')

    @override_settings(GOOGLE_CLIENT_ID='test-client-id')
    def test_rejects_bad_signature_or_audience(self):
        from .google import verify_google_credential
        with mock.patch('google.oauth2.id_token.verify_oauth2_token', side_effect=ValueError('Wrong audience')):
            with self.assertRaises(GoogleAuthError) as ctx:
                verify_google_credential('x')
        self.assertEqual(ctx.exception.code, 'google_invalid')

    @override_settings(GOOGLE_CLIENT_ID='test-client-id')
    def test_passes_client_id_as_audience(self):
        from .google import verify_google_credential
        with mock.patch('google.oauth2.id_token.verify_oauth2_token', return_value=google_claims()) as m:
            verify_google_credential('cred')
        self.assertEqual(m.call_args.args[0], 'cred')
        self.assertEqual(m.call_args.args[2], 'test-client-id')


def reset_params_from_mail(message) -> dict:
    url = re.search(r'https?://\S+/reset-password/\?\S+', message.body).group(0)
    q = parse_qs(urlparse(url).query)
    return {'uid': q['uid'][0], 'token': q['token'][0]}


class PasswordResetTests(AuthTestBase):
    NEW_PASSWORD = 'Regresi#Linear2027'

    def request_reset(self, email='budi@example.com'):
        return self.client.post('/api/auth/password/reset/', {'email': email}, format='json')

    def confirm(self, params, password=None):
        return self.client.post('/api/auth/password/reset/confirm/',
                                {**params, 'new_password': password or self.NEW_PASSWORD}, format='json')

    def make_user(self, **kw):
        defaults = dict(email='budi@example.com', name='Budi', password=PASSWORD, email_verified=True)
        defaults.update(kw)
        return CustomUser.objects.create_user(**defaults)

    def test_full_reset_flow(self):
        self.make_user()
        res = self.request_reset(email='BUDI@example.com')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('https://aji-institute.com/reset-password/?uid=', mail.outbox[0].body)

        res = self.confirm(reset_params_from_mail(mail.outbox[0]))
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIn('access', res.data)

        self.assertEqual(self.login(password=PASSWORD).status_code, 400)
        self.assertEqual(self.login(password=self.NEW_PASSWORD).status_code, 200)

    def test_link_is_single_use(self):
        self.make_user()
        self.request_reset()
        params = reset_params_from_mail(mail.outbox[0])
        self.assertEqual(self.confirm(params).status_code, 200)
        res = self.confirm(params, password='Another#Pass2028')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data['code'], 'token_invalid')

    def test_unknown_email_same_response_no_mail(self):
        res = self.request_reset(email='nobody@example.com')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_inactive_user_gets_no_mail(self):
        self.make_user(is_active=False)
        self.assertEqual(self.request_reset().status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_tampered_token_and_uid_rejected(self):
        self.make_user()
        self.request_reset()
        params = reset_params_from_mail(mail.outbox[0])
        self.assertEqual(self.confirm({**params, 'token': params['token'][:-1] + 'x'}).data['code'], 'token_invalid')
        self.assertEqual(self.confirm({**params, 'uid': 'garbage'}).data['code'], 'token_invalid')
        self.assertTrue(CustomUser.objects.get().check_password(PASSWORD))

    def test_weak_new_password_rejected_and_link_still_usable(self):
        self.make_user()
        self.request_reset()
        params = reset_params_from_mail(mail.outbox[0])
        res = self.confirm(params, password='12345678')
        self.assertEqual(res.status_code, 400)
        self.assertIn('new_password', res.data)
        self.assertEqual(self.confirm(params).status_code, 200)

    def test_reset_verifies_unverified_account(self):
        self.register()  # belum diverifikasi
        verify_token = token_from_mail(mail.outbox[0])
        self.request_reset()
        res = self.confirm(reset_params_from_mail(mail.outbox[1]))
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data['user']['email_verified'])
        # Link verifikasi lama tidak berlaku lagi (password berubah)
        self.assertEqual(self.verify(verify_token).status_code, 400)

    def test_google_only_user_can_create_password(self):
        user = CustomUser(email='siti@gmail.com', name='Siti', google_sub='123', email_verified=True)
        user.set_unusable_password()
        user.save()
        self.request_reset(email='siti@gmail.com')
        self.assertIn('Buat password', mail.outbox[0].subject)
        res = self.confirm(reset_params_from_mail(mail.outbox[0]))
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data['user']['has_password'])
        self.assertEqual(self.login(email='siti@gmail.com', password=self.NEW_PASSWORD).status_code, 200)

    def test_request_is_throttled(self):
        self.make_user()
        codes = [self.request_reset().status_code for _ in range(7)]
        self.assertIn(429, codes)


class AdminUserFormTests(TestCase):
    def test_admin_can_add_user(self):
        admin_user = CustomUser.objects.create_superuser(email='admin@example.com', name='Admin', password=PASSWORD)
        self.client.force_login(admin_user)
        res = self.client.get('/admin/users/customuser/add/')
        self.assertEqual(res.status_code, 200)
        res = self.client.post('/admin/users/customuser/add/', {
            'email': 'baru@example.com', 'name': 'User Baru',
            'password1': PASSWORD, 'password2': PASSWORD, 'role': 'student',
        })
        self.assertEqual(res.status_code, 302, res.content[:2000])
        self.assertTrue(CustomUser.objects.get(email='baru@example.com').check_password(PASSWORD))


class CopySqliteToMysqlCommandTests(TestCase):
    def test_refuses_when_default_db_is_not_mysql(self):
        from django.db import connection
        if connection.vendor == 'mysql':
            self.skipTest('hanya relevan saat default DB bukan MySQL')
        from django.core.management import call_command
        from django.core.management.base import CommandError
        with self.assertRaisesMessage(CommandError, 'bukan MySQL'):
            call_command('copy_sqlite_to_mysql', '--dry-run')


class DataMigrationTests(TestCase):
    def test_superuser_created_verified(self):
        u = CustomUser.objects.create_superuser(email='a@example.com', name='A', password=PASSWORD)
        self.assertTrue(u.email_verified)
