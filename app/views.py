
from django.shortcuts import render

from shops.models import Product, Shop


def home(request):
    products = list(
        Product.objects.filter(
            is_active=True,
            shop__is_approved=True,
        )
        .select_related('shop', 'category')
        .order_by('?')[:12]
    )

    advertising_products = products[:6]

    shops = Shop.objects.filter(
        is_approved=True,
    ).select_related('category').order_by('-created_at')[:6]

    return render(request, 'app/home.html', {
        'products': products,
        'advertising_products': advertising_products,
        'shops': shops,
    })


def how_it_works(request):
    return render(request, 'app/how_it_works.html')
