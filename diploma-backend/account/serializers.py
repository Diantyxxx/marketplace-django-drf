from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from account.models import Profile


class ProfileSerializer(serializers.ModelSerializer):
    avatar = serializers.SerializerMethodField()

    class Meta:
        model = Profile
        fields = ['fullName', 'email', 'phone', 'avatar']

    @extend_schema_field(OpenApiTypes.OBJECT)
    def get_avatar(self, obj):
        if obj.avatar:
            return {'src': obj.avatar.url, 'alt': obj.fullName}
        return {'src': None, 'alt': 'no avatar'}
