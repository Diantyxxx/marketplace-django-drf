from django.contrib import admin
from .models import Category, Product, Review, ProductImage, Tag, Specification, Sale


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 3


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ['name']


@admin.register(Specification)
class SpecificationAdmin(admin.ModelAdmin):
    list_display = ['name', 'value']


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['display_title', 'parent', 'image']

    def display_title(self, obj):
        if obj.parent:
            return f"↳ {obj.title}"
        return obj.title

    display_title.short_description = 'Название категории'


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['title', 'price', 'count', 'category', 'date', 'limited_edition', 'sort_index', 'freeDelivery']
    inlines = [ProductImageInline]
    filter_horizontal = ['tags', 'specifications']
    list_filter = ['category', 'date', 'tags']
    search_fields = ['title', 'description']


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['product', 'author', 'email', 'text', 'rate', 'date']
    list_filter = ['rate', 'date']
    search_fields = ['text', 'author', 'email']


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ['product', 'salePrice', 'dateFrom', 'dateTo']
    list_filter = ['dateFrom', 'dateTo']
