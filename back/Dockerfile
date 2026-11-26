FROM python:3.13-slim

WORKDIR /app

# Сначала копируем и ставим зависимости (для кэширования при пересборке)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем весь остальной код бэкенда
COPY . .

# Важно: для работы внутри Docker обязательно указываем --host 0.0.0.0
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
