from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

admin.site.site_header = 'Dulce Arte | Panel de Administración'
admin.site.site_title = 'Dulce Arte Admin'
admin.site.index_title = 'Gestión Integral de Pastelería Artesanal'


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'phone', 'is_active', 'is_staff')
    list_filter = ('role', 'is_active', 'is_staff', 'is_superuser')
    search_fields = ('username', 'first_name', 'last_name', 'email', 'phone')
    fieldsets = UserAdmin.fieldsets + (
        ('Perfil Dulce Arte', {'fields': ('role', 'phone', 'address')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Perfil Dulce Arte', {'fields': ('role', 'phone', 'address')}),
    )