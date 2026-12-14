FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
RUN adduser --disabled-password --gecos "" appuser

COPY central/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY comun/ ./comun/
COPY central/servidor.py .

RUN chown -R appuser:appuser /app
USER appuser

EXPOSE 5000/tcp
EXPOSE 5001/tcp
EXPOSE 6000/udp

CMD ["python", "servidor.py"]