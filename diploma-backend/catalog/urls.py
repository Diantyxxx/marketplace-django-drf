from django.urls import path

from catalog.views import (CategoryListView, ProductViewSet, SalesView,
                           TagListView)

app_name = 'catalog'

urlpatterns = [
    path('banners', ProductViewSet.as_view({'get': 'banners'}), name='banners'),
    path('catalog', ProductViewSet.as_view({'get': 'list'}), name='catalog-list'),
    path('categories', CategoryListView.as_view(), name='categories-list'),
    path(
        'products/popular',
        ProductViewSet.as_view({'get': 'popular'}),
        name='products-popular'
    ),
    path(
        'products/limited',
        ProductViewSet.as_view({'get': 'limited'}),
        name='products-limited'
    ),
    path(
        'product/<int:pk>',
        ProductViewSet.as_view({'get': 'retrieve'}),
        name='product-detail'
    ),
    path(
        'product/<int:pk>/reviews',
        ProductViewSet.as_view({'post': 'create_review'}),
        name='product-review'
    ),
    path('sales', SalesView.as_view(), name='sales-list'),
    path('tags', TagListView.as_view(), name='tags-list'),
]
