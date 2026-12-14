FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
RUN adduser --disabled-password --gecos "" appuser

COPY comun/ ./comun/
COPY panel/panel_ocupacion.py .

RUN chown -R appuser:appuser /app
USER appuser

CMD ["python", "panel_ocupacion.py"]