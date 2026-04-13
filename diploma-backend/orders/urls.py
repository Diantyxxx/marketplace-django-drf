from django.urls import path

from .views import BasketView, OrderView, OrderDetailView, PaymentView

app_name = "orders"

urlpatterns = [
    path("basket", BasketView.as_view(), name="basket"),
    path("orders", OrderView.as_view(), name="orders"),
    path("order/<int:pk>", OrderDetailView.as_view(), name="order-detail"),
    path("order/<int:pk>", OrderDetailView.as_view(), name="order-detail"),
    path("payment/<int:pk>", PaymentView.as_view(), name="payment-detail"),
]
