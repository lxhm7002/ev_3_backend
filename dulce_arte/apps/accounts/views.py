from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from apps.accounts.forms import ClientRegisterForm
from apps.accounts.models import User
from apps.orders.models import Customer


def client_login_view(request):
    if (
        request.user.is_authenticated
        and request.session.get('active_portal') == 'client'
        and request.user.is_client_role
    ):
        return redirect('catalog')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)

        if user is None:
            messages.error(request, 'Usuario o contraseña incorrectos.')
        elif user.is_staff_team:
            messages.warning(
                request,
                'Esta cuenta pertenece a Administración/Equipo. Ingresa por el Acceso Administradores.',
            )
            return redirect('admin_login')
        else:
            login(request, user)
            request.session['active_portal'] = 'client'
            return redirect('catalog')

    return render(request, 'accounts/login.html')


def admin_login_view(request):
    if (
        request.user.is_authenticated
        and request.session.get('active_portal') == 'admin'
        and request.user.is_staff_team
    ):
        return redirect('admin_products')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)

        if user is None:
            messages.error(request, 'Credenciales administrativas incorrectas.')
        elif not user.is_staff_team:
            messages.error(
                request,
                'Acceso denegado: este portal es exclusivo para administradores y equipo de Dulce Arte.',
            )
        else:
            login(request, user)
            request.session['active_portal'] = 'admin'
            return redirect('admin_products')

    return render(request, 'accounts/admin_login.html')


def register_view(request):
    if (
        request.user.is_authenticated
        and request.session.get('active_portal') == 'client'
        and request.user.is_client_role
    ):
        return redirect('catalog')

    if request.method == 'POST':
        form = ClientRegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.role = User.Role.CLIENTE
            user.save()

            Customer.objects.create(
                user=user,
                full_name=f'{user.first_name} {user.last_name}'.strip() or user.username,
                phone=user.phone or 'Sin teléfono',
                email=user.email,
                default_address=user.address,
            )

            login(request, user)
            request.session['active_portal'] = 'client'
            messages.success(request, f'¡Bienvenido/a a Dulce Arte, {user.first_name}!')
            return redirect('catalog')
    else:
        form = ClientRegisterForm()

    return render(request, 'accounts/register.html', {'form': form})


@require_POST
def logout_view(request):
    was_admin = request.session.get('active_portal') == 'admin'
    logout(request)
    messages.info(request, 'Sesión cerrada correctamente.')
    return redirect('admin_login' if was_admin else 'login')