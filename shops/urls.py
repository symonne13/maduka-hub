from django.urls import path
from . import views, order_views, category_views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('open/', views.open_shop, name='open_shop'),

    path('shop/', views.my_shop, name='my_shop'),
    path('shop/new/', views.create_shop, name='create_shop'),
    path('shop/edit/', views.edit_shop, name='edit_shop'),

    path('products/', views.product_list, name='product_list'),
    path('products/add/', views.add_product, name='add_product'),
    path('products/<int:pk>/edit/', views.edit_product, name='edit_product'),
    path('products/<int:pk>/delete/', views.delete_product, name='delete_product'),

    path('categories/', category_views.category_list, name='category_list'),
    path('categories/suggested/', category_views.add_suggested_categories, name='add_suggested_categories'),
    path('categories/<int:pk>/edit/', category_views.edit_category, name='edit_category'),
    path('categories/<int:pk>/delete/', category_views.delete_category, name='delete_category'),

    path('orders/', order_views.seller_orders, name='seller_orders'),
    path('orders/<int:pk>/', order_views.seller_order_detail, name='seller_order_detail'),
]