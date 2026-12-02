import logging
from html import escape
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMultiAlternatives
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .tokens import make_email_verification_token

logger = logging.getLogger(__name__)

SIGNATURE_TEXT = 'Salam,\nTim Aji Institute\nPT. Amanah Jñāna Insani'


def _send(user, *, subject, intro, button, url, note, kind) -> bool:
    """Kirim email transaksional dengan satu tombol aksi. Return False jika gagal."""
    name = user.name or user.email
    text = f'Halo {name},\n\n{intro}\n\n{url}\n\n{note}\n\n{SIGNATURE_TEXT}'
    html = f"""\
<div style="font-family:Arial,Helvetica,sans-serif;max-width:520px;margin:0 auto;color:#1f2937">
  <h2 style="color:#162660;margin-bottom:4px">Aji Institute</h2>
  <p>Halo {escape(name)},</p>
  <p>{escape(intro)}</p>
  <p style="margin:28px 0">
    <a href="{escape(url)}" style="background:#162660;color:#fff;padding:12px 22px;border-radius:8px;text-decoration:none;font-weight:bold">
      {escape(button)}
    </a>
  </p>
  <p style="font-size:13px;color:#6b7280">Atau salin link ini ke browser:<br>
    <a href="{escape(url)}" style="color:#2E6DB4;word-break:break-all">{escape(url)}</a></p>
  <p style="font-size:13px;color:#6b7280">{escape(note)}</p>
  <hr style="border:none;border-top:1px solid #e5e7eb;margin:24px 0">
  <p style="font-size:12px;color:#9ca3af">Aji Institute by PT. Amanah Jñāna Insani</p>
</div>"""

    msg = EmailMultiAlternatives(
        subject=subject,
        body=text,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[user.email],
        reply_to=[settings.EMAIL_REPLY_TO] if settings.EMAIL_REPLY_TO else None,
    )
    msg.attach_alternative(html, 'text/html')
    try:
        msg.send(fail_silently=False)
        return True
    except Exception:
        logger.exception('Gagal mengirim email %s ke user id=%s', kind, user.pk)
        return False


# ─── Verifikasi email ─────────────────────────────────────────
def build_verification_url(user) -> str:
    token = make_email_verification_token(user)
    return f"{settings.FRONTEND_URL}/verifikasi-email/?{urlencode({'token': token})}"


def send_verification_email(user) -> bool:
    hours = settings.EMAIL_VERIFICATION_MAX_AGE // 3600
    return _send(
        user,
        subject='Konfirmasi email akun Aji Institute Anda',
        intro='Terima kasih telah mendaftar di Aji Institute. '
              'Klik tombol di bawah untuk mengonfirmasi alamat email Anda.',
        button='Konfirmasi Email',
        url=build_verification_url(user),
        note=f'Link berlaku {hours} jam dan hanya dapat digunakan sekali. '
             'Jika Anda tidak merasa mendaftar, abaikan email ini.',
        kind='verifikasi',
    )


# ─── Reset password ───────────────────────────────────────────
def build_password_reset_url(user) -> str:
    """Token bawaan Django: berbasis hash password + last_login, jadi otomatis
    tidak berlaku setelah password diganti atau user login."""
    params = {
        'uid': urlsafe_base64_encode(force_bytes(user.pk)),
        'token': default_token_generator.make_token(user),
    }
    return f"{settings.FRONTEND_URL}/reset-password/?{urlencode(params)}"


def send_password_reset_email(user) -> bool:
    minutes = settings.PASSWORD_RESET_TIMEOUT // 60
    validity = f'{minutes // 60} jam' if minutes >= 60 and minutes % 60 == 0 else f'{minutes} menit'
    has_password = user.has_usable_password()
    return _send(
        user,
        subject='Atur ulang password akun Aji Institute' if has_password
        else 'Buat password untuk akun Aji Institute',
        intro='Kami menerima permintaan untuk mengatur ulang password akun Aji Institute Anda. '
              'Klik tombol di bawah untuk membuat password baru.' if has_password
        else 'Akun Anda saat ini masuk menggunakan Google. Klik tombol di bawah jika Anda '
             'ingin membuat password agar juga bisa masuk dengan email dan password.',
        button='Buat Password Baru',
        url=build_password_reset_url(user),
        note=f'Link berlaku {validity} dan hanya dapat digunakan sekali. Jika Anda tidak '
             'meminta ini, abaikan email ini — password Anda tidak akan berubah.',
        kind='reset-password',
    )
