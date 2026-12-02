"""
Verifikasi Google ID token (Google Identity Services / "Sign in with Google").

Frontend menampilkan tombol Google → browser menerima `credential` (JWT ID
token yang ditandatangani Google) → dikirim ke backend → diverifikasi di sini:
tanda tangan (public cert Google), `aud` == GOOGLE_CLIENT_ID, `iss`, `exp`.
"""
from django.conf import settings


class GoogleAuthError(Exception):
    def __init__(self, message, code='google_invalid'):
        super().__init__(message)
        self.code = code


_request = None


def _transport_request():
    # Satu session dipakai ulang → koneksi ke Google tetap hidup
    global _request
    if _request is None:
        import requests
        from google.auth.transport.requests import Request
        _request = Request(session=requests.Session())
    return _request


def verify_google_credential(credential: str) -> dict:
    """Return dict claims {sub, email, email_verified, name, ...} atau raise GoogleAuthError."""
    client_id = settings.GOOGLE_CLIENT_ID
    if not client_id:
        raise GoogleAuthError('Login Google belum dikonfigurasi di server.', code='google_not_configured')

    from google.oauth2 import id_token

    try:
        claims = id_token.verify_oauth2_token(credential, _transport_request(), client_id)
    except ValueError as e:
        raise GoogleAuthError(f'Token Google tidak valid: {e}')
    except Exception as e:  # gangguan jaringan ke Google, dll
        raise GoogleAuthError(f'Gagal memverifikasi token Google: {e}', code='google_unavailable')

    if claims.get('iss') not in ('accounts.google.com', 'https://accounts.google.com'):
        raise GoogleAuthError('Penerbit token Google tidak valid.')
    if not claims.get('sub') or not claims.get('email'):
        raise GoogleAuthError('Token Google tidak berisi email.')
    if claims.get('email_verified') is not True:
        raise GoogleAuthError('Email akun Google belum terverifikasi oleh Google.', code='google_email_unverified')
    return claims
