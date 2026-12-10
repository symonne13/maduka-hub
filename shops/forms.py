from django import forms
from .models import Product, Shop
from .models import Shop

INPUT_CLASS = (
    'w-full border border-gray-300 rounded-lg px-4 py-2 '
    'focus:outline-none focus:ring-2 focus:ring-brand'
)


class ShopForm(forms.ModelForm):
    class Meta:
        model = Shop
        fields = [
            'name', 'category', 'description',
            'area', 'landmark', 'map_link', 'phone',
            'offers_pickup', 'offers_delivery',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs['class'] = 'h-4 w-4 accent-[#1F6B3A]'
            else:
                field.widget.attrs['class'] = INPUT_CLASS

        self.fields['category'].required = True
        self.fields['category'].empty_label = 'Choose a category'
        self.fields['description'].widget.attrs['rows'] = 3