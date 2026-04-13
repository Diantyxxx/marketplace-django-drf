from django.contrib import admin

from .models import OrderItem, Order, DeliverySettings


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    raw_id_fields = ('product',)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'fullName', 'totalCost', 'status', 'createdAt')
    list_filter = ('status', 'deliveryType', 'paymentType')
    search_fields = ('fullName', 'email')
    inlines = [OrderItemInline]


@admin.register(DeliverySettings)
class DeliverySettingsAdmin(admin.ModelAdmin):
    list_display = ('price_ordinary', 'threshold_ordinary', 'price_express')

    def has_add_permission(self, request):
        if DeliverySettings.objects.exists():
            return False
        return True

    def has_delete_permission(self, request, obj=None):
        return False
