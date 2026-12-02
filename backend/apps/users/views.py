import logging

from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, ScopedRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from .emails import send_password_reset_email, send_verification_email
from .google import GoogleAuthError, verify_google_credential
from .models import CustomUser
from .serializers import (
    EmailOnlySerializer,
    GoogleLoginSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    RegisterSerializer,
    TokenSerializer,
    UserSerializer,
    get_tokens_for_user,
    normalize_email,
    password_errors,
    user_from_reset_link,
)
from .tokens import check_email_verification_token

logger = logging.getLogger(__name__)

THROTTLES = [AnonRateThrottle, UserRateThrottle, ScopedRateThrottle]


def auth_response(user, status_code=status.HTTP_200_OK):
    return Response({'user': UserSerializer(user).data, **get_tokens_for_user(user)}, status=status_code)


class RegisterView(APIView):
    """
    POST {email, name, phone?, password}
    → 201 {detail, email, email_sent}. Tidak mengembalikan token: user harus
    konfirmasi email dulu.
    """
    permission_classes = [AllowAny]
    throttle_classes = THROTTLES
    throttle_scope = 'auth'

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        try:
            user = serializer.save()
        except IntegrityError:  # race: dua request daftar dengan email sama
            return Response({'email': ['Email sudah terdaftar.']}, status=status.HTTP_400_BAD_REQUEST)

        sent = send_verification_email(user)
        return Response({
            'detail': 'Pendaftaran berhasil. Cek email Anda untuk mengonfirmasi akun.',
            'email': user.email,
            'email_sent': sent,
        }, status=status.HTTP_201_CREATED)


class VerifyEmailView(APIView):
    """POST {token} → 200 {user, access, refresh} (langsung login)."""
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = THROTTLES
    throttle_scope = 'auth'

    def post(self, request):
        serializer = TokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user, error = check_email_verification_token(serializer.validated_data['token'])
        if error == 'expired':
            return Response({
                'detail': 'Link verifikasi sudah kedaluwarsa. Silakan minta link baru.',
                'code': 'token_expired',
            }, status=status.HTTP_400_BAD_REQUEST)
        if error or not user.is_active:
            return Response({
                'detail': 'Link verifikasi tidak valid atau sudah digunakan. Silakan masuk, '
                          'atau minta link baru jika akun belum aktif.',
                'code': 'token_invalid',
            }, status=status.HTTP_400_BAD_REQUEST)

        user.mark_email_verified()
        return auth_response(user)


class ResendVerificationView(APIView):
    """
    POST {email} → selalu 200 dengan pesan yang sama (tidak membocorkan apakah
    email terdaftar).
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = THROTTLES
    throttle_scope = 'auth_email'

    def post(self, request):
        serializer = EmailOnlySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = CustomUser.objects.filter(email__iexact=serializer.validated_data['email']).first()
        if user and user.is_active and not user.email_verified and user.has_usable_password():
            send_verification_email(user)

        return Response({
            'detail': 'Jika email tersebut terdaftar dan belum dikonfirmasi, link verifikasi baru telah dikirim.',
        })


class PasswordResetRequestView(APIView):
    """
    POST {email} → selalu 200 dengan pesan yang sama (tidak membocorkan apakah
    email terdaftar). User Google-only juga menerima link → bisa membuat password.
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = THROTTLES
    throttle_scope = 'auth_email'

    def post(self, request):
        serializer = EmailOnlySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = CustomUser.objects.filter(email__iexact=serializer.validated_data['email']).first()
        if user and user.is_active:
            send_password_reset_email(user)

        return Response({
            'detail': 'Jika email tersebut terdaftar, link untuk mengatur ulang password telah dikirim.',
        })


class PasswordResetConfirmView(APIView):
    """
    POST {uid, token, new_password} → 200 {user, access, refresh} (langsung login).
    Token otomatis tidak berlaku setelah dipakai (hash password berubah).
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = THROTTLES
    throttle_scope = 'auth'

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user = user_from_reset_link(data['uid'], data['token'])
        if user is None:
            return Response({
                'detail': 'Link reset password tidak valid, sudah digunakan, atau kedaluwarsa. '
                          'Silakan minta link baru.',
                'code': 'token_invalid',
            }, status=status.HTTP_400_BAD_REQUEST)

        errors = password_errors(data['new_password'], user)
        if errors:
            return Response({'new_password': errors}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(data['new_password'])
        # Link dikirim ke inbox user → kepemilikan email terbukti
        user.mark_email_verified(save=False)
        user.save()
        logger.info('Password direset untuk user id=%s', user.pk)
        return auth_response(user)


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = THROTTLES
    throttle_scope = 'auth'

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={'request': request})
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        user = serializer.validated_data['user']
        # Dicek SETELAH password benar → tidak membocorkan status akun ke orang lain
        if not user.email_verified:
            return Response({
                'detail': 'Email belum dikonfirmasi. Cek inbox Anda atau kirim ulang link verifikasi.',
                'code': 'email_not_verified',
                'email': user.email,
            }, status=status.HTTP_403_FORBIDDEN)
        return auth_response(user)


class GoogleLoginView(APIView):
    """
    POST {credential} (ID token dari Google Identity Services)
    → 200 {user, access, refresh, created}
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = THROTTLES
    throttle_scope = 'auth'

    def post(self, request):
        serializer = GoogleLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            claims = verify_google_credential(serializer.validated_data['credential'])
        except GoogleAuthError as e:
            logger.info('Login Google ditolak: %s', e)
            code = status.HTTP_503_SERVICE_UNAVAILABLE if e.code in (
                'google_not_configured', 'google_unavailable') else status.HTTP_400_BAD_REQUEST
            return Response({'detail': str(e), 'code': e.code}, status=code)

        try:
            user, created = self._get_or_create_user(claims)
        except IntegrityError:
            # Race: request paralel membuat user yang sama → ambil ulang
            user, created = self._get_or_create_user(claims)

        if not user.is_active:
            return Response({'detail': 'Akun tidak aktif. Hubungi admin.', 'code': 'account_inactive'},
                            status=status.HTTP_403_FORBIDDEN)

        response = auth_response(user)
        response.data['created'] = created
        return response

    @staticmethod
    @transaction.atomic
    def _get_or_create_user(claims):
        sub = claims['sub']
        email = normalize_email(claims['email'])

        user = CustomUser.objects.select_for_update().filter(google_sub=sub).first()
        if user:
            return user, False

        user = CustomUser.objects.select_for_update().filter(email__iexact=email).first()
        if user:
            # Tautkan akun email yang sudah ada ke Google.
            # Jika akun belum terverifikasi, password-nya dibuat tidak berlaku:
            # mencegah "pre-account hijacking" (orang lain mendaftarkan email
            # korban lebih dulu dengan password miliknya).
            if not user.email_verified:
                user.set_unusable_password()
                user.mark_email_verified(save=False)
            user.google_sub = sub
            user.save()
            return user, False

        name = (claims.get('name') or email.split('@')[0]).strip()[:150]
        user = CustomUser(email=email, name=name, google_sub=sub)
        user.set_unusable_password()
        user.mark_email_verified(save=False)
        user.save()
        return user, True


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
