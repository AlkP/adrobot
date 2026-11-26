# AdRobot
[Техническое задание](./ts/note.md)

Веб-приложение (FastAPI + React + PostgreSQL) в единой Docker-сборке.

## Быстрый старт

### 1. Настройка окружения
Перед первым запуском скопируйте шаблон переменных окружения в корне проекта и при необходимости задайте свои пароли:
```bash
cp .env.example .env
```

### 2. Запуск проекта
Собрать образы и запустить все сервисы (PostgreSQL, Backend, Frontend) в фоновом режиме:
```bash
docker compose up -d --build
```

После запуска сервисы будут доступны по адресам:
* **Frontend:** http://localhost:5173/
* **Backend API (Swagger):** http://localhost:8000/docs

---

## Управление и отладка

* **Остановить проект (данные БД сохраняются):**
  ```bash
  docker compose down
  ```

* **Полностью сбросить проект вместе с базой данных:**
  ```bash
  docker compose down -v
  ```

* **Посмотреть логи всех сервисов (или конкретного):**
  ```bash
  docker compose logs -f
  docker compose logs -f backend
  ```

* **Применить миграции базы данных (если используется Alembic):**
  ```bash
  docker compose exec backend alembic upgrade head
  ```

---

## Структура проекта

```text
├── back/               # API на FastAPI
├── front/              # Клиентская часть на React (Vite)
├── ts/                 # Техническое задание (см. ts/note.md)
├── docker-compose.yml  # Оркестрация контейнеров
└── .env.example        # Пример конфигурации окружения
```
