import json

from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.models import User
from django.db import transaction
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from orders.cart import Cart
from .models import Profile
from .serializers import ProfileSerializer


class SignUpView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        data = json.loads(request.body)
        username = data.get("username")
        password = data.get("password")
        name = data.get('name')

        if not username or not password:
            return Response({"error": "Fields missing"}, status=status.HTTP_400_BAD_REQUEST)

        if User.objects.filter(username=username).exists():
            return Response({"error": "User exists"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                user = User.objects.create_user(username=username, password=password)
                Profile.objects.create(user=user, fullName=name or username)

            login(request, user)
            return Response(status=status.HTTP_200_OK)
        except Exception as exc:
            return Response({"error": str(exc)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class SignInView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        data = json.loads(request.body)
        username = data.get("username")
        password = data.get("password")

        if not username or not password:
            return Response({"error": "Fields missing"}, status=status.HTTP_400_BAD_REQUEST)

        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            cart = Cart(request)
            session_cart = request.session.get('cart', {})
            for p_id, count in session_cart.items():
                cart.add(p_id, count)
            request.session['cart'] = {}
            request.session.modified = True
            return Response(status=status.HTTP_200_OK)

        return Response({"error": "Invalid credentials"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class SignOutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_200_OK)


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = request.user.profile
        serializer = ProfileSerializer(profile)
        return Response(serializer.data)

    def post(self, request):
        profile = request.user.profile
        data = request.data
        serializer = ProfileSerializer(profile, data=data, partial=True)

        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AvatarUpdateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        profile = request.user.profile
        file = request.FILES.get("avatar")

        if file:
            if file.size > 2 * 1024 * 1024:
                return Response(
                    {"error": "The file is too large (max. 2MB)"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if profile.avatar:
                profile.avatar.delete(save=False)

            profile.avatar = file
            profile.save()
            return Response(status=status.HTTP_200_OK)

        return Response({"error": "File not found"}, status=status.HTTP_400_BAD_REQUEST)


class PasswordUpdateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        current_password = request.data.get("currentPassword")
        new_password = request.data.get("newPassword")

        if not user.check_password(current_password):
            return Response(
                {"currentPassword": ["The current password is entered incorrectly"]},
                status=status.HTTP_400_BAD_REQUEST
            )

        user.set_password(new_password)
        user.save()

        update_session_auth_hash(request, user)

        return Response(status=status.HTTP_200_OK)
