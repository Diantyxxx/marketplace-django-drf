# API Megano Marketplace 🚀

АПИ для маркетплейса Megano. Реализован на стеке **Django + Django REST Framework**.

## 🛠 Технологии
- **Backend:** Django 6.0, DRF 3.17
- **Database:** SQLite (развернута в папке `/database`)
- **Documentation:** Swagger / Redoc (drf-spectacular)
- **Containerization:** Docker, Docker Compose
- **Quality Assurance:** Django Debug Toolbar, Django Integration Tests, coverage, mypy, flake8 
- **Static Hosting:** WhiteNoise

---

## 🚀 Способ 1: Запуск через Docker (Рекомендуемый)

Этот способ автоматически настроит окружение, базу данных и загрузит демонстрационные товары.

1. **Убедитесь, что Docker и Docker Compose установлены.**
2. **Подготовьте настройки:** Скопируйте `.env.template` в `.env` внутри папки `diploma-backend/`. Отредактируйте.
3. **Запустите проект:**
   ```bash
   docker compose up --build
   ```
4. **Доступ к приложению:**
   - Сайт: [http://127.0.0.1:8000](http://127.0.0.1:8000)
   - Swagger API: [http://127.0.0.1:8000/api/docs/](http://127.0.0.1:8000/api/docs/)
   - Админ-панель: [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/) (Логин: `admin`, Пароль: `admin`)

---

## 📦 Способ 2: Локальный запуск (Manual)

1. **Создайте и активируйте виртуальное окружение:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Linux/Mac
   .venv\Scripts\activate     # Windows
   ```
2. **Установите зависимости:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Настройте `.env`:**
   Создайте файл `.env` в `diploma-backend/` и заполните переменные (см. `.env.template`).
4. **Примените миграции:**
   ```bash
   python diploma-backend/manage.py migrate
   ```
5. **Загрузите демонстрационные данные (фикстуры):**
   ```bash
   python diploma-backend/manage.py loaddata catalog_fixtures.json orders_fixtures.json users_fixtures.json
   ```
6. **Соберите статику:**
   ```bash
   python diploma-backend/manage.py collectstatic --noinput
   ```
7. **Запустите сервер:**
   ```bash
   python diploma-backend/manage.py runserver
   ```

---

## 🔐 Тестовые доступы
- **Администратор:** `admin` / `admin`
- **Тестовый покупатель:** `tanya` / `tanya`
- *Пароль для всех созданных в фикстурах пользователей — такой же, как их логин.*

---

## 📌 Ключевые особенности реализации
- **Smart Cart:** Реализована логика бесшовного переноса корзины из сессий в базу данных при авторизации.
- **Soft Delete:** Для моделей `Product`, `Category` и `Order` внедрен механизм мягкого удаления (поле `active`).
- **Delivery Logic:** Автоматический расчет стоимости доставки (обычная, бесплатная от порога суммы, экспресс).
- **Security:** Использование транзакций и `select_for_update` для контроля остатков товара при оформлении заказа.
- **Optimization:** Все запросы оптимизированы с помощью `select_related` и `prefetch_related`.
- **Static Hosting:** Использование `WhiteNoise` для надежной раздачи статических файлов и документации `Swagger` внутри `Docker`-контейнера.

## 🛡 Качество кода и тестирование
Проект разработан с соблюдением стандартов качества и проверен инструментами статического анализа:
- **Тестирование:** Покрытие кода (Unit & Integration tests) составляет **83%** (используется `coverage`).
- **Линтинг:** Код проверен `flake8` на соответствие PEP8.
- **Типизация:** Проведена проверка типов с помощью `mypy`.

## Тестирование

Для запуска тестов используется стандартный тестовый фреймворк Django. 
Тесты написаны с использованием `rest_framework.test.APITestCase`.

### Запуск всех тестов:
```bash
python manage.py test
```

### Запуск тестов конкретного приложения:
```bash
python manage.py test account
```

### Запуск с отчетом о покрытии (если установлен coverage):
```bash
coverage run --source='.' manage.py test
coverage report
```