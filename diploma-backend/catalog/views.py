from django.db import transaction
from django.db.models import Count, Sum, Avg
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.generics import ListAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated, AllowAny, IsAdminUser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from .models import Product, Category, Sale, Tag, Review
from .serializers import ProductSerializer, ReviewSerializer, CategorySerializer, SaleSerializer, TagSerializer


class CatalogPagination(PageNumberPagination):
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


class ProductViewSet(ModelViewSet):
    pagination_class = CatalogPagination

    def get_serializer_class(self):
        return ProductSerializer

    def get_queryset(self):
        queryset = Product.objects.select_related('category').prefetch_related(
            'images', 'tags', 'reviews', 'specifications',
        ).annotate(
            bought_count=Coalesce(Sum('orderitem__count'), 0),
            reviews_count=Count('reviews'),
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
            category = Category.objects.filter(id=category_id).prefetch_related('subcategories').first()
            if category:
                category_ids = [category.id] + list(category.subcategories.values_list('id', flat=True))  # type: ignore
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
            order_by = f"-{order_by}"

        return queryset.order_by(order_by)

    def get_permissions(self):
        if self.action == 'create_review':
            return [IsAuthenticated()]
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminUser()]
        return [AllowAny()]

    @action(detail=True, methods=['post'], url_path='reviews')
    def create_review(self, request, pk=None):
        product = self.get_object()
        data = request.data.copy()

        if request.user.is_authenticated:
            data['author'] = request.user.profile.fullName or request.user.username
            data['email'] = request.user.email or request.user.profile.email

        serializer = ReviewSerializer(data=data)

        if serializer.is_valid():
            with transaction.atomic():
                serializer.save(product=product)
                product.rating = product.reviews.aggregate(Avg('rate'))['rate__avg'] or 0
                product.save()

            reviews = Review.objects.filter(product=product).order_by('-date')
            return Response(ReviewSerializer(reviews, many=True).data)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'])
    def banners(self, request):
        # Выбираем 3 случайных товара
        queryset = self.get_queryset().order_by('?')[:3]
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def popular(self, request):
        # Топ-8 товаров: сначала по индексу сортировки, затем по покупкам
        queryset = self.get_queryset().order_by('sort_index', '-bought_count')[:8]
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def limited(self, request):
        # До 16 товаров с галочкой "ограниченный тираж"
        queryset = self.get_queryset().filter(limited_edition=True)[:16]
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class CategoryListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        categories = Category.objects.filter(parent__isnull=True).prefetch_related('subcategories')
        serializer = CategorySerializer(categories, many=True)
        return Response(serializer.data)


class SalesView(ListAPIView):
    serializer_class = SaleSerializer
    pagination_class = CatalogPagination
    permission_classes = [AllowAny]

    def get_queryset(self):
        return (
            Sale.objects
            .filter(dateTo__gte=timezone.now().date())
            .select_related('product')
            .prefetch_related('product__images')
            .order_by('dateTo')
        )


class TagListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        category_id = request.query_params.get('category')

        if category_id:
            queryset = Tag.objects.filter(products__category_id=category_id).distinct()
        else:
            queryset = Tag.objects.all()

        serializer = TagSerializer(queryset, many=True)
        return Response(serializer.data)
