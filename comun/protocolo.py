import json


def codificar(mensaje: dict) -> bytes:
    """Serializa un diccionario a bytes JSON terminado en salto de línea."""
    return (json.dumps(mensaje, ensure_ascii=False) + "\n").encode("utf-8")


def decodificar(datos: bytes) -> dict:
    """Deserializa bytes JSON a un diccionario Python."""
    texto = datos.decode("utf-8").strip()
    if not texto:
        return {}
    return json.loads(texto)