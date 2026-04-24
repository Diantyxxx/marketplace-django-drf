from django.db import transaction
from django.shortcuts import get_object_or_404

from catalog.models import Product
from orders.models import Order, OrderItem


class Cart:
    def __init__(self, request):
        self.request = request
        self.session = request.session
        if request.user.is_authenticated:
            self.order_cart, _ = Order.objects.get_or_create(
                user=request.user,
                status='cart'
            )
        else:
            cart = self.session.get('cart', {})
            self.session['cart'] = cart
            self.cart = cart

    def add(self, product_id, count=1):
        if self.request.user.is_authenticated:
            with transaction.atomic():
                product = get_object_or_404(
                    Product.objects.select_for_update(),
                    id=product_id,
                )
                item, created = OrderItem.objects.get_or_create(
                    order=self.order_cart,
                    product=product,
                    defaults={'price': product.price, 'count': 0},
                )
                item.count += count
                item.price = product.price
                item.save()
        else:
            if not Product.objects.filter(id=product_id).exists():
                return

            p_id = str(product_id)
            self.cart[p_id] = self.cart.get(p_id, 0) + count
            self.save()

    def remove(self, product_id, count=1):
        if self.request.user.is_authenticated:
            try:
                with transaction.atomic():
                    item = OrderItem.objects.select_for_update().get(
                        order=self.order_cart,
                        product_id=product_id,
                    )
                    item.count -= count
                    if item.count <= 0:
                        item.delete()
                    else:
                        item.save()
            except OrderItem.DoesNotExist:
                pass
        else:
            p_id = str(product_id)
            if p_id in self.cart:
                self.cart[p_id] -= count
                if self.cart[p_id] <= 0:
                    del self.cart[p_id]
                self.save()

    def save(self):
        self.session.modified = True

    def clear(self):
        # Для авторизованных корзина очищается сама при смене статуса Order на 'pending'
        # Если всё же нужна ручная очистка в БД:
        if self.request.user.is_authenticated:
            with transaction.atomic():
                self.order_cart.products.all().delete()  # noqa
        else:
            if 'cart' in self.session:
                del self.session['cart']
                self.save()

    def get_items_data(self):
        if self.request.user.is_authenticated:
            return (
                self.order_cart.products  # noqa
                .select_related('product')
                .prefetch_related('product__images')
                .all()
            )
        else:
            product_ids = self.cart.keys()
            products = (
                Product.objects
                .filter(id__in=product_ids)
                .prefetch_related('images')
            )
            result = []
            for product in products:
                result.append({
                    'product': product,
                    'count': self.cart[str(product.pk)],
                    'price': product.price
                })
            return result
