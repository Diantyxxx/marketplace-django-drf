from django.contrib import admin

from catalog.admin import SoftDeleteAdmin
from orders.models import DeliverySettings, Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    raw_id_fields = ('product',)


@admin.register(Order)
class OrderAdmin(SoftDeleteAdmin):
    list_display = ('id', 'fullName', 'totalCost', 'status', 'active', 'createdAt')
    list_editable = ('status', 'active')
    list_filter = ('status', 'active', 'deliveryType', 'paymentType')
    search_fields = ('fullName', 'email', 'phone')
    inlines = [OrderItemInline]

    def has_delete_permission(self, request, obj=None):
        # Запрещаем физическое удаление из БД
        return False


@admin.register(DeliverySettings)
class DeliverySettingsAdmin(admin.ModelAdmin):
    list_display = ('price_ordinary', 'threshold_ordinary', 'price_express')

    def has_add_permission(self, request):
        if DeliverySettings.objects.exists():
            return False
        return True

    def has_delete_permission(self, request, obj=None):
        return False
