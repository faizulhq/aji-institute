from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from .models import CustomUser


def normalize_email(value: str) -> str:
    return (value or '').strip().lower()


class RegisterSerializer(serializers.Serializer):
    """
    Pendaftaran email + password. Tidak memakai ModelSerializer agar validator
    unique bawaan tidak menolak email yang terdaftar tapi BELUM terverifikasi
    (kasus itu ditangani di view: data diperbarui + link dikirim ulang).
    """
    email = serializers.EmailField(max_length=254)
    name = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, max_length=128, style={'input_type': 'password'})

    def validate_email(self, value):
        return normalize_email(value)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Nama wajib diisi.')
        return value

    def validate(self, attrs):
        existing = CustomUser.objects.filter(email__iexact=attrs['email']).first()
        if existing and (existing.email_verified or not existing.has_usable_password()):
            raise serializers.ValidationError(
                {'email': ['Email sudah terdaftar. Silakan masuk atau gunakan "Lupa password".']}
            )
        self.existing_user = existing

        candidate = existing or CustomUser(email=attrs['email'], name=attrs['name'])
        candidate.name = attrs['name']
        try:
            validate_password(attrs['password'], user=candidate)
        except DjangoValidationError as e:
            raise serializers.ValidationError({'password': list(e.messages)})
        return attrs

    def save(self):
        data = self.validated_data
        user = getattr(self, 'existing_user', None)
        if user is None:
            return CustomUser.objects.create_user(
                email=data['email'],
                name=data['name'],
                phone=data.get('phone', ''),
                password=data['password'],
            )
        # Akun ada tapi belum diverifikasi: pendaftar terakhir yang menang.
        # Ganti password => token verifikasi lama otomatis tidak berlaku.
        user.name = data['name']
        user.phone = data.get('phone', '')
        user.set_password(data['password'])
        user.save()
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        email = normalize_email(attrs['email'])
        # Cocokkan case-insensitive (akun lama mungkin tersimpan dengan huruf besar)
        stored = CustomUser.objects.filter(email__iexact=email).values_list('email', flat=True).first()
        user = authenticate(
            request=self.context.get('request'),
            email=stored or email,
            password=attrs['password'],
        )
        if not user:
            raise serializers.ValidationError('Email atau password salah.')
        attrs['user'] = user
        return attrs


class EmailOnlySerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        return normalize_email(value)


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=4096)


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=128)
    new_password = serializers.CharField(write_only=True, max_length=128, style={'input_type': 'password'})


def user_from_reset_link(uid: str, token: str):
    """Return user aktif jika uid + token reset password valid, selain itu None."""
    from django.contrib.auth.tokens import default_token_generator
    from django.utils.encoding import force_str
    from django.utils.http import urlsafe_base64_decode

    try:
        pk = force_str(urlsafe_base64_decode(uid))
        user = CustomUser.objects.get(pk=pk, is_active=True)
    except (TypeError, ValueError, OverflowError, CustomUser.DoesNotExist):
        return None
    return user if default_token_generator.check_token(user, token) else None


def password_errors(password: str, user) -> list[str]:
    try:
        validate_password(password, user=user)
    except DjangoValidationError as e:
        return list(e.messages)
    return []


class GoogleLoginSerializer(serializers.Serializer):
    credential = serializers.CharField(max_length=8192)


class UserSerializer(serializers.ModelSerializer):
    has_password = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = ('id', 'email', 'name', 'phone', 'role', 'avatar', 'email_verified', 'has_password')
        # email read-only: penggantian email butuh alur verifikasi tersendiri
        read_only_fields = ('id', 'email', 'role', 'avatar', 'email_verified', 'has_password')

    def get_has_password(self, obj):
        return obj.has_usable_password()


def get_tokens_for_user(user):
    refresh = RefreshToken.for_user(user)
    return {
        'access': str(refresh.access_token),
        'refresh': str(refresh),
    }
