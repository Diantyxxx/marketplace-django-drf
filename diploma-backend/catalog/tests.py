from datetime import timedelta

from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from account.models import Profile
from catalog.models import Category, Product, Review, Sale, Tag


class CatalogTestCase(APITestCase):
    def setUp(self):
        # Создаем категорию и подкатегорию
        self.category = Category.objects.create(title='Electronics')
        self.subcategory = Category.objects.create(title='Phones', parent=self.category)

        # Создаем тег
        self.tag = Tag.objects.create(name='Sale')

        # Создаем несколько товаров
        self.product1 = Product.objects.create(
            title='iPhone 15',
            price=1000.00,
            count=10,
            category=self.subcategory,
            freeDelivery=True
        )
        self.product1.tags.add(self.tag)

        self.product2 = Product.objects.create(
            title='Nokia 3310',
            price=50.00,
            count=0,
            category=self.subcategory,
            freeDelivery=False
        )

        # Создаем пользователя для отзывов
        self.user = User.objects.create_user(
            username='testuser',
            password='password123'
        )
        self.profile = Profile.objects.create(
            user=self.user,
            fullName='Test User',
            email='test@example.com'
        )

        self.product_list = reverse('catalog:catalog-list')

    def test_get_catalog_list(self):
        """Проверка получения списка товаров"""
        response = self.client.get(self.product_list)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Проверяем пагинацию
        self.assertIn('items', response.data)  # noqa
        self.assertEqual(len(response.data['items']), 2)  # noqa

    def test_filter_by_name(self):
        """Проверка фильтрации по имени"""
        response = self.client.get(self.product_list, {'filter[name]': 'iPhone'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['items']), 1)  # noqa
        self.assertEqual(response.data['items'][0]['title'], 'iPhone 15')  # noqa

    def test_filter_by_available(self):
        """Проверка фильтра 'только в наличии'"""
        response = self.client.get(self.product_list, {'filter[available]': 'true'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['items']), 1)  # noqa
        self.assertEqual(response.data['items'][0]['title'], 'iPhone 15')  # noqa

    def test_create_review_authenticated(self):
        """Проверка создания отзыва авторизованным пользователем"""
        self.client.login(username='testuser', password='password123')
        url = reverse('catalog:product-review', kwargs={'pk': self.product1.pk})
        data = {
            'text': 'Great phone!',
            'rate': 5,
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Review.objects.count(), 1)

        # Проверяем, что рейтинг товара обновился
        self.product1.refresh_from_db()
        self.assertEqual(float(self.product1.rating), 5.0)

    def test_create_review_anonymous_denied(self):
        """Проверка, что аноним не может оставить отзыв (по твоим permissions)"""
        url = reverse('catalog:product-review', kwargs={'pk': self.product1.pk})
        data = {'text': 'Bad', 'rate': 1}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_get_categories_tree(self):
        """Проверка получения дерева категорий"""
        url = reverse('catalog:categories-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Проверяем, что вернулась родительская категория, а внутри неё — подкатегория
        self.assertEqual(response.data[0]['title'], 'Electronics')  # noqa
        self.assertEqual(response.data[0]['subcategories'][0]['title'], 'Phones')  # noqa

    def test_get_tags_filter_by_category(self):
        """Проверка фильтрации тегов по категории"""
        other_cat = Category.objects.create(title='Food')
        other_tag = Tag.objects.create(name='Fresh')
        Product.objects.create(
            title='Apple',
            price=1,
            count=1,
            category=other_cat
        ).tags.add(other_tag)

        url = reverse('catalog:tags-list')
        response = self.client.get(url, {'category': self.subcategory.id})  # noqa
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)  # noqa
        self.assertEqual(response.data[0]['name'], 'Sale')  # noqa

        url = reverse('catalog:tags-list')
        response = self.client.get(url, {'category': other_cat.id})  # noqa
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)  # noqa
        self.assertEqual(response.data[0]['name'], 'Fresh')  # noqa

    def test_get_active_sales(self):
        """Проверка получения только активных акций"""
        # Актуальная акция
        Sale.objects.create(
            product=self.product1,
            salePrice=800,
            dateFrom=timezone.now(),
            dateTo=timezone.now() + timedelta(days=7)
        )
        # Просроченная акция
        Sale.objects.create(
            product=self.product2,
            salePrice=40,
            dateFrom=timezone.now() - timedelta(days=10),
            dateTo=timezone.now() - timedelta(days=1)
        )

        url = reverse('catalog:sales-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Должна вернуться только 1 акция из 2
        self.assertEqual(len(response.data['items']), 1)  # noqa
        self.assertEqual(float(response.data['items'][0]['salePrice']), 800.0)  # noqa
