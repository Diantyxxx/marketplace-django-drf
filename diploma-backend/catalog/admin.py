from django.contrib import admin
from django.utils.safestring import mark_safe

from catalog.models import (Category, Product, ProductImage, Review, Sale,
                            Specification, Tag)


class SoftDeleteAdmin(admin.ModelAdmin):
    """Базовый класс для мягкого удаления"""

    # Скрываем стандартное массовое удаление
    def get_actions(self, request):
        actions = super().get_actions(request)
        if 'delete_selected' in actions:
            del actions['delete_selected']
        return actions

    # Переопределяем одиночное удаление
    def delete_model(self, request, obj):
        obj.active = False
        obj.save()
        self.message_user(
            request,
            f'Элемент "{obj}" успешно перемещен в архив (мягкое удаление).'
        )

    # Добавляем массовое мягкое удаление
    actions = ['permanent_delete_disabled']

    @admin.action(description='Удалить выбранные элементы (мягко)')
    def permanent_delete_disabled(self, request, queryset):
        queryset.update(active=False)
        self.message_user(request, 'Выбранные элементы деактивированы.')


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
class CategoryAdmin(SoftDeleteAdmin):
    list_display = ['get_thumbnail', 'display_title', 'parent', 'image', 'active']
    list_editable = ['active']

    @admin.display(description='Миниатюра')
    def get_thumbnail(self, obj):
        if obj.image:
            return mark_safe(
                f"<img src='{obj.image.url}' width='50' height='50' "
                f"style='object-fit: cover; border-radius: 4px;' />")
        return 'Нет фото'

    @admin.display(description='Название категории')
    def display_title(self, obj):
        if obj.parent:
            return f'↳ {obj.title}'
        return obj.title

    def has_delete_permission(self, request, obj=None):
        # Запрещаем физическое удаление из БД
        return False


@admin.register(Product)
class ProductAdmin(SoftDeleteAdmin):
    list_display = [
        'get_thumbnail', 'title', 'price', 'count', 'active',
        'category', 'date', 'limited_edition', 'sort_index', 'freeDelivery'
    ]
    list_editable = ['active', 'price', 'count']
    inlines = [ProductImageInline]
    filter_horizontal = ['tags', 'specifications']
    list_filter = ['category', 'active', 'date', 'tags']
    search_fields = ['title', 'description']

    @admin.display(description='Миниатюра')
    def get_thumbnail(self, obj):
        img = obj.images.first()
        if img and img.image:
            return mark_safe(
                f"<img src='{img.image.url}' width='50' height='50' "
                f"style='object-fit: cover; border-radius: 4px;' />")
        return 'Нет фото'

    def has_delete_permission(self, request, obj=None):
        # Запрещаем физическое удаление из БД
        return False


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['product', 'author', 'email', 'text', 'rate', 'date']
    list_filter = ['rate', 'date', 'product']
    search_fields = ['text', 'author', 'email', 'product__title']


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ['product', 'salePrice', 'dateFrom', 'dateTo']
    list_filter = ['dateFrom', 'dateTo']
