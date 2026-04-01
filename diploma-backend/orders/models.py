from django.contrib.auth.models import User
from django.db import models

from catalog.models import Product


class Order(models.Model):
    STATUS_CHOICES = [
        ('accepted', 'Оплачен'),
        ('on_delivery', 'Доставка'),
        ('delivered', 'Доставлен'),
        ('payment_error', 'Ошибка оплаты'),
    ]

    DELIVERY_CHOICES = [
        ('free', 'Бесплатная доставка'),
        ('delivery', 'Доставка'),
        ('express', 'Экспресс-доставка'),
    ]

    PAYMENT_CHOICES = [
        ('online', 'Онлайн картой'),
        ('random', 'Онлайн со случайного чужого счёта'),
    ]

    createdAt = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')

    fullName = models.CharField(max_length=255)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    city = models.CharField(max_length=255)
    address = models.TextField()

    deliveryType = models.CharField(max_length=20, choices=DELIVERY_CHOICES, default='free')
    paymentType = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default='random')
    totalCost = models.DecimalField(default=0, max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='accepted')

    def __str__(self):
        return f"Order #{self.id} by {self.fullName}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='products')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    count = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.product.title} (x{self.count})"
