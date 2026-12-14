import argparse
import os
import random
import socket
import threading
import time
from datetime import datetime
import psycopg
from comun.protocolo import codificar, decodificar

# Estado global del parqueadero
lock = threading.Lock()
zonas = {
    "A": {"capacidad": 50, "ocupados": 0, "bloqueada": False},
    "B": {"capacidad": 120, "ocupados": 0, "bloqueada": False},
    "C": {"capacidad": 40, "ocupados": 0, "bloqueada": False},
}

garitas_activas = {}      # {garita_id: {"zona": str, "ultimo_latido": float, "estado": str}}
suscriptores_udp = set()  # {(ip, puerto)}
secuencia_udp = 0


def conectar_db():
    return psycopg.connect(
        host=os.getenv("DB_HOST", "db"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "parkups"),
        user=os.getenv("DB_USER", "parkups_user"),
        password=os.getenv("DB_PASS", "parkups_pass"),
        autocommit=True,
    )


def registrar_evento_db(garita_id, zona, tipo_evento, placa, tipo_vehiculo, estado, motivo):
    try:
        with conectar_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO eventos (garita_id, zona, tipo_evento, placa, tipo_vehiculo, estado, motivo)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (garita_id, zona, tipo_evento, placa, tipo_vehiculo, estado, motivo),
                )
    except Exception as e:
        print(f"[DB ERROR] No se pudo insertar evento: {e}")


def consultar_historial_db(limite: int):
    try:
        with conectar_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, garita_id, zona, tipo_evento, placa, tipo_vehiculo, estado, motivo,
                           TO_CHAR(timestamp_evento, 'YYYY-MM-DD HH24:MI:SS')
                    FROM eventos
                    ORDER BY id DESC
                    LIMIT %s
                    """,
                    (limite,),
                )
                filas = cur.fetchall()
                return [
                    {
                        "id": f[0],
                        "garita": f[1],
                        "zona": f[2],
                        "tipo": f[3],
                        "placa": f[4],
                        "vehiculo": f[5],
                        "estado": f[6],
                        "motivo": f[7],
                        "fecha": f[8],
                    }
                    for f in filas
                ]
    except Exception as e:
        print(f"[DB ERROR] No se pudo consultar historial: {e}")
        return []


def construir_estado():
    with lock:
        return {
            "tipo": "ESTADO",
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "zonas": {
                z: {
                    "capacidad": d["capacidad"],
                    "ocupados": d["ocupados"],
                    "libres": max(0, d["capacidad"] - d["ocupados"]),
                    "bloqueada": d["bloqueada"],
                }
                for z, d in zonas.items()
            },
            "garitas": {
                gid: {"zona": g["zona"], "estado": g["estado"]}
                for gid, g in garitas_activas.items()
            },
        }


def emitir_estado_udp(sock_udp, perdida: float):
    global secuencia_udp
    payload = construir_estado()
    with lock:
        secuencia_udp += 1
        payload["seq"] = secuencia_udp
        destinos = list(suscriptores_udp)

    datos = codificar(payload)
    for addr in destinos:
        if perdida > 0 and random.random() < perdida:
            continue
        try:
            sock_udp.sendto(datos, addr)
        except Exception:
            pass


def hilo_eventos_tcp(host: str, port_tcp: int, sock_udp, perdida: float):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((host, port_tcp))
    srv.listen(20)
    print(f"[CENTRAL] Escuchando eventos de garitas en TCP {host}:{port_tcp}")

    def atender_garita(conn, addr):
        buffer = b""
        try:
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                buffer += chunk
                while b"\n" in buffer:
                    linea, buffer = buffer.split(b"\n", 1)
                    msg = decodificar(linea)
                    if not msg:
                        continue

                    garita_id = msg.get("garita_id", f"garita-{addr[0]}")
                    zona = msg.get("zona", "B").upper()
                    tipo = msg.get("tipo_evento", "ENTRADA").upper()
                    placa = msg.get("placa", "UNKNOWN")
                    vehiculo = msg.get("tipo_vehiculo", "AUTO")

                    with lock:
                        garitas_activas[garita_id] = {
                            "zona": zona,
                            "ultimo_latido": time.time(),
                            "estado": "ACTIVA",
                        }
                        if zona not in zonas:
                            estado_ev, motivo = "RECHAZADO", "Zona inexistente"
                        else:
                            zdata = zonas[zona]
                            if tipo == "ENTRADA":
                                if zdata["bloqueada"]:
                                    estado_ev, motivo = "RECHAZADO", "Zona bloqueada"
                                elif zdata["ocupados"] >= zdata["capacidad"]:
                                    estado_ev, motivo = "RECHAZADO", "Zona llena"
                                else:
                                    zdata["ocupados"] += 1
                                    estado_ev, motivo = "ACEPTADO", "Ingreso registrado"
                            elif tipo == "SALIDA":
                                if zdata["ocupados"] > 0:
                                    zdata["ocupados"] -= 1
                                estado_ev, motivo = "ACEPTADO", "Salida registrada"
                            else:
                                estado_ev, motivo = "RECHAZADO", "Evento no válido"

                    registrar_evento_db(garita_id, zona, tipo, placa, vehiculo, estado_ev, motivo)
                    resp = {"estado": estado_ev, "motivo": motivo, "zona": zona}
                    conn.sendall(codificar(resp))
                    emitir_estado_udp(sock_udp, perdida)
        except Exception:
            pass
        finally:
            conn.close()

    while True:
        conn, addr = srv.accept()
        threading.Thread(target=atender_garita, args=(conn, addr), daemon=True).start()


def hilo_admin_tcp(host: str, port_admin: int, sock_udp, perdida: float):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((host, port_admin))
    srv.listen(10)
    print(f"[CENTRAL] Escuchando administración en TCP {host}:{port_admin}")

    while True:
        conn, _ = srv.accept()
        try:
            datos = conn.recv(4096)
            if not datos:
                conn.close()
                continue
            req = decodificar(datos)
            cmd = req.get("comando", "").upper()
            zona = req.get("zona", "").upper()

            if cmd == "CONSULTAR":
                estado = construir_estado()
                if zona and zona in estado["zonas"]:
                    resp = {"ok": True, "zona": zona, "datos": estado["zonas"][zona]}
                else:
                    resp = {"ok": True, "estado": estado}

            elif cmd == "CAPACIDAD":
                nueva_cap = int(req.get("valor", 0))
                with lock:
                    if zona in zonas and nueva_cap >= 0:
                        zonas[zona]["capacidad"] = nueva_cap
                        resp = {"ok": True, "mensaje": f"Capacidad de zona {zona} fijada en {nueva_cap}"}
                    else:
                        resp = {"ok": False, "mensaje": "Zona o valor inválido"}
                emitir_estado_udp(sock_udp, perdida)

            elif cmd in ("BLOQUEAR", "DESBLOQUEAR"):
                bloquear = cmd == "BLOQUEAR"
                with lock:
                    if zona in zonas:
                        zonas[zona]["bloqueada"] = bloquear
                        accion = "bloqueada" if bloquear else "desbloqueada"
                        resp = {"ok": True, "mensaje": f"Zona {zona} {accion}"}
                    else:
                        resp = {"ok": False, "mensaje": "Zona inválida"}
                emitir_estado_udp(sock_udp, perdida)

            elif cmd == "HISTORIAL":
                n = int(req.get("limite", 10))
                registros = consultar_historial_db(n)
                resp = {"ok": True, "historial": registros}

            else:
                resp = {"ok": False, "mensaje": f"Comando desconocido: {cmd}"}

            conn.sendall(codificar(resp))
        except Exception as e:
            conn.sendall(codificar({"ok": False, "mensaje": str(e)}))
        finally:
            conn.close()


def hilo_udp(sock_udp, perdida: float):
    while True:
        try:
            datos, addr = sock_udp.recvfrom(4096)
            msg = decodificar(datos)
            tipo = msg.get("tipo", "").upper()

            if tipo == "SUSCRIBIR":
                with lock:
                    suscriptores_udp.add(addr)
                emitir_estado_udp(sock_udp, perdida)

            elif tipo == "LATIDO":
                gid = msg.get("garita_id")
                zona = msg.get("zona", "B")
                if gid:
                    with lock:
                        garitas_activas[gid] = {
                            "zona": zona,
                            "ultimo_latido": time.time(),
                            "estado": "ACTIVA",
                        }
        except Exception:
            pass


def hilo_monitor_latidos(sock_udp, perdida: float):
    while True:
        time.sleep(3)
        ahora = time.time()
        cambio = False
        with lock:
            for gid, info in garitas_activas.items():
                if info["estado"] == "ACTIVA" and (ahora - info["ultimo_latido"]) > 8.0:
                    info["estado"] = "INACTIVA"
                    cambio = True
        if cambio:
            emitir_estado_udp(sock_udp, perdida)


def main():
    parser = argparse.ArgumentParser(description="Servidor Central ParkUPS")
    parser.add_argument("--host", default=os.getenv("HOST", "0.0.0.0"))
    parser.add_argument("--port-tcp", type=int, default=int(os.getenv("PORT_TCP", "5000")))
    parser.add_argument("--port-admin", type=int, default=int(os.getenv("PORT_ADMIN", "5001")))
    parser.add_argument("--port-udp", type=int, default=int(os.getenv("PORT_UDP", "6000")))
    parser.add_argument("--perdida", type=float, default=float(os.getenv("PERDIDA", "0.0")))
    args = parser.parse_args()

    sock_udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock_udp.bind((args.host, args.port_udp))
    print(f"[CENTRAL] Escuchando UDP en {args.host}:{args.port_udp} (perdida={args.perdida})")

    threading.Thread(target=hilo_eventos_tcp, args=(args.host, args.port_tcp, sock_udp, args.perdida), daemon=True).start()
    threading.Thread(target=hilo_admin_tcp, args=(args.host, args.port_admin, sock_udp, args.perdida), daemon=True).start()
    threading.Thread(target=hilo_udp, args=(sock_udp, args.perdida), daemon=True).start()
    threading.Thread(target=hilo_monitor_latidos, args=(sock_udp, args.perdida), daemon=True).start()

    while True:
        time.sleep(10)


if __name__ == "__main__":
    main()