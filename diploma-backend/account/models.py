from django.contrib.auth.models import User
from django.db import models


def profile_avatar_directory_path(instance: 'Profile', filename: str) -> str:
    return f'profiles/profile_{instance.user.pk}/avatar/{filename}'


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    fullName = models.CharField(max_length=255)
    email = models.EmailField(unique=True, null=True, blank=True)
    phone = models.CharField(max_length=20, unique=True, null=True, blank=True)
    avatar = models.ImageField(
        null=True,
        blank=True,
        upload_to=profile_avatar_directory_path
    )

    def __str__(self):
        return f'Profile of {self.user.username}'
