from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('Email wajib diisi')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', 'admin')
        extra_fields.setdefault('email_verified', True)
        return self.create_user(email, password, **extra_fields)


class CustomUser(AbstractUser):
    ROLE_CHOICES = [
        ('student', 'Mahasiswa / Peserta'),
        ('admin', 'Admin'),
    ]

    username = None  # remove username field
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='student')
    avatar = models.CharField(max_length=10, blank=True)  # initials

    # ─── Verifikasi email & login Google ──────────────────────
    email_verified = models.BooleanField(
        default=False,
        help_text='Email sudah dikonfirmasi (via link email atau akun Google terverifikasi).',
    )
    email_verified_at = models.DateTimeField(null=True, blank=True)
    google_sub = models.CharField(
        max_length=255, unique=True, null=True, blank=True,
        help_text='ID akun Google (claim "sub"). Terisi jika user pernah login dengan Google.',
    )

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['name']

    objects = UserManager()

    def save(self, *args, **kwargs):
        if not self.avatar and self.name:
            parts = self.name.strip().split()
            self.avatar = (parts[0][0] + (parts[1][0] if len(parts) > 1 else '')).upper()
        super().save(*args, **kwargs)

    def mark_email_verified(self, save=True):
        from django.utils import timezone
        if not self.email_verified:
            self.email_verified = True
            self.email_verified_at = timezone.now()
            if save:
                self.save(update_fields=['email_verified', 'email_verified_at'])

    def __str__(self):
        return f"{self.name} ({self.email})"
