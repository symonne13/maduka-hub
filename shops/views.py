from django.shortcuts import render


def dashboard(request):
    return render(request, 'shops/dashboard.html')


def create_shop(request):
    return render(request, 'shops/create_shop.html')


def product_list(request):
    return render(request, 'shops/product_list.html')


def add_product(request):
    return render(request, 'shops/add_product.html')