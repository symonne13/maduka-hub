
from django.shortcuts import render

from shops.models import Category, Product, Shop


def home(request):
    # Products for the existing Popular Products section
    products = list(
        Product.objects.filter(
            is_active=True,
            shop__is_approved=True,
        )
        .select_related('shop', 'category')
        .order_by('?')[:12]
    )

    advertising_products = products[:6]

    # Approved shops for the existing Discover Local Shops section
    shops = (
        Shop.objects.filter(is_approved=True)
        .select_related('category')
        .order_by('-created_at')[:6]
    )

    # Main shop categories for the category filter buttons
    categories = Category.objects.order_by('name')

    # All active products from approved shops for the new filter section
    marketplace_products = (
        Product.objects.filter(
            is_active=True,
            shop__is_approved=True,
        )
        .select_related('shop', 'shop__category', 'category')
        .order_by('-id')
    )

    return render(request, 'app/home.html', {
        'products': products,
        'advertising_products': advertising_products,
        'shops': shops,
        'categories': categories,
        'marketplace_products': marketplace_products,
    })


def how_it_works(request):
    return render(request, 'app/how_it_works.html')
