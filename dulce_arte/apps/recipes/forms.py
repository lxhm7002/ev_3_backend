from django import forms
from apps.recipes.models import BOMItem, ProductBase


class ProductBaseForm(forms.ModelForm):
    class Meta:
        model = ProductBase
        fields = ('name', 'description', 'image', 'base_portions', 'base_price', 'estimated_prep_hours', 'is_active')
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update({'class': 'form-check-input'})
            else:
                field.widget.attrs.update({'class': 'form-control da-input'})


class BOMItemForm(forms.ModelForm):
    class Meta:
        model = BOMItem
        fields = ('ingredient', 'quantity_required')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'form-control da-input'})