from django.urls import path

from account.views import (AvatarUpdateView, PasswordUpdateView, ProfileView,
                           SignInView, SignOutView, SignUpView)

app_name = 'account'

urlpatterns = [
    path('profile', ProfileView.as_view(), name='profile'),
    path('profile/avatar', AvatarUpdateView.as_view(), name='profile-avatar'),
    path('profile/password', PasswordUpdateView.as_view(), name='profile-password'),
    path('sign-up', SignUpView.as_view(), name='sign-up'),
    path('sign-in', SignInView.as_view(), name='sign-in'),
    path('sign-out', SignOutView.as_view(), name='sign-out'),
]
