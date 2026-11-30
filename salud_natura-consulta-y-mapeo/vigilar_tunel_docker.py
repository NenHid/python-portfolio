"""
vigilar_tunel_docker.py — VIGÍA PARA DOCKER (mantiene vivo el túnel ngrok
y el servidor móvil).

Versión contenedorizada de vigilar_tunel.py: mismo bucle de 20 segundos,
pero en lugar de relanzar procesos del host (taskkill/subprocess) reinicia
los contenedores del stack vía la API de Docker (requiere montar
/var/run/docker.sock).

  1. Comprueba el servidor móvil (http://movil:8300/envio_estado).
     Si no responde, reinicia el contenedor MOVIL_CONTAINER.
  2. Comprueba la URL pública (https://NGROK_DOMAIN/envio_estado).
     Si no responde, reinicia el contenedor NGROK_CONTAINER.

Ejecución (docker-compose.yml, servicio "vigia"):
    python vigilar_tunel_docker.py
Logs: stdout (visibles con `docker compose logs vigia`).
"""
import os
import time
import urllib.request

import docker

DOMAIN = os.environ.get("NGROK_DOMAIN", "provolone-resonate-viewing.ngrok-free.dev")
PUBLIC = f"https://{DOMAIN}/envio_estado"
LOCAL = os.environ.get("MOVIL_URL", "http://movil:8300") + "/envio_estado"
MOVIL_CONTAINER = os.environ.get("MOVIL_CONTAINER", "salud_natura_movil")
NGROK_CONTAINER = os.environ.get("NGROK_CONTAINER", "salud_natura_ngrok")


def log(msg):
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} | {msg}", flush=True)


def http_ok(url, timeout):
    try:
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": "vigia-docker"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            r.read(256)
        return True
    except Exception:
        return False


def reiniciar_contenedor(nombre):
    try:
        client = docker.from_env()
        contenedor = client.containers.get(nombre)
        contenedor.restart()
        log(f"contenedor reiniciado: {nombre}")
    except Exception as e:
        log(f"error al reiniciar {nombre}: {e}")


def main():
    log(f"vigía docker iniciado. URL pública: {PUBLIC}")
    while True:
        try:
            if not http_ok(LOCAL, 4):
                log(f"servidor móvil no responde ({LOCAL}) → reiniciando {MOVIL_CONTAINER}")
                reiniciar_contenedor(MOVIL_CONTAINER)
            else:
                if not http_ok(PUBLIC, 12):
                    log(f"URL pública no responde ({PUBLIC}) → reiniciando {NGROK_CONTAINER}")
                    reiniciar_contenedor(NGROK_CONTAINER)
        except Exception as e:
            log(f"error en el bucle: {e}")
        time.sleep(20)


if __name__ == "__main__":
    main()