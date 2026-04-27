from django.contrib.auth.models import User
from django.db import models

from catalog.models import Product


class Order(models.Model):
    STATUS_CHOICES = [
        ('cart', 'Корзина'),
        ('pending', 'Оформлен, ожидает оплаты'),
        ('accepted', 'Оплачен'),
        ('on_delivery', 'Доставка'),
        ('delivered', 'Доставлен'),
        ('payment_error', 'Ошибка оплаты'),
    ]

    DELIVERY_CHOICES = [
        ('free', 'Бесплатная доставка'),
        ('ordinary', 'Доставка'),
        ('express', 'Экспресс-доставка'),
    ]

    PAYMENT_CHOICES = [
        ('online', 'Онлайн картой'),
        ('someone', 'Онлайн со случайного чужого счёта'),
    ]

    createdAt = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='orders',
        null=True,
        blank=True,
    )

    fullName = models.CharField(max_length=255)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    city = models.CharField(max_length=255)
    address = models.TextField()

    deliveryType = models.CharField(
        max_length=20,
        choices=DELIVERY_CHOICES,
        default='ordinary',
    )
    paymentType = models.CharField(
        max_length=20,
        choices=PAYMENT_CHOICES,
        default='online',
    )
    totalCost = models.DecimalField(default=0, max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    payment_error = models.TextField(blank=True, null=True)
    active = models.BooleanField(default=True, verbose_name='Активен (не удален)')

    def __str__(self):
        return f'Order #{self.pk} by {self.fullName}'


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='products')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    count = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f'{self.product.title} (x{self.count})'


class DeliverySettings(models.Model):
    price_ordinary = models.DecimalField(max_digits=10, decimal_places=2, default=200,
                                         verbose_name='Стоимость обычной доставки')
    threshold_ordinary = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=2000,
        verbose_name='Порог бесплатной доставки',
    )
    price_express = models.DecimalField(max_digits=10, decimal_places=2, default=500,
                                        verbose_name='Стоимость экспресс-доставки')

    class Meta:
        verbose_name_plural = 'DeliverySettings'
