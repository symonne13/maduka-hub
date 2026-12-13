from django.urls import path
from . import order_views

urlpatterns = [
    path('', order_views.my_orders, name='my_orders'),
    path('checkout/', order_views.checkout, name='checkout'),
    path('<int:pk>/', order_views.my_order_detail, name='my_order_detail'),
    path('<int:pk>/cancel/', order_views.cancel_order, name='cancel_order'),
    path('payments/<int:pk>/status/', order_views.payment_status, name='payment_status'),
    path('payments/mpesa/callback/<str:token>/', order_views.mpesa_callback, name='mpesa_callback'),
]