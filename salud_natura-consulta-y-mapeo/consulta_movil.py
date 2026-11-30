"""
consulta_movil.py — CONSULTA DB PARA EL CELULAR (app móvil web).

App independiente para el teléfono: identificación (rol + nombre + email +
contraseña), acceso a las bases según los permisos del rol, selección de
registros y diagramación del recorrido (regenera recorrido.html).

Reutiliza la lógica de consulta_db.py (permisos, cifrado, geocodificación).
Se sirve junto con movil.html y el mismo recorrido.html de siempre.

Ejecución:
    python consulta_movil.py
    → http://127.0.0.1:8300/movil.html   (y publicable con el túnel)
"""
import functools
import json
import os
import re
import socket
import sys
import threading
import webbrowser
from http.server import ThreadingHTTPServer

from consulta_db import (
    _RecorridoHTTPHandler,
    _identificar_usuario,
    _cambiar_password,
    _listar_registros_por_rol,
    _armar_recorrido_web,
    _enviar_email_evidencia,
)

BASE = os.path.dirname(os.path.abspath(__file__))


class _MovilHTTPHandler(_RecorridoHTTPHandler):
    """Igual que el handler del mapa, pero con acceso app-móvil extra:
      /movil.html         — app del celular
      /api/registros      — registros visibles para el rol
      /api/armar_recorrido— genera recorrido.html con los registros elegidos
    """

    def do_GET(self):
        self._cache_no_store = True
        if self.path in ("/", "/index.html"):
            self.path = "/movil.html"
        super().do_GET()

    def do_POST(self):
        data = self._parsear_body()
        if self.path in ("/api/identificar", "/identificar"):
            ok, nombre, rol = _identificar_usuario(
                str(data.get("email", "")), str(data.get("password", "")),
                str(data.get("rol", "")), str(data.get("nombre", "")))
            self._json({"ok": ok, "nombre": nombre, "rol": rol})
        elif self.path in ("/api/registros", "/registros"):
            ok, nombre, rol = _identificar_usuario(
                str(data.get("email", "")), str(data.get("password", "")),
                str(data.get("rol", "")), str(data.get("nombre", "")))
            if not ok:
                self._json({"ok": False, "error": "Credenciales inválidas"})
            else:
                self._json(_listar_registros_por_rol(rol, str(data.get("filtro", ""))))
        elif self.path in ("/api/armar_recorrido", "/armar_recorrido"):
            ok, nombre, rol = _identificar_usuario(
                str(data.get("email", "")), str(data.get("password", "")),
                str(data.get("rol", "")), str(data.get("nombre", "")))
            if not ok:
                self._json({"ok": False, "error": "Credenciales inválidas"})
            else:
                self._json(_armar_recorrido_web(
                    rol, nombre, str(data.get("email", "")).strip().lower(),
                    list(data.get("emails", [])),
                    str(data.get("origen", ""))))
        elif self.path in ("/api/cambiar_password", "/cambiar_password"):
            ok, msg = _cambiar_password(
                str(data.get("email", "")), str(data.get("rol", "")),
                str(data.get("nombre", "")), str(data.get("nueva", "")))
            self._json({"ok": ok, "error": "" if ok else msg})
        else:
            super().do_POST()


def _cargar_env():
    ruta = os.path.join(BASE, ".env")
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                clave, _, valor = line.partition("=")
                clave = clave.strip()
                valor = valor.strip().strip('"').strip("'")
                if clave and clave not in os.environ:
                    os.environ[clave] = valor
    except Exception:
        pass


def main():
    # --quiet: no abre el navegador (lo usa el vigía del túnel al relanzar)
    quiet = "--quiet" in sys.argv
    _cargar_env()
    handler = functools.partial(_MovilHTTPHandler, directory=BASE)
    port = 8300
    for p in range(port, port + 30):
        try:
            httpd = ThreadingHTTPServer(("0.0.0.0", p), handler)
            port = p
            break
        except OSError:
            continue
    else:
        raise SystemExit("Sin puerto libre para la app móvil (8300-8329).")
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        ip_local = socket.gethostbyname(socket.gethostname())
    except Exception:
        ip_local = ""
    print(f"CONSULTA MOBILE - app en: http://127.0.0.1:{port}/movil.html")
    if ip_local and not ip_local.startswith("127."):
        print(f"Desde el celular (misma red): http://{ip_local}:{port}/movil.html")
    if not quiet:
        webbrowser.open(f"http://127.0.0.1:{port}/movil.html")
    try:
        while True:
            threading.Event().wait(3600)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()