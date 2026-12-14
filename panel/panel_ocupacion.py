import argparse
import os
import socket
from comun.protocolo import codificar, decodificar


def main():
    parser = argparse.ArgumentParser(description="Panel de Ocupación en Tiempo Real ParkUPS")
    parser.add_argument("--host", default=os.getenv("CENTRAL_HOST", "central"))
    parser.add_argument("--port-udp", type=int, default=int(os.getenv("PORT_UDP", "6000")))
    args = parser.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(5.0)
    destino = (args.host, args.port_udp)

    ultima_seq = None
    perdidos_totales = 0

    def suscribir():
        try:
            sock.sendto(codificar({"tipo": "SUSCRIBIR"}), destino)
        except Exception as e:
            print(f"[PANEL] Error enviando suscripción UDP: {e}")

    print(f"[PANEL] Conectando a {args.host}:{args.port_udp} vía UDP...")
    suscribir()

    while True:
        try:
            datos, _ = sock.recvfrom(8192)
            msg = decodificar(datos)
            if msg.get("tipo") != "ESTADO":
                continue

            seq = msg.get("seq", 0)
            if ultima_seq is not None and seq > ultima_seq + 1:
                salto = seq - ultima_seq - 1
                perdidos_totales += salto
                print(f"[ALERTA UDP] Se detectaron {salto} paquetes perdidos (total acumulado: {perdidos_totales})")
            ultima_seq = seq

            print(f"\n=== PARKUPS TIEMPO REAL [{msg.get('timestamp')}] (Seq #{seq}) ===")
            for z, info in sorted(msg.get("zonas", {}).items()):
                estado_z = "BLOQUEADA" if info["bloqueada"] else "ABIERTA"
                print(
                    f"  Zona {z} [{estado_z}]: {info['libres']} libres / {info['capacidad']} cap. "
                    f"({info['ocupados']} ocupados)"
                )

            garitas = msg.get("garitas", {})
            if garitas:
                print("  Garitas:")
                for gid, ginfo in sorted(garitas.items()):
                    print(f"    - {gid} (Zona {ginfo['zona']}): {ginfo['estado']}")

        except socket.timeout:
            print("[PANEL] Sin respuesta del servidor (5s). Renovando suscripción UDP...")
            suscribir()
        except Exception as e:
            print(f"[PANEL] Error: {e}")


if __name__ == "__main__":
    main()