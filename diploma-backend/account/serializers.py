from rest_framework import serializers
from .models import Profile


class ProfileSerializer(serializers.ModelSerializer):
    avatar = serializers.SerializerMethodField()

    class Meta:
        model = Profile
        fields = ["fullName", "email", "phone", "avatar"]

    def get_avatar(self, obj):
        if obj.avatar:
            return {"src": obj.avatar.url, "alt": obj.fullName}
        return {"src": None, "alt": "no avatar"}
