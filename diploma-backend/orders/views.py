import random

from django.contrib.auth import authenticate, login
from django.db import transaction
from django.shortcuts import get_object_or_404, render
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.models import Product
from .cart import Cart
from .models import Order, OrderItem, DeliverySettings
from .serializers import BasketItemSerializer, OrderSerializer


class BasketView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        cart = Cart(request)
        serializer = BasketItemSerializer(cart.get_items_data(), many=True)
        return Response(serializer.data)

    def post(self, request):
        cart = Cart(request)
        product_id = request.data.get('id')
        count = int(request.data.get('count', 1))
        cart.add(product_id, count)

        serializer = BasketItemSerializer(cart.get_items_data(), many=True)
        return Response(serializer.data)

    def delete(self, request):
        cart = Cart(request)
        product_id = request.data.get('id')
        count = int(request.data.get('count', 1))
        cart.remove(product_id, count)

        serializer = BasketItemSerializer(cart.get_items_data(), many=True)
        return Response(serializer.data)


class OrderView(APIView):
    def get_permissions(self):
        if self.request.method == 'POST':
            return [AllowAny()]
        return [IsAuthenticated()]

    def get(self, request):
        orders = (Order.objects
                  .filter(user=request.user)
                  .exclude(status='cart')
                  .prefetch_related('products__product__images')
                  .order_by('-createdAt'))
        serializer = OrderSerializer(orders, many=True)
        return Response(serializer.data)

    def post(self, request):
        cart = Cart(request)
        cart_items = cart.get_items_data()

        if not cart_items:
            return Response({"error": "Корзина пуста"}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            if request.user.is_authenticated:
                # Берем существующую корзину из БД
                order = Order.objects.filter(user=request.user, status='cart').first()
                if not order:
                    order = Order.objects.create(user=request.user, status='cart')

                # Обновляем цены на актуальные перед оформлением
                for item in order.products.select_related('product'):
                    item.price = item.product.price
                    item.save()
            else:
                # Для анонимов: создаем новый заказ и переносим товары
                order = Order.objects.create(user=None, status='cart')
                for item_data in cart_items:
                    OrderItem.objects.create(
                        order=order,
                        product=item_data['product'],
                        count=item_data['count'],
                        price=item_data['product'].price,
                    )
                cart.clear()

            items = order.products.all()
            order.totalCost = sum(item.price * item.count for item in items)
            order.save()

        return Response({"orderId": order.pk})


class OrderDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        order = get_object_or_404(Order.objects.prefetch_related('products__product__images'), pk=pk)

        if order.user is not None and order.user != request.user:
            return Response({"error": "Доступ запрещен"}, status=status.HTTP_403_FORBIDDEN)

        if request.user.is_authenticated and not order.fullName:
            profile = getattr(request.user, 'profile', None)
            if profile:
                order.fullName = profile.fullName
                order.email = profile.email
                order.phone = profile.phone

        serializer = OrderSerializer(order)
        return Response(serializer.data)

    def post(self, request, pk):
        with transaction.atomic():
            order = get_object_or_404(Order.objects.select_for_update(), pk=pk)
            data = request.data

            if not request.user.is_authenticated and data.get('username') and data.get('password'):
                user = authenticate(request, username=data.get('username'), password=data.get('password'))
                if user:
                    login(request, user)
                    order.user = user

                    cart = Cart(request)
                    session_cart = request.session.get('cart', {})
                    for p_id, count in session_cart.items():
                        cart.add(p_id, count)
                    request.session['cart'] = {}
                else:
                    return Response({"error": "Invalid credentials"}, status=400)

            elif request.user.is_authenticated and order.user is None:
                order.user = request.user

            # 1. Проверка остатков и списание (только если заказ еще в корзине)
            if order.status == 'cart':
                items = order.products.select_related('product').all()
                for item in items:
                    product = Product.objects.select_for_update().get(pk=item.product.pk)
                    if product.count < item.count:
                        return Response(
                            {"error": f"Товар '{product.title}' закончился (доступно: {product.count})"},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                    product.count -= item.count
                    product.save()

            # 2. Логика доставки
            settings = DeliverySettings.objects.first() or DeliverySettings(
                price_ordinary=200,
                threshold_ordinary=2000,
                price_express=500
            )

            # Считаем чистую стоимость товаров
            items = order.products.all()
            products_cost = sum(item.price * item.count for item in items)

            # Проверяем, есть ли хоть один товар с платной доставкой
            # Если хотя бы у одного False — доставка может быть платной
            all_free = all(item.product.freeDelivery for item in items)
            delivery_type = data.get('deliveryType', 'ordinary')
            delivery_cost = 0

            # Расчет стоимости доставки
            if delivery_type == 'express':
                # Экспресс всегда платный
                delivery_cost = settings.price_express
            elif delivery_type == 'ordinary' and not all_free:
                # Обычная доставка
                if products_cost < settings.threshold_ordinary:
                    delivery_cost = settings.price_ordinary

            if delivery_cost == 0 and delivery_type != 'express':
                delivery_type = 'free'

            # 3. Сохранение данных
            order.fullName = data.get('fullName', order.fullName)
            order.email = data.get('email', order.email)
            order.phone = data.get('phone', order.phone)
            order.city = data.get('city', order.city)
            order.address = data.get('address', order.address)

            order.deliveryType = delivery_type
            order.paymentType = data.get('paymentType', order.paymentType)
            order.totalCost = products_cost + delivery_cost
            order.status = 'pending'
            order.save()

        return Response({"orderId": order.pk}, status=status.HTTP_200_OK)


class PaymentView(APIView):
    def get(self, request, pk):
        order = get_object_or_404(Order, pk=pk)
        template = "frontend/paymentsomeone.html" if order.paymentType == 'someone' else "frontend/payment.html"
        return render(request, template, {"pk": pk})

    def post(self, request, pk):
        try:
            order = Order.objects.get(pk=pk)
        except Order.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        number = str(request.data.get('number', ''))
        name = request.data.get('name')
        month = request.data.get('month')
        year = request.data.get('year')
        code = request.data.get('code')

        try:
            num_int = int(number)
            if num_int % 2 == 0 and not number.endswith('0'):
                order.status = 'accepted'
                order.payment_error = None
                order.save()
                return Response(status=status.HTTP_200_OK)
            else:
                raise ValueError("Некорректный номер")
        except (ValueError, TypeError):
            order.status = 'payment_error'
            errors = [
                "Недостаточно средств",
                "Сервер банка недоступен",
                "Превышен лимит операций",
                "Некорректный номер счета"
            ]
            order.payment_error = random.choice(errors)
            order.save()
            return Response({"error": order.payment_error}, status=status.HTTP_400_BAD_REQUEST)
