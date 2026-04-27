import json

from django.contrib.auth import (authenticate, login, logout,
                                 update_session_auth_hash)
from django.contrib.auth.models import User
from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from account.models import Profile
from account.serializers import ProfileSerializer
from orders.cart import Cart


class SignUpView(APIView):
    """Регистрация нового пользователя."""
    permission_classes = [AllowAny]

    @extend_schema(
        summary='Регистрация',
        description='Создает нового пользователя и профиль. '
                    'Данные: username, password, name.',
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'username': {'type': 'string', 'example': 'ivan_ivanov'},
                    'password': {'type': 'string', 'example': 'secret123'},
                    'name': {'type': 'string', 'example': 'Иван Иванов'},
                },
                'required': ['username', 'password'],
            },
        },
        responses={
            200: None,
            400: {'type': 'object', 'properties': {'error': {'type': 'string'}}},
            500: {'type': 'object', 'properties': {'error': {'type': 'string'}}},
        }
    )
    def post(self, request):
        data = json.loads(request.body)
        username = data.get('username')
        password = data.get('password')
        name = data.get('name')

        if not username or not password:
            return Response(
                {'error': 'Fields missing'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if User.objects.filter(username=username).exists():
            return Response(
                {'error': 'User exists'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            with transaction.atomic():
                user = User.objects.create_user(username=username, password=password)
                Profile.objects.create(user=user, fullName=name or username)

            login(request, user)
            return Response(status=status.HTTP_200_OK)
        except Exception as exc:
            return Response(
                {'error': str(exc)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class SignInView(APIView):
    """Авторизация пользователя."""
    permission_classes = [AllowAny]

    @extend_schema(
        summary='Вход в систему',
        description='Аутентификация пользователя по логину и паролю. '
                    'При успехе создается сессия и происходит '
                    'склейка анонимной корзины с корзиной в БД.',
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'username': {'type': 'string', 'example': 'ivanov'},
                    'password': {'type': 'string', 'example': 'pass123'},
                },
                'required': ['username', 'password'],
            },
        },
        responses={
            200: None,
            400: {'type': 'object', 'properties': {'error': {'type': 'string'}}},
            500: {'type': 'object', 'properties': {'error': {'type': 'string'}}},
        }
    )
    def post(self, request):
        data = json.loads(request.body)
        username = data.get('username')
        password = data.get('password')

        if not username or not password:
            return Response(
                {'error': 'Fields missing'},
                status=status.HTTP_400_BAD_REQUEST
            )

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

        return Response(
            {'error': 'Invalid credentials'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


class SignOutView(APIView):
    """Выход из системы (деавторизация)."""
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary='Выход из аккаунта',
        description='Завершает текущую сессию пользователя '
                    'и аннулирует куки авторизации.',
        request=None,
        responses={200: None}
    )
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_200_OK)


class ProfileView(APIView):
    """Просмотр и редактирование данных профиля."""
    serializer_class = ProfileSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary='Получить данные профиля',
        description='Возвращает данные текущего авторизованного пользователя.',
        responses={200: ProfileSerializer}
    )
    def get(self, request):
        profile = request.user.profile
        serializer = ProfileSerializer(profile)
        return Response(serializer.data)

    @extend_schema(
        summary='Обновить данные профиля',
        description='Частично обновляет данные профиля (имя, email, телефон).',
        request=ProfileSerializer,
        responses={
            200: ProfileSerializer,
            400: {'type': 'object', 'description': 'Ошибки валидации'},
        }
    )
    def post(self, request):
        profile = request.user.profile
        data = request.data
        serializer = ProfileSerializer(profile, data=data, partial=True)

        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AvatarUpdateView(APIView):
    """Обновление аватара пользователя."""
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary='Загрузить новый аватар',
        description='Загрузка графического файла (до 2МБ) '
                    'для установки аватара пользователя. '
                    'Старый файл автоматически удаляется с сервера.',
        request={
            'multipart/form-data': {
                'type': 'object',
                'properties': {
                    'avatar': {'type': 'string', 'format': 'binary'},
                },
            },
        },
        responses={
            200: None,
            400: {'type': 'object', 'properties': {'error': {'type': 'string'}}},
        }
    )
    def post(self, request):
        profile = request.user.profile
        file = request.FILES.get('avatar')

        if file:
            if file.size > 2 * 1024 * 1024:
                return Response(
                    {'error': 'The file is too large (max. 2MB)'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if profile.avatar:
                profile.avatar.delete(save=False)

            profile.avatar = file
            profile.save()
            return Response(status=status.HTTP_200_OK)

        return Response({'error': 'File not found'}, status=status.HTTP_400_BAD_REQUEST)


class PasswordUpdateView(APIView):
    """Смена пароля текущего пользователя."""
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary='Смена пароля',
        description=(
                'Изменяет пароль текущего авторизованного пользователя. '
                'Требует подтверждения старого пароля. После успешной смены '
                'сессия обновляется автоматически, повторный вход не требуется.'
        ),
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'currentPassword': {'type': 'string'},
                    'newPassword': {'type': 'string'}
                },
                'required': ['currentPassword', 'newPassword']
            }
        },
        responses={200: None, 400: {
            'type': 'object',
            'properties': {
                'currentPassword': {
                    'type': 'array',
                    'items': {'type': 'string'},
                },
            },
        }}
    )
    def post(self, request):
        user = request.user
        current_password = request.data.get('currentPassword')
        new_password = request.data.get('newPassword')

        if not user.check_password(current_password):
            return Response(
                {'currentPassword': ['The current password is entered incorrectly']},
                status=status.HTTP_400_BAD_REQUEST
            )

        user.set_password(new_password)
        user.save()

        update_session_auth_hash(request, user)

        return Response(status=status.HTTP_200_OK)
