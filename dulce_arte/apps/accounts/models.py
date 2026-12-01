from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = 'ADMIN', 'Administrador / Superusuario'
        VENTAS = 'VENTAS', 'Ventas / Atención'
        COCINA = 'COCINA', 'Taller de Cocina'
        DESPACHO = 'DESPACHO', 'Logística y Despacho'
        CLIENTE = 'CLIENTE', 'Cliente'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CLIENTE,
        verbose_name='Rol en el sistema',
    )
    phone = models.CharField(max_length=25, blank=True, verbose_name='Teléfono / WhatsApp')
    address = models.CharField(max_length=255, blank=True, verbose_name='Dirección habitual')

    class Meta:
        verbose_name = 'Usuario'
        verbose_name_plural = 'Usuarios'

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    @property
    def is_admin_role(self):
        return self.is_superuser or self.role == self.Role.ADMIN

    @property
    def is_staff_team(self):
        return self.is_superuser or self.role in {
            self.Role.ADMIN,
            self.Role.VENTAS,
            self.Role.COCINA,
            self.Role.DESPACHO,
        }

    @property
    def is_client_role(self):
        return not self.is_superuser and self.role == self.Role.CLIENTE

    def __str__(self):
        return f'{self.get_full_name() or self.username} ({self.get_role_display()})'