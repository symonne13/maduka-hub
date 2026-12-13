from django import forms
from django.utils.text import slugify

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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = INPUT_CLASS