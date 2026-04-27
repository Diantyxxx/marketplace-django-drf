FROM python:3.12-slim
LABEL authors='dianty'

ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
COPY diploma-frontend/ ./diploma-frontend/
COPY diploma-backend/ .

RUN pip install --no-cache-dir -r requirements.txt

RUN python manage.py collectstatic --noinput

CMD ["gunicorn", "online_shop.wsgi:application", "--bind", "0.0.0.0:8000"]
