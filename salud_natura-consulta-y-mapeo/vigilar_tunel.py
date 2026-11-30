"""
vigilar_tunel.py — MANTIENE VIVO EL TÚNEL NGROK + SERVIDOR MÓVIL (8300).

Bucle cada 20 segundos:
  1. Comprueba el servidor local (http://127.0.0.1:8300/envio_estado).
     Si no responde, relanza consulta_movil.py (--quiet, sin navegador).
  2. Comprueba la URL pública (https://DOMAIN/envio_estado).
     Si no responde, mata y relanza ngrok con el dominio fijo y espera
     "started tunnel" en el log.

Así el celular no pierde la conexión: la caída de ngrok se auto-recupera
sin que nadie tenga que hacer doble clic en relanzar_ngrok.bat.

Ejecución (desde relanzar_ngrok.bat, ya lo lanza al final):
    python vigilar_tunel.py
Log: %TEMP%\vigilar_tunel.log
"""
import os
import socket
import subprocess
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
DOMAIN = "provolone-resonate-viewing.ngrok-free.dev"
PUBLIC = f"https://{DOMAIN}/envio_estado"
LOCAL = "http://127.0.0.1:8300/envio_estado"
PY = os.path.join(BASE, ".venv", "Scripts", "python.exe")
NGROK = r"C:\Users\NH\ngrok\ngrok.exe"
TEMP = os.environ.get("TEMP", ".")
LOG = os.path.join(TEMP, "vigilar_tunel.log")
NGLOG = os.path.join(TEMP, "ngrok_err.log")
PYLOG = os.path.join(TEMP, "movil_server.log")
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} | {msg}\n")
    except Exception:
        pass


def http_ok(url, timeout):
    try:
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": "vigilar-tunel"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            r.read(256)
        return True
    except Exception:
        return False


def solo_instancia():
    # Puerto centinela: si ya hay un vigía corriendo, esta segunda instancia muere.
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 4041))
        s.listen(1)
        return s
    except OSError:
        return None


def relanzar_servidor():
    log("servidor 8300 no responde → relanzando consulta_movil.py --quiet")
    try:
        subprocess.Popen(
            [PY, os.path.join(BASE, "consulta_movil.py"), "--quiet"],
            stdout=open(PYLOG, "a", encoding="utf-8"),
            stderr=subprocess.STDOUT,
            creationflags=CREATE_NO_WINDOW,
        )
    except Exception as e:
        log(f"error al relanzar servidor: {e}")


def relanzar_ngrok():
    log("URL pública no responde → relanzando ngrok")
    try:
        subprocess.run(["taskkill", "/F", "/IM", "ngrok.exe"], capture_output=True)
    except Exception:
        pass
    time.sleep(1)
    try:
        subprocess.Popen(
            [NGROK, "http", f"--url=https://{DOMAIN}", "8300", "--log", "stdout"],
            stdout=open(NGLOG, "a", encoding="utf-8"),
            stderr=subprocess.STDOUT,
            creationflags=CREATE_NO_WINDOW,
        )
        for _ in range(30):
            time.sleep(2)
            try:
                with open(NGLOG, "r", encoding="utf-8", errors="ignore") as f:
                    if "started tunnel" in f.read():
                        log("ngrok relanzado: túnel activo")
                        return
            except Exception:
                pass
        log("ngrok relanzado pero sin 'started tunnel' todavía (se reintentará)")
    except Exception as e:
        log(f"error al relanzar ngrok: {e}")


def main():
    if not os.path.exists(NGROK):
        log("ERROR: no se encontró " + NGROK + " — el vigía solo vigilará el servidor local")
    centinela = solo_instancia()
    if centinela is None:
        log("ya hay otro vigía corriendo — esta instancia sale")
        return
    log("vigía iniciado. URL: " + PUBLIC)
    while True:
        try:
            if not http_ok(LOCAL, 4):
                relanzar_servidor()
            else:
                if not http_ok(PUBLIC, 12):
                    relanzar_ngrok()
        except Exception as e:
            log(f"error en el bucle: {e}")
        time.sleep(20)


if __name__ == "__main__":
    main()