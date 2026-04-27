from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from catalog.serializers import ProductImageSerializer
from orders.models import Order, OrderItem


class BasketItemSerializer(serializers.Serializer):
    id = serializers.IntegerField(source='product.id')
    title = serializers.CharField(source='product.title')
    price = serializers.DecimalField(max_digits=10, decimal_places=2)
    count = serializers.IntegerField()
    images = serializers.SerializerMethodField()

    @extend_schema_field(ProductImageSerializer(many=True))
    def get_images(self, obj):
        product = obj.product if hasattr(obj, 'product') else obj['product']
        return ProductImageSerializer(product.images.all(), many=True).data


class OrderProductSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source='product.id')
    title = serializers.CharField(source='product.title')
    description = serializers.CharField(source='product.description')
    shortDescription = serializers.CharField(source='product.description')
    freeDelivery = serializers.BooleanField(source='product.freeDelivery')
    images = serializers.SerializerMethodField()
    price = serializers.DecimalField(max_digits=10, decimal_places=2)
    count = serializers.IntegerField()

    class Meta:
        model = OrderItem
        fields = [
            'id', 'price', 'count', 'title', 'description',
            'shortDescription', 'freeDelivery', 'images',
        ]

    @extend_schema_field(ProductImageSerializer(many=True))
    def get_images(self, obj):
        return ProductImageSerializer(obj.product.images.all(), many=True).data


class OrderSerializer(serializers.ModelSerializer):
    products = OrderProductSerializer(many=True, read_only=True)
    createdAt = serializers.DateTimeField(format='%Y-%m-%d %H:%M')
    deliveryType = serializers.CharField(
        source='get_deliveryType_display',
        read_only=True,
    )
    paymentType = serializers.CharField(
        source='get_paymentType_display',
        read_only=True,
    )
    status = serializers.CharField(source='get_status_display', read_only=True)
    paymentError = serializers.CharField(source='payment_error', read_only=True)

    class Meta:
        model = Order
        fields = [
            'id', 'createdAt', 'fullName', 'email', 'phone',
            'deliveryType', 'paymentType', 'totalCost', 'status',
            'city', 'address', 'products', 'paymentError'
        ]
