from django.urls import path
from . import public_views

urlpatterns = [
    path('', public_views.shop_list, name='shop_list'),
    path('<slug:slug>/', public_views.shop_detail, name='shop_detail'),
]