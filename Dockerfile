FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    PORT=8000

WORKDIR /app

RUN useradd --create-home --shell /usr/sbin/nologin koken \
    && mkdir -p /data \
    && chown -R koken:koken /app /data

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY app/ /app/app/
COPY data/words.json /app/data/words.json
COPY static/ /app/static/

USER koken

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
