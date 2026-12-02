"""
User yang sudah ada sebelum fitur verifikasi email dianggap terverifikasi,
agar admin/peserta lama tidak terkunci saat login.
"""
from django.db import migrations
from django.utils import timezone


def mark_existing_verified(apps, schema_editor):
    CustomUser = apps.get_model('users', 'CustomUser')
    CustomUser.objects.filter(email_verified=False).update(
        email_verified=True,
        email_verified_at=timezone.now(),
    )


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0002_email_verification_google'),
    ]

    operations = [
        migrations.RunPython(mark_existing_verified, migrations.RunPython.noop),
    ]
