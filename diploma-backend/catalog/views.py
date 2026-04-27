from django.db import transaction
from django.db.models import Avg, Count, Prefetch, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (OpenApiParameter, extend_schema,
                                   extend_schema_view)
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.generics import ListAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from catalog.models import Category, Product, Review, Sale, Tag
from catalog.serializers import (CategorySerializer, ProductSerializer,
                                 ReviewSerializer, SaleSerializer,
                                 TagSerializer)


class CatalogPagination(PageNumberPagination):
    """
    Кастомная пагинация для каталога.
    Формирует ответ с ключами 'items', 'currentPage' и
    'lastPage' для соответствия фронтенд-шаблону.
    """
    page_size = 20
    page_size_query_param = 'limit'
    page_query_param = 'currentPage'
    max_page_size = 100

    def get_paginated_response(self, data):
        return Response({
            'items': data,
            'currentPage': self.page.number,
            'lastPage': self.page.paginator.num_pages,
        })


@extend_schema_view(
    list=extend_schema(
        summary='Получение каталога товаров',
        description='Возвращает список товаров с фильтрацией, '
                    'сортировкой и пагинацией.',
        parameters=[
            OpenApiParameter(
                'filter[name]',
                OpenApiTypes.STR,
                description='Фильтр по названию',
            ),
            OpenApiParameter(
                'filter[minPrice]',
                OpenApiTypes.DECIMAL,
                description='Минимальная цена',
            ),
            OpenApiParameter(
                'filter[maxPrice]',
                OpenApiTypes.DECIMAL,
                description='Максимальная цена',
            ),
            OpenApiParameter('filter[freeDelivery]', OpenApiTypes.STR,
                             description='Только бесплатная доставка (true/false)'),
            OpenApiParameter(
                'filter[available]',
                OpenApiTypes.STR,
                description='Только в наличии (true/false)',
            ),
            OpenApiParameter('category', OpenApiTypes.INT, description='ID категории'),
            OpenApiParameter(
                'tags[]',
                OpenApiTypes.INT,
                description='Массив ID тегов',
                many=True,
            ),
            OpenApiParameter(
                'sort',
                OpenApiTypes.STR,
                description='Поле сортировки (rating, price, reviews, date)',
            ),
            OpenApiParameter(
                'sortType',
                OpenApiTypes.STR,
                description='Тип сортировки (inc, dec)',
            ),
        ]
    ),
    retrieve=extend_schema(
        summary='Детальная информация о товаре',
        description='Возвращает полную информацию о конкретном товаре по его ID.',
    ),
)
class ProductViewSet(ModelViewSet):
    """
    ViewSet для работы с товарами.
    Позволяет просматривать каталог, популярные, ограниченные товары и баннеры.
    """
    pagination_class = CatalogPagination

    def get_serializer_class(self):
        return ProductSerializer

    def get_queryset(self):
        queryset = (Product.objects
                    .filter(active=True)
                    .annotate(
                        bought_count=Coalesce(Sum('orderitem__count'), 0),
                        reviews_count=Count('reviews'),
                    )
                    .select_related('category')
                    .prefetch_related('images', 'tags', 'reviews', 'specifications')
                    )
        request: Request = self.request  # type: ignore

        name = request.query_params.get('filter[name]')
        min_price = request.query_params.get('filter[minPrice]')
        max_price = request.query_params.get('filter[maxPrice]')
        free_delivery = request.query_params.get('filter[freeDelivery]')
        available = request.query_params.get('filter[available]')
        category_id = request.query_params.get('category')
        tags = request.query_params.getlist('tags[]')

        if name:
            queryset = queryset.filter(title__icontains=name)
        if min_price:
            queryset = queryset.filter(price__gte=min_price)
        if max_price:
            queryset = queryset.filter(price__lte=max_price)
        if free_delivery == 'true':
            queryset = queryset.filter(freeDelivery=True)
        if available == 'true':
            queryset = queryset.filter(count__gt=0)
        if category_id:
            category = (Category.objects
                        .filter(id=category_id, active=True)
                        .prefetch_related('subcategories').first())
            if category:
                category_ids = [category.id] + list(category.subcategories  # noqa
                                                    .filter(active=True)
                                                    .values_list('id', flat=True))
                queryset = queryset.filter(category_id__in=category_ids)
        if tags:
            queryset = queryset.filter(tags__id__in=tags).distinct()

        sort_field = request.query_params.get('sort', 'date')
        sort_type = request.query_params.get('sortType', 'dec')

        sort_map = {
            'rating': 'bought_count',
            'price': 'price',
            'reviews': 'reviews_count',
            'date': 'date'
        }

        order_by = sort_map.get(sort_field, 'date')
        if sort_type == 'dec':
            order_by = f'-{order_by}'

        return queryset.order_by(order_by)

    def get_permissions(self):
        if self.action == 'create_review':
            return [IsAuthenticated()]
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminUser()]
        return [AllowAny()]

    @extend_schema(
        summary='Добавить отзыв к товару',
        description='Создает новый отзыв. '
                    'Рейтинг товара пересчитывается автоматически.',
        request=ReviewSerializer,
        responses={
            200: ReviewSerializer(many=True),
            400: {'type': 'object', 'description': 'Ошибки валидации'},
        },
    )
    @action(detail=True, methods=['post'], url_path='reviews')
    def create_review(self, request, pk=None):  # noqa
        """Добавление нового отзыва и пересчет рейтинга товара."""
        product = self.get_object()
        data = request.data.copy()

        if request.user.is_authenticated:
            data['author'] = request.user.profile.fullName or request.user.username
            data['email'] = request.user.email or request.user.profile.email

        serializer = ReviewSerializer(data=data)

        if serializer.is_valid():
            with transaction.atomic():
                serializer.save(product=product)
                product.rating = product.reviews.aggregate(
                    Avg('rate'),
                )['rate__avg'] or 0
                product.save()

            reviews = Review.objects.filter(product=product).order_by('-date')
            return Response(ReviewSerializer(reviews, many=True).data)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(
        summary='Товары для баннеров',
        description='Возвращает 3 случайных товара для отображения в рекламном блоке.',
        responses={200: ProductSerializer(many=True)}
    )
    @action(detail=False, methods=['get'])
    def banners(self, _request):
        """Выборка случайных товаров для рекламных баннеров."""
        # Выбираем 3 случайных товара
        queryset = self.get_queryset().order_by('?')[:3]
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @extend_schema(
        summary='Популярные товары',
        description='Возвращает топ-8 товаров, отсортированных по количеству покупок.',
        responses={200: ProductSerializer(many=True)}
    )
    @action(detail=False, methods=['get'])
    def popular(self, _request):
        """Список наиболее покупаемых товаров."""
        # Топ-8 товаров: сначала по индексу сортировки, затем по покупкам
        queryset = self.get_queryset().order_by('sort_index', '-bought_count')[:8]
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @extend_schema(
        summary='Лимитированная серия',
        description='Возвращает до 16 товаров с отметкой "limited_edition".',
        responses={200: ProductSerializer(many=True)}
    )
    @action(detail=False, methods=['get'])
    def limited(self, _request):
        """Товары с ограниченным тиражом (Limited Edition)."""
        # До 16 товаров с галочкой 'ограниченный тираж'
        queryset = self.get_queryset().filter(limited_edition=True)[:16]
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class CategoryListView(APIView):
    """Получение иерархического списка категорий."""
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]

    @extend_schema(
        summary='Дерево категорий',
        description='Возвращает иерархический список '
                    'активных категорий и их подкатегорий.',
        responses={200: CategorySerializer(many=True)}
    )
    def get(self, _request):
        categories = Category.objects.filter(
            parent__isnull=True,
            active=True
        ).prefetch_related(
            Prefetch('subcategories', queryset=Category.objects.filter(active=True))
        )
        serializer = CategorySerializer(categories, many=True)
        return Response(serializer.data)


class SalesView(ListAPIView):
    """Список товаров, участвующих в активных акциях."""
    serializer_class = SaleSerializer
    pagination_class = CatalogPagination
    permission_classes = [AllowAny]

    @extend_schema(
        summary='Список активных акций',
        description='Возвращает список товаров со скидкой, '
                    'у которых дата окончания акции еще не наступила.',
        responses={200: SaleSerializer(many=True)}
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return (
            Sale.objects
            .filter(dateTo__gte=timezone.now().date(), product__active=True)
            .select_related('product')
            .prefetch_related('product__images')
            .order_by('dateTo')
        )


class TagListView(APIView):
    """Получение списка доступных тегов (с фильтрацией по категории)."""
    serializer_class = TagSerializer
    permission_classes = [AllowAny]

    @extend_schema(
        summary='Список тегов',
        description='Возвращает список всех тегов или тегов, '
                    'привязанных к конкретной категории.',
        parameters=[
            OpenApiParameter(
                'category',
                OpenApiTypes.INT, description='ID категории для фильтрации тегов'
            )
        ],
        responses={200: TagSerializer(many=True)}
    )
    def get(self, request):
        category_id = request.query_params.get('category')

        if category_id:
            queryset = Tag.objects.filter(
                products__category_id=category_id,
                products__category__active=True,
                products__active=True
            ).distinct()
        else:
            queryset = Tag.objects.all()

        serializer = TagSerializer(queryset, many=True)
        return Response(serializer.data)
