import argparse
import os
import socket
from comun.protocolo import codificar, decodificar


def main():
    parser = argparse.ArgumentParser(description="Cliente de Administración ParkUPS")
    parser.add_argument("--host", default=os.getenv("CENTRAL_HOST", "central"))
    parser.add_argument("--port-admin", type=int, default=int(os.getenv("PORT_ADMIN", "5001")))
    parser.add_argument("comando", help="CONSULTAR | CAPACIDAD | BLOQUEAR | DESBLOQUEAR | HISTORIAL")
    parser.add_argument("param1", nargs="?", default="", help="Zona (A/B/C) o límite N para HISTORIAL")
    parser.add_argument("param2", nargs="?", default="", help="Nueva capacidad (solo para CAPACIDAD)")
    args = parser.parse_args()

    cmd = args.comando.upper()
    payload = {"comando": cmd}

    if cmd == "CONSULTAR":
        if args.param1:
            payload["zona"] = args.param1.upper()
    elif cmd == "CAPACIDAD":
        payload["zona"] = args.param1.upper()
        payload["valor"] = int(args.param2)
    elif cmd in ("BLOQUEAR", "DESBLOQUEAR"):
        payload["zona"] = args.param1.upper()
    elif cmd == "HISTORIAL":
        payload["limite"] = int(args.param1) if args.param1 else 10

    with socket.create_connection((args.host, args.port_admin), timeout=5) as sock:
        sock.sendall(codificar(payload))
        resp = decodificar(sock.recv(16384))

    if not resp.get("ok"):
        print(f"[ERROR] {resp.get('mensaje')}")
        return

    if cmd == "HISTORIAL":
        print(f"\n=== ÚLTIMOS {len(resp['historial'])} EVENTOS EN POSTGRESQL ===")
        for ev in resp["historial"]:
            print(
                f"#{ev['id']} [{ev['fecha']}] {ev['garita']} | Zona {ev['zona']} | "
                f"{ev['tipo']} {ev['placa']} ({ev['vehiculo']}) -> {ev['estado']} ({ev['motivo']})"
            )
    elif cmd == "CONSULTAR":
        print("\n=== ESTADO DEL SISTEMA ===")
        if "datos" in resp:
            print(f"Zona {resp['zona']}: {resp['datos']}")
        else:
            for z, d in resp["estado"]["zonas"].items():
                print(f"Zona {z}: {d}")
            print("Garitas:", resp["estado"]["garitas"])
    else:
        print(f"[OK] {resp.get('mensaje')}")


if __name__ == "__main__":
    main()