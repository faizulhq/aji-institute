from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserChangeForm
from .models import CustomUser

try:  # Django >= 5.1
    from django.contrib.auth.forms import AdminUserCreationForm as _BaseCreationForm
except ImportError:  # Django 5.0
    from django.contrib.auth.forms import UserCreationForm as _BaseCreationForm


class CustomUserCreationForm(_BaseCreationForm):
    class Meta:
        model = CustomUser
        fields = ('email', 'name')


class CustomUserChangeForm(UserChangeForm):
    class Meta:
        model = CustomUser
        fields = '__all__'


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    model = CustomUser
    add_form = CustomUserCreationForm
    form = CustomUserChangeForm
    list_display = ('email', 'name', 'phone', 'role', 'email_verified', 'login_google', 'is_staff', 'is_active', 'date_joined')
    list_filter = ('role', 'email_verified', 'is_staff', 'is_superuser', 'is_active')
    readonly_fields = ('email_verified_at', 'google_sub', 'last_login', 'date_joined')

    @admin.display(boolean=True, description='Google')
    def login_google(self, obj):
        return bool(obj.google_sub)
    search_fields = ('email', 'name', 'phone')
    ordering = ('-date_joined',)
    
    # Kustomisasi form edit user
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Informasi Pribadi', {'fields': ('name', 'phone', 'avatar')}),
        ('Hak Akses AjiStat', {'fields': ('role', 'is_active', 'is_staff', 'is_superuser')}),
        ('Verifikasi & Login', {'fields': ('email_verified', 'email_verified_at', 'google_sub')}),
        ('Izin Tambahan', {'fields': ('groups', 'user_permissions'), 'classes': ('collapse',)}),
        ('Metadata', {'fields': ('last_login', 'date_joined'), 'classes': ('collapse',)}),
    )
    
    # Form untuk tambah user di admin
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'name', 'password1', 'password2', 'role', 'email_verified', 'is_staff')}
        ),
    )
