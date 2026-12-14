FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
RUN adduser --disabled-password --gecos "" appuser

COPY comun/ ./comun/
COPY admin/cliente_admin.py .

RUN chown -R appuser:appuser /app
USER appuser

ENTRYPOINT ["python", "cliente_admin.py"]