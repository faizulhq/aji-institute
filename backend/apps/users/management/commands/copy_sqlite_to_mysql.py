"""
Salin seluruh data dari database SQLite lama ke MySQL/MariaDB (sekali jalan).

Prasyarat (env): DB_ENGINE=mysql, DB_NAME, DB_USER, DB_PASSWORD (+ DB_HOST/DB_PORT),
opsional SQLITE_PATH (default backend/db.sqlite3). SQLite dibuka READ-ONLY.

    manage.py copy_sqlite_to_mysql --dry-run   # hanya cek, tidak mengubah apa pun
    manage.py copy_sqlite_to_mysql             # migrate MySQL + salin data + verifikasi

Langkah:
  1. Cek koneksi kedua database dan versi server.
  2. SQLite harus sudah ter-migrate penuh sesuai kode (tidak ada migrasi tertunda).
  3. Database MySQL harus kosong; charset diubah ke utf8mb4 bila perlu.
  4. Cek data SQLite yang akan ditolak MySQL (teks melebihi max_length,
     duplikat case-insensitive pada kolom unique).
  5. migrate di MySQL → dumpdata (SQLite) → loaddata (MySQL), dalam satu transaksi.
  6. Bandingkan jumlah baris tiap tabel; gagal bila ada yang berbeda.
"""
import os
import tempfile

from django.apps import apps
from django.conf import settings
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.contrib.sessions.models import Session
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, models
from django.db.migrations.executor import MigrationExecutor
from django.db.models.functions import Length, Lower

LEGACY = 'legacy_sqlite'
TARGET = 'default'
# Dibuat ulang oleh `migrate` (contenttypes, permission) atau sengaja tidak disalin (session)
SKIP_MODELS = (ContentType, Permission, Session)


class Command(BaseCommand):
    help = 'Salin data dari SQLite lama ke MySQL/MariaDB, lalu verifikasi jumlah baris.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true',
                            help='Hanya jalankan pengecekan; tidak membuat tabel atau menyalin data.')
        parser.add_argument('--skip-admin-log', action='store_true',
                            help='Jangan salin riwayat Django admin (admin.LogEntry).')
        parser.add_argument('--keep-fixture', action='store_true',
                            help='Simpan file JSON hasil dumpdata (default: dihapus).')

    # ── helpers ───────────────────────────────────────────────
    def ok(self, msg):
        self.stdout.write(self.style.SUCCESS(f'  ✔ {msg}'))

    def info(self, msg):
        self.stdout.write(f'  · {msg}')

    def step(self, msg):
        self.stdout.write(self.style.MIGRATE_HEADING(f'\n{msg}'))

    def data_models(self):
        return [
            m for m in apps.get_models(include_auto_created=True)
            if m._meta.managed and not m._meta.proxy and not issubclass(m, SKIP_MODELS)
        ]

    # ── main ──────────────────────────────────────────────────
    def handle(self, *args, **opts):
        dry = opts['dry_run']

        self.step('1. Koneksi database')
        if TARGET not in connections.databases or connections[TARGET].vendor != 'mysql':
            raise CommandError('Database default bukan MySQL. Set DB_ENGINE=mysql dan DB_NAME/DB_USER/DB_PASSWORD.')
        if LEGACY not in connections.databases:
            raise CommandError(f'Alias {LEGACY!r} tidak ada di DATABASES.')
        if not os.path.exists(settings.SQLITE_PATH):
            raise CommandError(f'File SQLite tidak ditemukan: {settings.SQLITE_PATH}')

        target = connections[TARGET]
        legacy = connections[LEGACY]
        with target.cursor() as c:
            c.execute('SELECT VERSION(), DATABASE()')
            version, db_name = c.fetchone()
        self.ok(f'MySQL/MariaDB {version} — database {db_name!r}')
        self.ok(f'SQLite {settings.SQLITE_PATH} ({os.path.getsize(settings.SQLITE_PATH):,} bytes, read-only)')
        legacy.ensure_connection()

        self.step('2. Status migrasi SQLite')
        executor = MigrationExecutor(legacy)
        pending = executor.migration_plan(executor.loader.graph.leaf_nodes())
        if pending:
            names = ', '.join(f'{m.app_label}.{m.name}' for m, _ in pending)
            raise CommandError(
                'SQLite belum ter-migrate penuh — jalankan dulu `manage.py migrate` dengan '
                f'DB_ENGINE=sqlite (atau tanpa DB_ENGINE). Tertunda: {names}'
            )
        self.ok('semua migrasi sudah diterapkan di SQLite')

        self.step('3. Pengecekan data SQLite')
        problems = self.check_legacy_data()
        problems += self.check_stale_content_types(opts['skip_admin_log'])
        if problems:
            for p in problems:
                self.stdout.write(self.style.ERROR(f'  ✘ {p}'))
            raise CommandError(f'{len(problems)} masalah data harus diperbaiki di SQLite dulu (tidak ada yang diubah).')
        self.ok('tidak ada data yang akan ditolak MySQL')

        legacy_counts = {m._meta.label: m._default_manager.using(LEGACY).count() for m in self.data_models()}
        total = sum(legacy_counts.values())
        self.info(f'{total:,} baris di {sum(1 for v in legacy_counts.values() if v)} tabel berisi')

        self.step('4. Database tujuan')
        with target.cursor() as c:
            c.execute('SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE()')
            table_count = c.fetchone()[0]
            c.execute('SELECT DEFAULT_CHARACTER_SET_NAME, DEFAULT_COLLATION_NAME '
                      'FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = DATABASE()')
            charset, collation = c.fetchone()
        self.info(f'charset database: {charset} / {collation}; tabel: {table_count}')

        if table_count:
            existing = connections[TARGET].introspection.table_names()
            non_empty = [
                m._meta.label for m in self.data_models()
                if m._meta.db_table in existing and m._default_manager.using(TARGET).exists()
            ]
            if non_empty:
                raise CommandError(
                    'Database MySQL tidak kosong — sudah berisi data di: ' + ', '.join(non_empty[:10]) +
                    '. Gunakan database baru/kosong (atau drop semua tabelnya) lalu ulangi.'
                )
        if charset != 'utf8mb4':
            if table_count:
                raise CommandError(
                    f'Charset database {charset!r} (bukan utf8mb4) dan sudah ada tabel. '
                    'Drop semua tabel lalu ulangi agar charset bisa diubah.'
                )
            if dry:
                self.info('charset akan diubah ke utf8mb4 / utf8mb4_unicode_ci')
            else:
                with target.cursor() as c:
                    c.execute(f'ALTER DATABASE `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci')
                self.ok('charset database diubah ke utf8mb4 / utf8mb4_unicode_ci')
        else:
            self.ok('charset utf8mb4')

        if dry:
            self.stdout.write(self.style.SUCCESS('\nDry run selesai — semua pengecekan lolos. Tidak ada yang diubah.'))
            return

        self.step('5. Buat tabel di MySQL (migrate)')
        call_command('migrate', database=TARGET, interactive=False, verbosity=1)

        self.step('6. Salin data')
        exclude = ['contenttypes', 'auth.permission', 'sessions']
        if opts['skip_admin_log']:
            exclude.append('admin.logentry')
        fd, fixture = tempfile.mkstemp(prefix='sqlite-to-mysql-', suffix='.json')
        os.close(fd)
        try:
            call_command('dumpdata', database=LEGACY, natural_foreign=True, exclude=exclude,
                         output=fixture, verbosity=0)
            self.info(f'dumpdata: {os.path.getsize(fixture):,} bytes')
            # loaddata berjalan dalam satu transaksi: gagal = tidak ada yang tersimpan
            call_command('loaddata', fixture, database=TARGET, verbosity=1)
        finally:
            if opts['keep_fixture']:
                self.info(f'fixture disimpan: {fixture}')
            else:
                os.remove(fixture)

        self.step('7. Verifikasi jumlah baris')
        mismatches = []
        for label, expected in sorted(legacy_counts.items()):
            if opts['skip_admin_log'] and label == 'admin.LogEntry':
                continue
            actual = apps.get_model(label)._default_manager.using(TARGET).count()
            if expected or actual:
                line = f'{label:<45} sqlite={expected:>6}  mysql={actual:>6}'
                if actual == expected:
                    self.ok(line)
                else:
                    mismatches.append(label)
                    self.stdout.write(self.style.ERROR(f'  ✘ {line}'))
        if mismatches:
            raise CommandError(f'Jumlah baris berbeda di: {", ".join(mismatches)}')

        self.stdout.write(self.style.SUCCESS(
            f'\nSelesai: {total:,} baris tersalin dan terverifikasi. '
            'Restart aplikasi agar semua request memakai MySQL. Sesi admin perlu login ulang.'
        ))

    # ── pre-checks ────────────────────────────────────────────
    def check_legacy_data(self):
        """Data yang lolos di SQLite tetapi ditolak MySQL strict mode / collation _ci."""
        problems = []
        for model in self.data_models():
            qs = model._default_manager.using(LEGACY)
            for field in model._meta.local_fields:
                if not isinstance(field, models.CharField):
                    continue
                if field.max_length:
                    too_long = qs.annotate(_len=Length(field.attname)).filter(_len__gt=field.max_length)
                    n = too_long.count()
                    if n:
                        ids = list(too_long.values_list('pk', flat=True)[:5])
                        problems.append(
                            f'{model._meta.label}.{field.name}: {n} baris melebihi max_length '
                            f'{field.max_length} (pk {ids})'
                        )
                if field.unique:
                    dupes = (qs.exclude(**{f'{field.attname}__isnull': True})
                             .annotate(_v=Lower(field.attname)).values('_v')
                             .annotate(_n=models.Count('pk')).filter(_n__gt=1))
                    for d in dupes[:5]:
                        problems.append(
                            f'{model._meta.label}.{field.name}: nilai {d["_v"]!r} muncul {d["_n"]}x '
                            '(beda huruf besar/kecil) — MySQL menganggapnya duplikat'
                        )
        return problems

    def check_stale_content_types(self, skip_admin_log):
        """Content type milik model yang sudah dihapus tidak ada di MySQL → referensinya gagal dimuat."""
        problems = []
        stale = [ct for ct in ContentType.objects.using(LEGACY).all() if not self._model_exists(ct)]
        if not stale:
            return problems
        stale_ids = [ct.pk for ct in stale]
        names = ', '.join(f'{ct.app_label}.{ct.model}' for ct in stale)
        self.info(f'content type usang (model sudah dihapus): {names}')

        from django.contrib.admin.models import LogEntry
        n_logs = LogEntry.objects.using(LEGACY).filter(content_type_id__in=stale_ids).count()
        if n_logs and not skip_admin_log:
            problems.append(
                f'{n_logs} riwayat admin merujuk model yang sudah dihapus — jalankan ulang dengan '
                '--skip-admin-log (riwayat admin tidak disalin; data lain tidak terpengaruh)'
            )
        perm_model = get_user_model_perm_through()
        n_perms = (perm_model.objects.using(LEGACY)
                   .filter(permission__content_type_id__in=stale_ids).count()) if perm_model else 0
        if n_perms:
            problems.append(
                f'{n_perms} izin user merujuk model yang sudah dihapus — hapus izin tersebut di admin dulu'
            )
        return problems

    @staticmethod
    def _model_exists(ct):
        try:
            apps.get_model(ct.app_label, ct.model)
            return True
        except LookupError:
            return False


def get_user_model_perm_through():
    from django.contrib.auth import get_user_model
    field = get_user_model()._meta.get_field('user_permissions')
    return field.remote_field.through
