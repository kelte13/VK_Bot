FROM python:3.12-slim

# Системные зависимости Pillow (шрифты для кириллицы + libs)
RUN apt-get update && apt-get install -y --no-install-recommends \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY prompts ./prompts
COPY templates ./templates
COPY main.py .

EXPOSE 8000
CMD ["uvicorn", "app.ingress.app:app", "--host", "0.0.0.0", "--port", "8000"]
