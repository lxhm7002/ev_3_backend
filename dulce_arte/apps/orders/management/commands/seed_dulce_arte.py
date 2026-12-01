from datetime import timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.accounts.models import User
from apps.inventory.models import Ingredient
from apps.orders.models import Customer
from apps.recipes.models import BOMItem, ProductBase


class Command(BaseCommand):
    help = 'Carga productos artesanales, insumos, recetas BOM y usuarios de prueba para Dulce Arte.'

    def handle(self, *args, **options):
        today = timezone.localdate()

        # 1. Usuarios de prueba (cliente y equipo)
        client_user, created = User.objects.get_or_create(
            username='cliente_demo',
            defaults={
                'first_name': 'Camila',
                'last_name': 'Rojas',
                'email': 'camila@dulcearte.cl',
                'role': User.Role.CLIENTE,
                'phone': '+56 9 8123 4567',
                'address': 'Av. Alemania 0850, Temuco',
            },
        )
        if created:
            client_user.set_password('Cliente123!')
            client_user.save()

        Customer.objects.get_or_create(
            user=client_user,
            defaults={
                'full_name': 'Camila Rojas',
                'phone': '+56 9 8123 4567',
                'email': 'camila@dulcearte.cl',
                'default_address': 'Av. Alemania 0850, Temuco',
            },
        )

        # 2. Insumos de bodega
        ingredients_data = [
            ('Harina de trigo pastelera', 'g', Decimal('15000'), Decimal('2000'), Decimal('2.50'), 90),
            ('Azúcar flor fina', 'g', Decimal('8000'), Decimal('1500'), Decimal('3.20'), 120),
            ('Mantequilla sin sal', 'g', Decimal('6000'), Decimal('1000'), Decimal('11.00'), 30),
            ('Huevos de campo', 'unidad', Decimal('180'), Decimal('30'), Decimal('280.00'), 18),
            ('Crema de leche para batir', 'ml', Decimal('9000'), Decimal('1500'), Decimal('5.50'), 14),
            ('Chocolate belga 70%', 'g', Decimal('5000'), Decimal('800'), Decimal('18.00'), 150),
            ('Frambuesas frescas', 'g', Decimal('3500'), Decimal('600'), Decimal('14.00'), 7),
            ('Queso crema artesanal', 'g', Decimal('4500'), Decimal('800'), Decimal('12.50'), 20),
            ('Manjar artesanal de campo', 'g', Decimal('6000'), Decimal('1000'), Decimal('7.50'), 45),
            ('Frutillas seleccionadas', 'g', Decimal('4000'), Decimal('700'), Decimal('9.00'), 6),
        ]

        ing_objs = {}
        for name, unit, stock, min_s, cost, exp_days in ingredients_data:
            obj, _ = Ingredient.objects.get_or_create(
                name=name,
                defaults={
                    'unit': unit,
                    'current_stock': stock,
                    'min_stock': min_s,
                    'unit_cost': cost,
                    'expiration_date': today + timedelta(days=exp_days),
                },
            )
            ing_objs[name] = obj

        # 3. Productos artesanales + Lista de Materiales (BOM)
        products_data = [
            (
                'Torta Red Velvet Frambuesa',
                'Bizcocho aterciopelado rojo intenso con relleno de frosting de queso crema y coulis artesanal de frambuesas.',
                15,
                Decimal('18000'),
                Decimal('4.5'),
                [
                    ('Harina de trigo pastelera', Decimal('450')),
                    ('Azúcar flor fina', Decimal('350')),
                    ('Queso crema artesanal', Decimal('400')),
                    ('Frambuesas frescas', Decimal('250')),
                    ('Huevos de campo', Decimal('5')),
                ],
            ),
            (
                'Torta Tres Leches Rosa Berries',
                'Bizcocho esponjoso remojado en mezcla de tres leches, coronado con crema chantilly rosada y frutillas frescas.',
                15,
                Decimal('16500'),
                Decimal('3.5'),
                [
                    ('Harina de trigo pastelera', Decimal('400')),
                    ('Crema de leche para batir', Decimal('500')),
                    ('Frutillas seleccionadas', Decimal('300')),
                    ('Huevos de campo', Decimal('6')),
                ],
            ),
            (
                'Torta Chocolate Belga & Manjar',
                'Capas húmedas de cacao belga 70% intercaladas con manjar artesanal de campo y ganache brillante.',
                20,
                Decimal('21000'),
                Decimal('5.0'),
                [
                    ('Chocolate belga 70%', Decimal('400')),
                    ('Manjar artesanal de campo', Decimal('500')),
                    ('Mantequilla sin sal', Decimal('250')),
                    ('Huevos de campo', Decimal('6')),
                ],
            ),
            (
                'Cheesecake Frutos Rojos',
                'Base crocante de mantequilla con crema horneada suave y cobertura tibia de frambuesas y frutillas.',
                12,
                Decimal('15500'),
                Decimal('4.0'),
                [
                    ('Queso crema artesanal', Decimal('500')),
                    ('Frambuesas frescas', Decimal('200')),
                    ('Frutillas seleccionadas', Decimal('200')),
                    ('Mantequilla sin sal', Decimal('150')),
                ],
            ),
            (
                'Torta Hojarasca Manjar Frambuesa',
                'Finas láminas artesanales de hojarasca horneadas a mano con abundante manjar y acidez de frambuesa natural.',
                15,
                Decimal('19000'),
                Decimal('5.5'),
                [
                    ('Harina de trigo pastelera', Decimal('500')),
                    ('Manjar artesanal de campo', Decimal('600')),
                    ('Frambuesas frescas', Decimal('250')),
                    ('Mantequilla sin sal', Decimal('200')),
                ],
            ),
            (
                'Box 12 Cupcakes Boutique',
                'Selección personalizada de 12 cupcakes rellenos con buttercream tono rosado-carmesí y decoración floral comestible.',
                12,
                Decimal('12000'),
                Decimal('2.5'),
                [
                    ('Harina de trigo pastelera', Decimal('300')),
                    ('Azúcar flor fina', Decimal('300')),
                    ('Mantequilla sin sal', Decimal('200')),
                    ('Huevos de campo', Decimal('4')),
                ],
            ),
        ]

        for name, desc, portions, price, hours, bom_list in products_data:
            prod, _ = ProductBase.objects.get_or_create(
                name=name,
                defaults={
                    'description': desc,
                    'base_portions': portions,
                    'base_price': price,
                    'estimated_prep_hours': hours,
                    'is_active': True,
                },
            )
            for ing_name, qty in bom_list:
                BOMItem.objects.get_or_create(
                    product=prod,
                    ingredient=ing_objs[ing_name],
                    defaults={'quantity_required': qty},
                )

        self.stdout.write(self.style.SUCCESS('¡Catálogo, insumos BOM y usuario cliente_demo cargados con éxito!'))