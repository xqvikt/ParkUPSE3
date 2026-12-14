FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
RUN adduser --disabled-password --gecos "" appuser

COPY comun/ ./comun/
COPY garita/simulador_garita.py .

RUN chown -R appuser:appuser /app
USER appuser

CMD ["python", "simulador_garita.py"]