import argparse
import os
import random
import socket
import threading
import time
from comun.protocolo import codificar, decodificar

LETRAS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
TIPOS_VEHICULO = ["AUTO", "MOTO", "CAMIONETA"]


def generar_placa():
    return f"G{random.choice(LETRAS)}{random.choice(LETRAS)}-{random.randint(1000, 9999)}"


def hilo_latidos_udp(central_host: str, port_udp: int, garita_id: str, zona: str):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    while True:
        try:
            msg = {"tipo": "LATIDO", "garita_id": garita_id, "zona": zona}
            sock.sendto(codificar(msg), (central_host, port_udp))
        except Exception:
            pass
        time.sleep(3)


def main():
    default_id = os.getenv("GARITA_ID") or f"garita-{socket.gethostname()}"
    parser = argparse.ArgumentParser(description="Simulador de Garita ParkUPS")
    parser.add_argument("--host", default=os.getenv("CENTRAL_HOST", "central"))
    parser.add_argument("--port-tcp", type=int, default=int(os.getenv("PORT_TCP", "5000")))
    parser.add_argument("--port-udp", type=int, default=int(os.getenv("PORT_UDP", "6000")))
    parser.add_argument("--zona", default=os.getenv("ZONA", "B"))
    parser.add_argument("--tasa", type=float, default=float(os.getenv("TASA", "15")))
    parser.add_argument("--id", default=default_id)
    args = parser.parse_args()

    intervalo = max(0.5, 60.0 / args.tasa)
    print(f"[{args.id}] Iniciando en Zona {args.zona} -> {args.host}:{args.port_tcp} (intervalo={intervalo:.2f}s)")

    threading.Thread(
        target=hilo_latidos_udp,
        args=(args.host, args.port_udp, args.id, args.zona),
        daemon=True,
    ).start()

    while True:
        try:
            with socket.create_connection((args.host, args.port_tcp), timeout=5) as sock:
                print(f"[{args.id}] Conectado por TCP al servidor central.")
                while True:
                    evento = {
                        "garita_id": args.id,
                        "zona": args.zona,
                        "tipo_evento": random.choices(["ENTRADA", "SALIDA"], weights=[0.65, 0.35])[0],
                        "placa": generar_placa(),
                        "tipo_vehiculo": random.choice(TIPOS_VEHICULO),
                    }
                    sock.sendall(codificar(evento))
                    resp_raw = sock.recv(4096)
                    if not resp_raw:
                        raise ConnectionResetError("Conexión cerrada por el servidor")
                    resp = decodificar(resp_raw)
                    print(
                        f"[{args.id}] {evento['tipo_evento']} {evento['placa']} ({evento['tipo_vehiculo']}) "
                        f"-> {resp.get('estado')}: {resp.get('motivo')}"
                    )
                    time.sleep(intervalo)
        except Exception as e:
            print(f"[{args.id}] Conexión perdida ({e}). Reintentando en 2s...")
            time.sleep(2)


if __name__ == "__main__":
    main()