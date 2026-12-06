from django.contrib.auth.decorators import login_required
from django.shortcuts import render

@login_required
def dashboard(request):
    return render(request, 'shops/dashboard.html')

@login_required
def create_shop(request):
    return render(request, 'shops/create_shop.html')
@login_required
def product_list(request):
    return render(request, 'shops/product_list.html')

@login_required
def add_product(request):
    return render(request, 'shops/add_product.html')