"""
Token verifikasi email — stateless, ditandatangani dengan SECRET_KEY.

Payload menyimpan id user + fingerprint dari (email, password hash, status
verifikasi). Akibatnya token otomatis tidak berlaku lagi jika:
  - email sudah terverifikasi (token sekali pakai),
  - password diganti (mis. pendaftaran ulang dengan password baru),
  - email user berubah,
  - umurnya melewati settings.EMAIL_VERIFICATION_MAX_AGE.
"""
from django.conf import settings
from django.core import signing
from django.utils.crypto import constant_time_compare, salted_hmac

from .models import CustomUser

_SALT = 'apps.users.email-verification'


def _fingerprint(user: CustomUser) -> str:
    value = f'{user.pk}|{user.email}|{user.password}|{int(user.email_verified)}'
    return salted_hmac(_SALT, value).hexdigest()[:24]


def make_email_verification_token(user: CustomUser) -> str:
    return signing.dumps({'u': user.pk, 'h': _fingerprint(user)}, salt=_SALT, compress=True)


def check_email_verification_token(token: str):
    """Return (user, error_code). error_code: None | 'expired' | 'invalid'."""
    try:
        data = signing.loads(token, salt=_SALT, max_age=settings.EMAIL_VERIFICATION_MAX_AGE)
    except signing.SignatureExpired:
        return None, 'expired'
    except signing.BadSignature:
        return None, 'invalid'

    if not isinstance(data, dict):
        return None, 'invalid'
    user = CustomUser.objects.filter(pk=data.get('u')).first()
    if user is None or not constant_time_compare(str(data.get('h', '')), _fingerprint(user)):
        return None, 'invalid'
    return user, None
