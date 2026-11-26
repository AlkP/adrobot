# AdRobot — Backend

API-сервер на **FastAPI + SQLAlchemy + PostgreSQL + Alembic**.

* **Swagger UI (документация API):** http://localhost:8000/docs
* **ReDoc:** http://localhost:8000/redoc

---

## Управление контейнером (из корневой папки проекта)

* **Запустить проект (или пересобрать после изменений в `requirements.txt`):**
```bash
docker compose up -d --build
```

* **Перезапустить только контейнер бэкенда:**
```bash
docker compose restart backend
```

* **Посмотреть логи бэкенда в реальном времени:**
```bash
docker compose logs -f backend
```

* **Остановить контейнеры (данные БД сохранятся):**
```bash
docker compose down
```

* **Полный сброс с удалением базы данных:**
```bash
docker compose down -v
```

---

## Работа с базой данных (Миграции Alembic)

При запуске контейнера миграции применяются автоматически (`alembic upgrade head`). Когда вы добавляете или меняете модели в папке `models/`:

1. **Сгенерировать файл новой миграции:**
```bash
docker compose exec backend alembic revision --autogenerate -m "Описание изменений"
```
2. **Применить миграцию к текущей запущенной БД:**
```bash
docker compose exec backend alembic upgrade head
```

---

## Добавление новых Python-библиотек

1. Допишите название пакета в `back/requirements.txt` (например, `httpx` или `pillow`).
2. Пересоберите контейнер бэкенда:
```bash
docker compose up -d --build backend
```

## Другой путь прописать библитеки, не отдаем на откуп, а сами прописываем сразу версии (кажется более стабильным вариантом)
```bash
# чтобы перейти в консоль venv и ручками ставить компоненты
source venv/bin/activate
# устанавливаем необходимые пакеты
pip install имя_пакета
# выгрузить зависимости
pip freeze > requirements.txt

# выйти
deactivate
```

## Если нужно запустить без Docker

```bash
source venv/bin/activate
# загрузить зависимости на новом сервере
pip install -r requirements.txt
# запуск сервера
uvicorn main:app --reload
```