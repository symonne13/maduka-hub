from django import forms
from django.utils.text import slugify

from . mpesa import normalize_phone
from .models import Product, ProductCategory, Shop

INPUT_CLASS = (
    'w-full border border-gray-300 rounded-lg px-4 py-2 '
    'focus:outline-none focus:ring-2 focus:ring-brand'
)


class ShopForm(forms.ModelForm):
    class Meta:
        model = Shop
        fields = [
            'name', 'category', 'description', 'logo',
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

    def clean_logo(self):
        logo = self.cleaned_data.get('logo')
        if logo and hasattr(logo, 'size') and logo.size > 2 * 1024 * 1024:
            raise forms.ValidationError('The logo is too big. Please use one under 2 MB.')
        return logo

    def clean_phone(self):
        phone = self.cleaned_data['phone'].strip()
        if not phone.replace('+', '').replace(' ', '').replace('-', '').isdigit():
            raise forms.ValidationError('Enter a valid phone number.')
        return phone


class ProductCategoryForm(forms.ModelForm):
    class Meta:
        model = ProductCategory
        fields = ['name']

    def __init__(self, *args, shop=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.shop = shop
        self.fields['name'].widget.attrs.update({
            'class': INPUT_CLASS,
            'placeholder': 'e.g. Fruits',
        })

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        slug = slugify(name)
        if not slug:
            raise forms.ValidationError('Please use letters or numbers in the name.')
        clash = ProductCategory.objects.filter(shop=self.shop, slug=slug).exclude(pk=self.instance.pk)
        if clash.exists():
            raise forms.ValidationError('You already have a category with this name.')
        return name


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['name', 'category', 'description', 'price', 'stock', 'image', 'is_active']

    def __init__(self, *args, shop=None, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs['class'] = 'h-4 w-4 accent-[#1F6B3A]'
            elif isinstance(field.widget, forms.ClearableFileInput):
                field.widget.attrs['class'] = (
                    'w-full text-sm file:mr-4 file:py-2 file:px-4 file:rounded-lg '
                    'file:border-0 file:bg-brand file:text-white file:font-semibold'
                )
            else:
                field.widget.attrs['class'] = INPUT_CLASS

        self.fields['description'].widget.attrs['rows'] = 3
        self.fields['price'].widget.attrs['min'] = 0
        self.fields['stock'].widget.attrs['min'] = 0

        # Only this shop's own categories can be chosen
        category = self.fields['category']
        category.queryset = (
            ProductCategory.objects.filter(shop=shop) if shop else ProductCategory.objects.none()
        )
        category.empty_label = 'No category'
        category.required = False

    def clean_image(self):
        image = self.cleaned_data.get('image')
        if image and hasattr(image, 'size') and image.size > 2 * 1024 * 1024:
            raise forms.ValidationError('The photo is too big. Please use one under 2 MB.')
        return image

    def clean_price(self):
        price = self.cleaned_data['price']
        if price < 0:
            raise forms.ValidationError('Price cannot be negative.')
        return price


class CheckoutForm(forms.Form):
    phone = forms.CharField(
        max_length=15,
        label='Your M-Pesa phone number',
        widget=forms.TextInput(attrs={
            'type': 'tel',
            'placeholder': '07XX XXX XXX',
            'autocomplete': 'tel',
        }),
    )
    address = forms.CharField(
        required=False,
        label='Delivery address or landmark',
        widget=forms.Textarea(attrs={'rows': 2}),
    )
    note = forms.CharField(
        required=False,
        max_length=300,
        label='Note to the seller (optional)',
        widget=forms.Textarea(attrs={'rows': 2}),
    )
    delivery_location = forms.CharField(
        required=False,
        max_length=100,
        label='Delivery location',
        widget=forms.TextInput(attrs={'placeholder': 'Town or neighbourhood'}),
    )
    delivery_area = forms.CharField(
        required=False,
        max_length=150,
        label='Estate, street or area',
        widget=forms.TextInput(attrs={'placeholder': 'Estate, road or street'}),
    )
    delivery_landmark = forms.CharField(
        required=False,
        max_length=300,
        label='Landmark or specific directions',
        widget=forms.Textarea(attrs={'rows': 2, 'placeholder': 'Optional directions to help the seller find you'}),
    )

    payment_method = forms.ChoiceField(
        choices=[('mpesa', 'M-Pesa'), ('manual', 'Pay seller directly')],
        required=False,
        initial='mpesa',
    )
    payment_phone = forms.CharField(required=False, max_length=15)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = INPUT_CLASS

    def clean_phone(self):
        phone = self.cleaned_data['phone'].strip()
        digits = phone.replace('+', '').replace(' ', '').replace('-', '')
        if not digits.isdigit() or len(digits) not in (10, 12):
            raise forms.ValidationError('Enter a valid Kenyan mobile number.')
        return phone

    def clean(self):
        cleaned = super().clean()
        cleaned['payment_method'] = cleaned.get('payment_method') or 'manual'
        if cleaned['payment_method'] == 'mpesa':
            normalized = normalize_phone(cleaned.get('payment_phone') or '')
            if not normalized:
                self.add_error('payment_phone', 'Enter a valid M-Pesa number, e.g. 0712345678.')
            cleaned['payment_phone'] = normalized
        parts = [
            cleaned.get('delivery_location', '').strip(),
            cleaned.get('delivery_area', '').strip(),
            cleaned.get('delivery_landmark', '').strip(),
        ]
        cleaned['address'] = ', '.join(part for part in parts if part)
        return cleaned