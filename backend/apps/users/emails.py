import logging
from html import escape
from urllib.parse import urlencode

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

from .tokens import make_email_verification_token

logger = logging.getLogger(__name__)


def build_verification_url(user) -> str:
    token = make_email_verification_token(user)
    return f"{settings.FRONTEND_URL}/verifikasi-email/?{urlencode({'token': token})}"


def send_verification_email(user) -> bool:
    """Kirim email konfirmasi. Return False jika gagal (error dicatat di log)."""
    url = build_verification_url(user)
    hours = settings.EMAIL_VERIFICATION_MAX_AGE // 3600
    name = user.name or user.email

    subject = 'Konfirmasi email akun Aji Institute Anda'
    text = (
        f'Halo {name},\n\n'
        'Terima kasih telah mendaftar di Aji Institute.\n'
        'Klik link berikut untuk mengonfirmasi alamat email Anda:\n\n'
        f'{url}\n\n'
        f'Link ini berlaku selama {hours} jam dan hanya dapat digunakan sekali.\n'
        'Jika Anda tidak merasa mendaftar, abaikan email ini.\n\n'
        'Salam,\nTim Aji Institute\nPT. Amanah Jñāna Insani'
    )
    html = f"""\
<div style="font-family:Arial,Helvetica,sans-serif;max-width:520px;margin:0 auto;color:#1f2937">
  <h2 style="color:#162660;margin-bottom:4px">Aji Institute</h2>
  <p>Halo {escape(name)},</p>
  <p>Terima kasih telah mendaftar di Aji Institute. Klik tombol di bawah untuk mengonfirmasi alamat email Anda.</p>
  <p style="margin:28px 0">
    <a href="{escape(url)}" style="background:#162660;color:#fff;padding:12px 22px;border-radius:8px;text-decoration:none;font-weight:bold">
      Konfirmasi Email
    </a>
  </p>
  <p style="font-size:13px;color:#6b7280">Atau salin link ini ke browser:<br>
    <a href="{escape(url)}" style="color:#2E6DB4;word-break:break-all">{escape(url)}</a></p>
  <p style="font-size:13px;color:#6b7280">Link berlaku {hours} jam dan hanya dapat digunakan sekali.
    Jika Anda tidak merasa mendaftar, abaikan email ini.</p>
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
        logger.exception('Gagal mengirim email verifikasi ke user id=%s', user.pk)
        return False
