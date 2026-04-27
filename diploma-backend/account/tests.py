import json

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from account.models import Profile


class AccountTestCase(APITestCase):
    def setUp(self):
        # Создаем тестового пользователя для логина и профиля
        self.username = 'testuser'
        self.password = 'password123'
        self.user = User.objects.create_user(
            username=self.username,
            password=self.password
        )
        self.profile = Profile.objects.create(user=self.user, fullName='Test User')

        self.sign_up_url = reverse('account:sign-up')
        self.sign_in_url = reverse('account:sign-in')
        self.sign_out_url = reverse('account:sign-out')
        self.profile_url = reverse('account:profile')
        self.update_password_url = reverse('account:profile-password')
        self.update_avatar_url = reverse('account:profile-avatar')

    def test_registration_success(self):
        """Проверка успешной регистрации"""
        data = {
            'username': 'newuser',
            'password': 'newpassword123',
            'name': 'New User'
        }
        response = self.client.post(
            self.sign_up_url,
            data=json.dumps(data),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(User.objects.filter(username='newuser').exists())

    def test_login_success(self):
        """Проверка успешного входа"""
        data = {
            'username': self.username,
            'password': self.password
        }
        response = self.client.post(
            self.sign_in_url,
            data=json.dumps(data),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('_auth_user_id', self.client.session)

    def test_profile_get_authenticated(self):
        """Проверка получения профиля авторизованным пользователем"""
        self.client.force_authenticate(user=self.user)  # noqa
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['fullName'], 'Test User')  # noqa

    def test_profile_update(self):
        """Проверка обновления данных профиля"""
        self.client.force_authenticate(user=self.user)  # noqa
        data = {
            'fullName': 'Updated Name',
            'email': 'updated@example.com',
        }
        response = self.client.post(self.profile_url, data=data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.fullName, 'Updated Name')
        self.assertEqual(self.profile.email, 'updated@example.com')

    def test_logout(self):
        """Проверка выхода из системы"""
        self.client.force_authenticate(user=self.user)  # noqa
        response = self.client.post(self.sign_out_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_update_password(self):
        """Проверка смены пароля в профиле"""
        self.client.force_authenticate(user=self.user)  # noqa
        data = {
            'currentPassword': 'password123',
            'newPassword': 'password321',
        }
        response = self.client.post(self.update_password_url, data=data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.post(self.sign_out_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client.login(username='testuser', password='password321')
        self.assertIn('_auth_user_id', self.client.session)

    def test_update_avatar(self):
        """Проверка загрузки аватара"""
        self.client.force_authenticate(user=self.user)  # noqa

        # Создаем фиктивную картинку
        image = SimpleUploadedFile(
            'test_avatar.jpg',
            b'file_content',
            content_type='image/jpeg'
        )

        response = self.client.post(
            self.update_avatar_url,
            {'avatar': image},
            format='multipart'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.profile.refresh_from_db()  # noqa
        self.assertTrue(self.user.profile.avatar.name.startswith('profiles/'))  # noqa
