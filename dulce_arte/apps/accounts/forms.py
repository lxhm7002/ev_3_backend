from django import forms
from django.contrib.auth.forms import UserCreationForm
from apps.accounts.models import User


class ClientRegisterForm(UserCreationForm):
    first_name = forms.CharField(max_length=80, required=True, label='Nombre')
    last_name = forms.CharField(max_length=80, required=True, label='Apellido')
    email = forms.EmailField(required=True, label='Correo electrónico')
    phone = forms.CharField(max_length=25, required=True, label='Teléfono / WhatsApp')
    address = forms.CharField(max_length=255, required=False, label='Dirección de despacho')

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'phone', 'address', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'form-control da-input'})