
from django.db.models import Prefetch
from django.shortcuts import render

from shops.models import Category, Product, ProductCategory, Shop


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

    # Main shop categories, with their approved shops,
    # product categories, and active products.
    product_categories = ProductCategory.objects.prefetch_related(
        Prefetch(
            'products',
            queryset=Product.objects.filter(
                is_active=True,
            ).select_related('shop', 'category').order_by('-created_at'),
        )
    )

    approved_shops = Shop.objects.filter(
        is_approved=True,
    ).prefetch_related(
        Prefetch(
            'product_categories',
            queryset=product_categories,
        )
    ).order_by('-created_at')

    category_sections = Category.objects.filter(
        shops__is_approved=True,
    ).distinct().prefetch_related(
        Prefetch(
            'shops',
            queryset=approved_shops,
        )
    ).order_by('name')

    return render(request, 'app/home.html', {
        'products': products,
        'advertising_products': advertising_products,
        'shops': shops,
        'category_sections': category_sections,
    })


def how_it_works(request):
    return render(request, 'app/how_it_works.html')
