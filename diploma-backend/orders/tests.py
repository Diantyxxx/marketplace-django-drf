import json

from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from catalog.models import Category, Product
from orders.models import DeliverySettings, Order, OrderItem


class OrdersTestCase(APITestCase):
    def setUp(self):
        # Подготовка данных
        self.user = User.objects.create_user(
            username='testuser',
            password='password123',
        )
        self.category = Category.objects.create(title='Test Category')

        # Товар для обычной доставки
        self.product_paid = Product.objects.create(
            title='Cheap Phone',
            price=500,
            count=10,
            category=self.category,
            freeDelivery=False,
        )
        # Товар для бесплатной доставки
        self.product_free = Product.objects.create(
            title='Expensive Phone',
            price=1500,
            count=10,
            category=self.category,
            freeDelivery=True,
        )

        # Настройки доставки
        self.settings = DeliverySettings.objects.create(
            price_ordinary=200,
            threshold_ordinary=2000,
            price_express=500
        )

        self.basket_url = reverse('orders:basket')
        self.orders_url = reverse('orders:orders')

    def test_anonymous_cart_session(self):
        """Проверка добавления в корзину анонимом (сессии)"""
        data = {'id': self.product_paid.id, 'count': 2}  # noqa
        response = self.client.post(self.basket_url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.session['cart'][str(self.product_paid.id)], 2)  # noqa

    def test_authenticated_cart_db(self):
        """Проверка добавления в корзину авторизованным (БД)"""
        self.client.force_authenticate(user=self.user)  # noqa
        data = {'id': self.product_paid.id, 'count': 2}  # noqa
        self.client.post(self.basket_url, data)

        # Проверяем, что в БД создался заказ-корзина
        order_cart = Order.objects.get(user=self.user, status='cart')
        self.assertEqual(order_cart.products.count(), 1)  # noqa
        self.assertEqual(order_cart.products.first().count, 2)  # noqa

    def test_cart_synchronization_logic(self):
        """
        Проверка переноса анонимной корзины в БД
        при логине и корректности хранения (сессия и БД)
        """
        # 1. Аноним добавляет товар
        data = {'id': self.product_paid.id, 'count': 5}  # noqa
        self.client.post(self.basket_url, data)
        self.assertEqual(self.client.session['cart'][str(self.product_paid.id)], 5)  # noqa

        # 2. Логинимся
        login_data = {
            'username': 'testuser',
            'password': 'password123'
        }
        self.client.post(
            reverse('account:sign-in'),
            data=json.dumps(login_data),
            content_type='application/json'
        )

        # 3. ПРОВЕРЯЕМ ЛОГИКУ: в сессии пусто, в БД появилось
        self.assertEqual(self.client.session.get('cart'), {})  # Сессия очистилась

        order_cart = Order.objects.get(user=self.user, status='cart')
        db_item = order_cart.products.get(product=self.product_paid)  # noqa
        self.assertEqual(db_item.count, 5)

    def test_delivery_logic_ordinary_paid(self):
        """Тест: Обычная доставка ПЛАТНАЯ (сумма < 2000)"""
        order = Order.objects.create(user=self.user, status='cart')
        OrderItem.objects.create(
            order=order,
            product=self.product_paid,
            count=1,
            price=500,
        )

        self.client.force_authenticate(user=self.user)  # noqa
        url = reverse('orders:order-detail', kwargs={'pk': order.pk})

        # Подтверждаем заказ с обычной доставкой
        data = {'deliveryType': 'ordinary', 'city': 'Moscow', 'address': 'Test St'}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        order.refresh_from_db()
        # 500 (товар) + 200 (доставка) = 700
        self.assertEqual(float(order.totalCost), 700.0)
        self.assertEqual(order.deliveryType, 'ordinary')

    def test_delivery_logic_ordinary_free_by_price(self):
        """Тест: Обычная доставка БЕСПЛАТНАЯ (сумма > 2000)"""
        order = Order.objects.create(user=self.user, status='cart')
        OrderItem.objects.create(
            order=order,
            product=self.product_paid,
            count=5,
            price=500,
        )  # Сумма 2500

        self.client.force_authenticate(user=self.user)  # noqa
        url = reverse('orders:order-detail', kwargs={'pk': order.pk})
        data = {'deliveryType': 'ordinary'}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        order.refresh_from_db()
        self.assertEqual(float(order.totalCost), 2500.0)
        self.assertEqual(order.deliveryType, 'free')

    def test_delivery_logic_ordinary_free_by_freeDelivery(self):
        """
        Тест: Обычная доставка БЕСПЛАТНАЯ
        (товар с бесплатной доставкой и сумма < 2000)
        """
        order = Order.objects.create(user=self.user, status='cart')
        OrderItem.objects.create(
            order=order,
            product=self.product_free,
            count=1,
            price=1500,
        )

        self.client.force_authenticate(user=self.user)  # noqa
        url = reverse('orders:order-detail', kwargs={'pk': order.pk})
        data = {'deliveryType': 'ordinary'}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        order.refresh_from_db()
        self.assertEqual(float(order.totalCost), 1500.0)
        self.assertEqual(order.deliveryType, 'free')

    def test_express_delivery_always_paid(self):
        """Тест: Экспресс-доставка всегда платная (500)"""
        order = Order.objects.create(user=self.user, status='cart')
        OrderItem.objects.create(
            order=order,
            product=self.product_free,
            count=1,
            price=1500,
        )

        self.client.force_authenticate(user=self.user)  # noqa
        url = reverse('orders:order-detail', kwargs={'pk': order.pk})

        data = {'deliveryType': 'express'}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        order.refresh_from_db()
        # 1500 + 500 = 2000
        self.assertEqual(float(order.totalCost), 2000.0)
        self.assertEqual(order.deliveryType, 'express')

    def test_cart_merge_on_login(self):
        """Тест: товары из анонимной сессии переносятся в БД при логине"""
        # 1. Добавляем товар анонимно
        basket_data = {'id': self.product_paid.id, 'count': 3}  # noqa
        self.client.post(self.basket_url, basket_data)

        # 2. Логинимся через API
        login_data = {
            'username': 'testuser',
            'password': 'password123'
        }
        sign_in_url = reverse('account:sign-in')
        response = self.client.post(
            sign_in_url,
            data=json.dumps(login_data),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # 3. Проверяем БД
        order_cart = Order.objects.get(user=self.user, status='cart')
        item = order_cart.products.get(product=self.product_paid)  # noqa
        self.assertEqual(item.count, 3)

        # 4. Проверяем, что сессия очистилась
        self.assertEqual(self.client.session.get('cart'), {})

    def test_payment_success(self):
        """Тест: успешная оплата (четный номер, не на 0)"""
        order = Order.objects.create(user=self.user, status='pending', totalCost=1000)

        url = reverse('payment-detail', kwargs={'pk': order.pk})
        data = {'number': '1234567812345678'}  # Четное, 16 цифр
        self.client.force_authenticate(user=self.user)  # noqa
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        order.refresh_from_db()
        self.assertEqual(order.status, 'accepted')
        self.assertIsNone(order.payment_error)

    def test_payment_fail_odd_number(self):
        """Тест: ошибка оплаты (нечетный номер)"""
        order = Order.objects.create(user=self.user, status='pending', totalCost=1000)

        url = reverse('payment-detail', kwargs={'pk': order.pk})
        data = {'number': '1234567812345671'}  # Нечетное
        self.client.force_authenticate(user=self.user)  # noqa
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        order.refresh_from_db()
        self.assertEqual(order.status, 'payment_error')
        self.assertIsNotNone(order.payment_error)

    def test_payment_fail_ends_with_zero(self):
        """Тест: ошибка оплаты (номер заканчивается на 0)"""
        order = Order.objects.create(user=self.user, status='pending', totalCost=1000)

        url = reverse('payment-detail', kwargs={'pk': order.pk})
        data = {'number': '1234567812345670'}  # Заканчивается на 0
        self.client.force_authenticate(user=self.user)  # noqa
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        order.refresh_from_db()
        self.assertEqual(order.status, 'payment_error')
        self.assertIsNotNone(order.payment_error)
