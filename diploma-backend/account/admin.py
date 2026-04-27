from django import forms
from django.contrib import admin
from django.contrib.auth.models import User

from account.models import Profile


class ProfileAdminForm(forms.ModelForm):
    is_active = forms.BooleanField(label='Активен', required=False)

    class Meta:
        model = Profile
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.user:
            self.fields['is_active'].initial = self.instance.user.is_active

    def save(self, commit=True):
        profile = super().save(commit=False)
        if profile.user:
            profile.user.is_active = self.cleaned_data['is_active']
            profile.user.save()
        if commit:
            profile.save()
        return profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    form = ProfileAdminForm
    list_display = ('user', 'fullName', 'get_is_active', 'email')
    fields = ('user', 'fullName', 'email', 'phone', 'avatar', 'is_active')
    search_fields = ('fullName', 'user__username', 'email')
    readonly_fields = ('user',)

    actions = ['soft_delete_users', 'restore_users']

    @admin.display(boolean=True, description='Активен')
    def get_is_active(self, obj):
        return obj.user.is_active

    @admin.action(description='Деактивировать (мягко)')
    def soft_delete_users(self, request, queryset):
        user_ids = queryset.values_list('user_id', flat=True)
        User.objects.filter(id__in=user_ids).update(is_active=False)
        self.message_user(request, 'Выбранные пользователи деактивированы.')

    @admin.action(description='Восстановить (сделать активным)')
    def restore_users(self, request, queryset):
        user_ids = queryset.values_list('user_id', flat=True)
        User.objects.filter(id__in=user_ids).update(is_active=True)
        self.message_user(request, 'Доступ пользователям восстановлен.')

    def has_delete_permission(self, request, obj=None):
        # Запрещаем физическое удаление из БД
        return False

    def get_actions(self, request):
        actions = super().get_actions(request)
        if 'delete_selected' in actions:
            del actions['delete_selected']
        return actions
