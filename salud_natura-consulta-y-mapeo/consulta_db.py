"""
consulta_db.py — Aplicación Tkinter responsive para consultar bases de datos
según el rol del usuario y los permisos definidos en permissions.py.

Flujo:
  tkinter1: Selección de rol y base de datos, visualización de registros
  tkinter2: Registros seleccionados con botón para ver detalle
  tkinter3: Detalle de un único registro (sin tabla) con comentario
   tkinter4: Listado final acumulado con descarga (txt/xlsx/pdf/docx)
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import sqlite3
import os
import sys
import hashlib
import secrets
from datetime import datetime
import csv
import smtplib
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email import encoders
import json
import base64
import math
import re
import functools
import threading
import socket
import subprocess
import webbrowser
import http.server
import shutil
import tempfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import requests
from dotenv import load_dotenv
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table as RTable, TableStyle, Paragraph, Spacer
import docx
from docx.shared import Pt, Inches, Cm, RGBColor
from docx.enum.table import WD_TABLE_ALIGNMENT

load_dotenv()

URL_PUBLICA_APP = "https://provolone-resonate-viewing.ngrok-free.dev"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.permissions import (
    ALL_ROLES, ROLE_DISPLAY, ALL_DBS, DB_DISPLAY, DB_FIELDS_ORDERED,
    get_permissions, ROLE_ADMIN, ROLE_PROMOTOR, ROLE_CLIENTE, ROLE_ANALISTA,
)
from app.cifrado import (
    SENSIBLES_COLS, _cifrar_campo, _descifrar_campo,
    _descifrar_registro, _cifrar_registro, _descifrar_registros,
    _cifrar_drive_token, _descifrar_drive_token,
)


def _cifrar_cols(data: dict) -> dict:
    """Devuelve el dict con los valores de columnas sensibles cifrados."""
    out = {}
    for k, v in data.items():
        out[k] = _cifrar_campo(v) if v is not None and str(k).upper() in SENSIBLES_COLS else v
    return out


NOMINATIM_USER_AGENT = "salud_natura_consulta/1.0"
ZONA_RADIOS_KM = ["A", "B", "C", "D", "E"]  # A=0-2km, B=2-5, C=5-10, D=10-20, E=20+


def geocode(direccion: str):
    """Geocodifica una dirección vía Nominatim. Devuelve (lat, lng) o (None, None)."""
    consultas = [direccion]
    if direccion:
        if "Misiones" not in direccion:
            consultas.append(f"{direccion}, Misiones, Argentina")
        if "Argentina" not in direccion:
            consultas.append(f"{direccion}, Argentina")
    for q in consultas:
        if not q:
            continue
        try:
            r = requests.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": q, "format": "json", "limit": 1},
                headers={"User-Agent": NOMINATIM_USER_AGENT},
                timeout=10)
            data = r.json()
            if data:
                return float(data[0]["lat"]), float(data[0]["lon"])
        except Exception:
            continue
    return None, None


def haversine(lat1, lng1, lat2, lng2) -> float:
    """Distancia en kilómetros entre dos puntos (fórmula del haversine)."""
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def _zona_por_distancia(km: float) -> str:
    if km <= 2:
        return "A"
    if km <= 5:
        return "B"
    if km <= 10:
        return "C"
    if km <= 20:
        return "D"
    return "E"


def _cargar_referencia() -> dict:
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "data", "referencia.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"direccion": "", "latitud": None, "longitud": None, "zona": "A"}


def _guardar_referencia(direccion: str, lat, lng):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "data", "referencia.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"direccion": direccion, "latitud": lat, "longitud": lng}, f,
                  ensure_ascii=False, indent=2)


HARDCODED_EMPLEADOS = {
    "admin": {
        "zona_asignada": "", "direccion": "Av. Los Andes 456, Posadas, Misiones, Argentina",
        "latitud": -27.0308, "longitud": -55.2338, "workerwhapp": "5491100000000",
        "dni": "00.000.000", "vehiculo_patente": "", "vehiculo_color": "",
        "vehiculo_modelo": "", "edad": "", "altura": "", "peso": "", "color_cabello": "",
        "tez": "", "color_ojos": "", "medio_movilidad": "", "horario_laboral": "08:00-17:00",
        "dias_trabajo": "Lun-Vie"},
    "promotor": {
        "zona_asignada": "A", "direccion": "Belgrano 150, Jardín América, Misiones, Argentina",
        "latitud": -27.0276, "longitud": -55.2324, "workerwhapp": "5491100000000",
        "dni": "28.123.456", "vehiculo_patente": "AB123CD", "vehiculo_color": "Gris",
        "vehiculo_modelo": "Fiat Cronos 2023", "edad": "32", "altura": "1.75 m",
        "peso": "72 kg", "color_cabello": "Castaño", "tez": "Trigüeña", "color_ojos": "Marrones",
        "medio_movilidad": "Auto", "horario_laboral": "08:00-17:00", "dias_trabajo": "Lun-Vie"},
    "delivery": {
        "zona_asignada": "B", "direccion": "San Martín 300, San Martín, Jardín América",
        "latitud": -27.04, "longitud": -55.2306, "workerwhapp": "5491100000000",
        "dni": "30.987.654", "vehiculo_patente": "CD456EF", "vehiculo_color": "Blanco",
        "vehiculo_modelo": "Toyota Hilux 2022", "edad": "28", "altura": "1.80 m",
        "peso": "85 kg", "color_cabello": "Negro", "tez": "Morena", "color_ojos": "Marrones",
        "medio_movilidad": "Camioneta", "horario_laboral": "08:00-17:00", "dias_trabajo": "Lun-Sáb"},
}


def _buscar_empleado(conn, worker_mail, nombre="", rol=""):
    """Resuelve la fila del empleado en empleados.db.

    Un mismo email puede tener una fila por rol, y la identidad se
    confirma con el nombre completo registrado (campo usuario_db).
    Se intenta en orden: (mail, rol, nombre) → (mail, rol) → (mail)
    y, para admin (cuya fila puede tener el email vacío), (rol='admin').
    """
    intentos = []
    if rol:
        if nombre:
            intentos.append(("worker_mail=? AND rol=? AND usuario_db=?",
                             [worker_mail, rol, nombre]))
        intentos.append(("worker_mail=? AND rol=?", [worker_mail, rol]))
    if rol == ROLE_ADMIN:
        intentos.append(("rol=?", [ROLE_ADMIN]))
    intentos.append(("worker_mail=?", [worker_mail]))
    for where, args in intentos:
        try:
            row = conn.execute(
                f"SELECT * FROM empleados WHERE {where} LIMIT 1", args).fetchone()
        except sqlite3.Error:
            continue
        if row:
            return row
    return None


def _formato_wa_local(num: str) -> str:
    """Normaliza un número de WhatsApp al formato local argentino.

    "5491111111111" o "+54 9 11 11111111" → "1111111111".
    Devuelve "" si no quedan dígitos.
    """
    n = re.sub(r"\D", "", str(num or ""))
    if n.startswith("549"):
        n = n[3:]
    elif n.startswith("54"):
        n = n[2:]
    n = n.lstrip("0")
    return n


def _datos_seguridad_empleado(worker_mail, nombre="", rol=""):
    """Devuelve dict con los datos de seguridad del empleado (o fallback).

    La fila se resuelve por email + rol + nombre completo (usuario_db),
    de modo que un email con varios roles devuelva los datos del rol logueado.
    """
    datos = {"dni": "", "zona_asignada": "", "fotoworker": "", "audioworker": "",
             "workerwhapp": "", "contacto_seguridad": "", "perfil_fisico": "",
             "salud": "", "movilidad": "", "laboral": "", "direccion": "",
             "latitud": None, "longitud": None, "tel_empresa": "", "numero_policia": "",
             "drive_mail": "", "drive_token": "", "rol": ""}
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "empleados.db")
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        row = _buscar_empleado(conn, worker_mail, nombre, rol)
        admin = conn.execute(
            "SELECT tel_empresa, numero_policia, drive_mail, drive_token "
            "FROM empleados WHERE rol=? LIMIT 1", (ROLE_ADMIN,)).fetchone()
        conn.close()
        if row:
            mapa = {"dni": "dni", "zona": "zona_asignada", "fotoworker": "fotoworker",
                    "audioworker": "audioworker", "workerwhapp": "workerwhapp",
                    "contacto_seguridad": "contacto_seguridad",
                    "perfil_fisico": "perfil_fisico", "salud": "salud",
                    "movilidad": "movilidad", "laboral": "laboral",
                    "direworker": "direccion", "latitud": "latitud",
                    "longitud": "longitud", "rol": "rol"}
            for col, key in mapa.items():
                if row[col] is not None:
                    datos[key] = row[col]
            datos["direccion"] = _descifrar_campo(datos["direccion"])
        if admin:
            if admin[0]:
                datos["tel_empresa"] = admin[0]
            if admin[1]:
                datos["numero_policia"] = admin[1]
            if admin[2]:
                datos["drive_mail"] = admin[2]
            if admin[3]:
                datos["drive_token"] = _descifrar_drive_token(admin[3])
    except Exception:
        pass
    if not datos["rol"]:
        datos["rol"] = ""
    hc = HARDCODED_EMPLEADOS.get(datos["rol"], {})
    for k, v in hc.items():
        if not datos.get(k) and v:
            datos[k] = v
        elif k in ("altitud", "longitud") and datos.get(k) is None:
            datos[k] = v
    return datos


def _render_html_mapa(origen, destinos, seg, contacto, prom_nombre, prom_rol, ficha_url):
    """Rellena los placeholders de recorrido.html (plantilla) con datos reales."""

    base = os.path.dirname(os.path.abspath(__file__))
    tmpl_path = os.path.join(base, "recorrido.html")
    try:
        with open(tmpl_path, "r", encoding="utf-8") as f:
            html = f.read()
    except Exception:
        return False, "No se encontró recorrido.html (plantilla)"

    def js(o):
        return json.dumps(o, ensure_ascii=False)

    reemplazos = [
        (r"const ORIGEN = \{.*?\};", "const ORIGEN = " + js(origen) + ";"),
        (r"const DESTINOS = \[.*?\];", "const DESTINOS = " + js(destinos) + ";"),
        (r"const DATOS_SEG = \{.*?\};", "const DATOS_SEG = " + js(seg) + ";"),
        (r"var ADMIN_WHAPP = .*?;", f"var ADMIN_WHAPP = \"{contacto.get('ADMIN_WHAPP', '')}\";"),
        (r"var TEL_FAMILIAR = .*?;", f"var TEL_FAMILIAR = \"{contacto.get('TEL_FAMILIAR', '')}\";"),
        (r"var TEL_PROMOTOR = .*?;", f"var TEL_PROMOTOR = \"{contacto.get('TEL_PROMOTOR', '')}\";"),
        (r"var POLICIA = .*?;", f"var POLICIA = \"{contacto.get('POLICIA', '101')}\";"),
        (r"var WORKER_MAIL = .*?;",
         f"var WORKER_MAIL = \"{contacto.get('WORKER_MAIL', '')}\";"),
        (r"var EMAIL_FAMILIAR = .*?;",
         f"var EMAIL_FAMILIAR = \"{contacto.get('EMAIL_FAMILIAR', 'rol@gmail.com')}\";"),
        (r"var EMAIL_EMPRESA = .*?;",
         f"var EMAIL_EMPRESA = \"{contacto.get('EMAIL_EMPRESA', 'rol@gmail.com')}\";"),
        (r"var DRIVE_MAIL = .*?;", f"var DRIVE_MAIL = \"{contacto.get('DRIVE_MAIL', '')}\";"),
        (r"var DRIVE_TOKEN = .*?;", f"var DRIVE_TOKEN = \"{contacto.get('DRIVE_TOKEN', '')}\";"),
        (r"const NOMBRE_PROM = .*?;", f"const NOMBRE_PROM = \"{prom_nombre}\";"),
        (r"const ROL_PROM = .*?;", f"const ROL_PROM = \"{prom_rol}\";"),
        (r"const FICHA_POLICIAL_URL = .*?;", f"const FICHA_POLICIAL_URL = \"{ficha_url}\";"),
    ]
    # override de prueba del plantilla:
    for marker, val in (("ADMIN_WHAPP", contacto.get("ADMIN_WHAPP", "")),
                        ("TEL_FAMILIAR", contacto.get("TEL_FAMILIAR", "")),
                        ("TEL_PROMOTOR", contacto.get("TEL_PROMOTOR", ""))):
        html = re.sub(rf"^{marker} = '.*?';", f"{marker} = \"{val}\";", html, flags=re.M)
    for pat, repl in reemplazos:
        html = re.sub(pat, repl, html, count=1, flags=re.S)
    return True, html


def _generar_ficha_policial(nombre_promotor, rol, datos, out_path):
    """Genera la SOLICITUD DE AUXILIO / ficha policial en reportes/."""
    def v(key):
        val = datos.get(key, "") or ""
        return str(val).strip()

    def multiline(key, sub):
        val = v(key)
        if not val:
            return f"{sub}: No registrado"
        lines = [s.strip() for s in re.split(r"[;\n]", val) if s.strip()]
        if not lines:
            return f"{sub}: {val}"
        indent = " " * (len(sub) + 2)
        return f"{sub}: {lines[0]}" + "".join(f"\n{indent}{ln}" for ln in lines[1:])

    contenido = (
        "═══════════════════════════════════════════\n"
        "  SOLICITUD DE AUXILIO — PERSONA EN EMERGENCIA POLICIAL\n"
        "═══════════════════════════════════════════\n\n"
        f"Fecha del reporte: {datetime.now().strftime('%d/%m/%Y %H:%M')}\n\n"
        "── DATOS DEL TRABAJADOR ──\n"
        f"Nombre completo: {nombre_promotor}\n"
        f"Rol: {rol or v('rol') or 'No registrado'}\n"
        f"DNI: {v('dni') or 'No registrado'}\n\n"
        "── CARACTERÍSTICAS FÍSICAS ──\n"
        f"{multiline('perfil_fisico', 'Perfil físico')}\n\n"
        "── SALUD ──\n"
        f"{multiline('salud', 'Salud')}\n\n"
        "── MEDIO DE MOVILIDAD ──\n"
        f"{multiline('movilidad', 'Movilidad')}\n\n"
        "── CONTACTOS / EMERGENCIA ──\n"
        f"{multiline('contacto_seguridad', 'Contactos')}\n\n"
        "── JORNADA LABORAL ──\n"
        f"{multiline('laboral', 'Laboral')}\n"
        f"Zona asignada: {v('zona_asignada') or 'No registrado'}\n"
        f"Foto del trabajador: {v('fotoworker') or 'path de ubicación de la foto'}\n"
        f"Audio del trabajador: {v('audioworker') or 'path de ubicación del audio'}\n\n"
        "TELÉFONOS DE EMERGENCIA\n"
        f"Empresa: {v('tel_empresa') or 'No registrado'}\n"
        f"Policía: {v('numero_policia') or '101'}\n"
        f"Backup Drive: {v('drive_mail') or 'No registrado'}\n\n"
        "═══════════════════════════════════════════\n"
        "  FIN DEL REPORTE\n"
        "═══════════════════════════════════════════\n"
    )
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(contenido)
    return out_path

# ===============================================================
# Tema oscuro
# ===============================================================
TK_BG = "#0a1a0d"
TK_CARD = "#162618"
TK_INPUT = "#1e3222"
TK_GOLD = "#d4af37"
TK_GOLD_HOVER = "#c5a231"
TK_GOLD_DISABLED = "#8a7a4a"
TK_TEXT = "#e8e0d0"
TK_TEXT_DIM = "#9a9a8a"
TK_ERROR_TEXT = "#e07070"
TK_SUCCESS_TEXT = "#70e070"
TK_BLACK = "#000000"
TK_ROW_EVEN = "#1a2e1e"
TK_ROW_ODD = "#162618"

FONT_TITLE = ("Cinzel", 14, "bold")
FONT_SUBTITLE = ("EB Garamond", 11)
FONT_BODY = ("EB Garamond", 10)
FONT_SMALL = ("EB Garamond", 9)
FONT_LABEL = ("Cinzel", 8, "normal")
FONT_BUTTON = ("Cinzel", 9, "bold")
FONT_MONO = ("Courier", 9)
CHECK_FONT = ("EB Garamond", 9)

PRIORITY_FIELDS = [
    "CLIENTE_ID", "DATE", "ACTIVO", "NOMBRE", "EMAIL",
    "ORIGEN_DB", "ROL", "USUARIO", "USUARIO_DB",
]


def _sort_display_fields(fields: list[str]) -> list[str]:
    priority = [f for f in PRIORITY_FIELDS if f in fields]
    rest = [f for f in fields if f not in PRIORITY_FIELDS]
    return priority + rest

def configurar_estilo():
    style = ttk.Style()
    style.theme_use("clam")
    style.configure(".", background=TK_BG, foreground=TK_TEXT, font=FONT_BODY)
    style.configure("TLabel", background=TK_BG, foreground=TK_TEXT, font=FONT_BODY)
    style.configure("TFrame", background=TK_BG)
    style.configure("Card.TFrame", background=TK_CARD, relief="solid", borderwidth=1)
    style.configure("CardTitle.TLabel",
                    background=TK_CARD, foreground=TK_GOLD, font=FONT_TITLE)
    style.configure("CardSubtitle.TLabel",
                    background=TK_CARD, foreground=TK_TEXT_DIM, font=FONT_SUBTITLE)
    style.configure("Link.TLabel",
                    background=TK_CARD, foreground=TK_GOLD, font=FONT_SMALL)
    style.configure("FieldLabel.TLabel",
                    background=TK_CARD, foreground=TK_TEXT_DIM, font=FONT_LABEL)
    style.configure("Gold.TButton",
                    background=TK_GOLD, foreground=TK_BLACK, font=FONT_BUTTON,
                    borderwidth=0, focuscolor="none")
    style.map("Gold.TButton",
              background=[("active", TK_GOLD_HOVER), ("disabled", TK_GOLD_DISABLED)],
              foreground=[("disabled", "#333333")])
    style.configure("Dim.TButton",
                    background=TK_INPUT, foreground=TK_TEXT, font=FONT_BUTTON,
                    borderwidth=0, focuscolor="none")
    style.map("Dim.TButton", background=[("active", "#2a4030")])
    style.configure("Small.TButton",
                    background=TK_INPUT, foreground=TK_GOLD, font=FONT_SMALL,
                    borderwidth=0, focuscolor="none")
    style.map("Small.TButton", background=[("active", "#2a4030")])
    style.configure("Treeview",
                    background=TK_CARD, foreground=TK_TEXT,
                    fieldbackground=TK_CARD, rowheight=28,
                    font=FONT_BODY, borderwidth=0)
    style.configure("Treeview.Heading",
                    background=TK_INPUT, foreground=TK_GOLD,
                    font=FONT_LABEL, borderwidth=1)
    style.map("Treeview",
              background=[("selected", TK_GOLD)],
              foreground=[("selected", TK_BLACK)])
    style.configure("TCheckbutton",
                    background=TK_BG, foreground=TK_TEXT, font=CHECK_FONT)
    style.map("TCheckbutton",
              background=[("active", TK_BG), ("!active", TK_BG)])
    style.configure("Gold.TRadiobutton",
                    background=TK_CARD, foreground=TK_TEXT, font=FONT_BODY,
                    indicatorbackground=TK_BG, indicatormargin=4)
    style.map("Gold.TRadiobutton",
              background=[("active", TK_CARD), ("!active", TK_CARD)],
              indicatorbackground=[("selected", TK_GOLD), ("!selected", TK_BG)],
              foreground=[("selected", TK_GOLD), ("!selected", TK_TEXT_DIM)])
    style.configure("TCombobox",
                    background=TK_INPUT, foreground=TK_TEXT,
                    fieldbackground=TK_INPUT, arrowcolor=TK_GOLD,
                    font=FONT_BODY, selectbackground=TK_INPUT,
                    selectforeground=TK_TEXT)
    style.configure("Seguridad.TEntry",
                    fieldbackground="#ffffff", foreground=TK_BLACK,
                    insertcolor=TK_BLACK, bordercolor=TK_GOLD,
                    lightcolor=TK_CARD, darkcolor=TK_CARD,
                    font=FONT_BODY)
    style.map("Seguridad.TEntry",
              foreground=[("readonly", TK_BLACK)],
              fieldbackground=[("readonly", "#ffffff"), ("disabled", "#e9e9e9")])
    style.configure("TLabelframe",
                    background=TK_BG, foreground=TK_GOLD,
                    font=FONT_LABEL, bordercolor=TK_GOLD)
    style.configure("TLabelframe.Label",
                    background=TK_BG, foreground=TK_GOLD, font=FONT_LABEL)
    style.configure("TScrollbar",
                    background=TK_INPUT, troughcolor=TK_BG,
                    bordercolor=TK_CARD, arrowcolor=TK_GOLD)
    return style


# ===============================================================
# Mapeo campo permiso → columna DB
# ===============================================================
DB_CONFIG = {
    "staging.db": {
        "display": "STAGING.DB",
        "table": "clientes",
        "perm_group": "primarias",
        "db_file": "staging.db",
    },
    "final.db": {
        "display": "FINAL.DB",
        "table": "clientes",
        "perm_group": "primarias",
        "db_file": "final.db",
    },
    "clientes.db": {
        "display": "CLIENTES.DB",
        "table": "clientes",
        "perm_group": "primarias",
        "db_file": "clientes.db",
    },
    "clientes_pg": {
        "display": "CLIENTES.DB",
        "table": "clientes",
        "perm_group": "primarias",
        "db_file": None,  # PostgreSQL — skip for now
    },
    "ventas.db": {
        "display": "VENTAS.DB",
        "table": "ventas",
        "perm_group": "ventas",
        "db_file": "ventas.db",
    },
    "promotion.db": {
        "display": "PROMOTION.DB",
        "table": "promotion",
        "perm_group": "promotion",
        "db_file": "promotion.db",
    },
    "servclient.db": {
        "display": "SERVCLIENT.DB",
        "table": "servclient",
        "perm_group": "servclient",
        "db_file": "servclient.db",
    },
    "empleados.db": {
        "display": "EMPLEADOS.DB",
        "table": "empleados",
        "perm_group": "empleados",
        "db_file": "empleados.db",
    },
}

DB_ORDER = ["staging.db", "final.db", "clientes.db", "clientes_pg",
            "ventas.db", "promotion.db", "servclient.db", "empleados.db"]

PRIMARY_DBS = ["staging.db", "final.db", "clientes.db"]
SECONDARY_DBS = ["ventas.db", "promotion.db", "servclient.db"]

PRIMARY_DBS_COMBINED = "STAGING.DB FINAL.DB CLIENTES.DB"

# Cache: field_name → [db_key, ...]
_FIELD_DB_CACHE: dict[str, list[str]] | None = None

def _field_to_db_keys(field_name: str, allowed_dbs: set[str] | None = None,
                      prefer_primary: str | None = None) -> list[str]:
    """Return DB keys that contain this field.
    If allowed_dbs is provided, only return keys in that set.
    For primary-group fields, returns [prefer_primary] instead of all primary DBs."""
    global _FIELD_DB_CACHE
    if _FIELD_DB_CACHE is None:
        _FIELD_DB_CACHE = {}
        for db_key, cfg in DB_CONFIG.items():
            if not cfg.get("db_file"):
                continue
            pg = cfg["perm_group"]
            for num, fn in DB_FIELDS_ORDERED.get(pg, []):
                _FIELD_DB_CACHE.setdefault(fn, []).append(db_key)
    keys = _FIELD_DB_CACHE.get(field_name, [])
    if not keys:
        return []
    # Filter to only allowed DBs
    if allowed_dbs is not None:
        keys = [k for k in keys if k in allowed_dbs]
    # For primary-group fields where only one primary should be used
    if prefer_primary:
        primary_keys = [k for k in keys if k in PRIMARY_DBS]
        if primary_keys and prefer_primary in primary_keys:
            non_primary = [k for k in keys if k not in PRIMARY_DBS]
            keys = [prefer_primary] + non_primary
    return keys


def _calc_col_widths(fields: list[str], records: list[dict],
                     min_width: int = 8, max_width: int = 40,
                     padding: int = 2) -> dict[str, int]:
    widths = {}
    for fname in fields:
        hdr_len = len(fname)
        vals = [str(r.get(fname, "")) for r in records]
        max_val = max((len(v) for v in vals), default=0)
        w = max(min_width, min(max_width, max(hdr_len, max_val) + padding))
        widths[fname] = w
    return widths


def perm_field_to_db_col(field_name: str) -> str:
    return field_name.lower()


def _build_order_clause(order_fields: list[str], real_cols: set[str]) -> str:
    """Build an ORDER BY clause from a list of display field names.

    Only fields that map to real columns in the target table are used,
    preserving the user-chosen order. Returns "" if nothing applies or
    the list is empty.
    """
    if not order_fields:
        return ""
    clauses = []
    for fn in order_fields:
        col = perm_field_to_db_col(fn)
        if col in real_cols:
            clauses.append(f"{col} ASC")
    if not clauses:
        return ""
    return "ORDER BY " + ", ".join(clauses)


MESES_ES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]

def _get_next_cliente_id() -> int:
    base = os.path.dirname(os.path.abspath(__file__))
    conn = sqlite3.connect(os.path.join(base, "staging.db"))
    conn.execute(
        "CREATE TABLE IF NOT EXISTS id_sequence "
        "(name TEXT PRIMARY KEY, value INTEGER)"
    )
    conn.execute(
        "INSERT OR IGNORE INTO id_sequence (name, value) VALUES ('cliente_id', 1)"
    )
    conn.execute(
        "UPDATE id_sequence SET value = value + 1 WHERE name = 'cliente_id'"
    )
    row = conn.execute(
        "SELECT value FROM id_sequence WHERE name = 'cliente_id'"
    ).fetchone()
    next_id = row[0] if row else 1
    conn.commit()
    conn.close()
    return next_id


def fecha_espanol(dt=None):
    if dt is None:
        dt = datetime.now()
    return f"{dt.day} {MESES_ES[dt.month - 1]} {dt.year}"


def fecha_espanol_completa(dt=None):
    if dt is None:
        dt = datetime.now()
    return (f"{dt.day} {MESES_ES[dt.month - 1]} {dt.year} "
            f"{dt.hour:02d}:{dt.minute:02d}:{dt.second:02d}")

FULL_TIMESTAMP_FIELD = "FECHA"


def get_db_connection(db_config: dict):
    db_file = db_config.get("db_file")
    if not db_file:
        return None
    path = os.path.join(os.path.dirname(__file__), db_file)
    if not os.path.exists(path):
        return None
    return sqlite3.connect(path)


def _ensure_fecha(conn, table: str):
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if "fecha" not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN fecha TEXT")
        conn.commit()


def _con_empleados():
    path = os.path.join(os.path.dirname(__file__), "empleados.db")
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode=DELETE")
    return conn


def _audio_a_mp3(adjunto: dict) -> dict:
    """Convierte audio webm/ogg a MP3 con ffmpeg si está disponible.

    Gmail no reproduce webm en el celular: los adjuntos de audio se
    envían como MP3 (si no hay ffmpeg, se deja el archivo original).
    """
    mime = str(adjunto.get("mime", "")).split(";")[0].strip().lower()
    nombre = str(adjunto.get("nombre", ""))
    if mime not in ("audio/webm", "audio/ogg", "audio/opus") or not nombre:
        return adjunto
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return adjunto
    tmp_in, tmp_out = None, None
    try:
        fd_in, tmp_in = tempfile.mkstemp(suffix=".audio")
        with os.fdopen(fd_in, "wb") as f:
            f.write(base64.b64decode(adjunto.get("base64", "")))
        fd_out, tmp_out = tempfile.mkstemp(suffix=".mp3")
        os.close(fd_out)
        proc = subprocess.run(
            [ffmpeg, "-y", "-i", tmp_in, "-b:a", "64k", tmp_out],
            capture_output=True, timeout=120)
        if proc.returncode != 0 or not os.path.exists(tmp_out) \
                or os.path.getsize(tmp_out) == 0:
            return adjunto
        with open(tmp_out, "rb") as f:
            data = f.read()
        nuevo = dict(adjunto)
        nuevo["base64"] = base64.b64encode(data).decode("ascii")
        nuevo["mime"] = "audio/mpeg"
        nuevo["nombre"] = os.path.splitext(nombre)[0] + ".mp3"
        return nuevo
    except Exception:
        return adjunto
    finally:
        for p in (tmp_in, tmp_out):
            try:
                if p:
                    os.remove(p)
            except Exception:
                pass


def _enviar_email_evidencia(destinatario: str, asunto: str, cuerpo_html: str,
                            adjuntos: list[dict]) -> tuple[bool, str]:
    """Envía un email (Gmail/Outlook según .env) con adjuntos base64.

    Cada adjunto: {"nombre": str, "mime": str, "base64": str}
    Devuelve (ok, error): error vacío si ok, si no el motivo real del fallo.
    """
    host = os.getenv("SMTP_HOST") or os.getenv("AUTH_SMTP_HOST", "smtp.gmail.com")
    port = int(os.getenv("SMTP_PORT") or os.getenv("AUTH_SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER") or os.getenv("AUTH_GMAIL_USER")
    pwd = os.getenv("SMTP_PASSWORD") or os.getenv("AUTH_GMAIL_PASSWORD")
    from_addr = os.getenv("EMAIL_FROM", user)
    if not user or not pwd:
        return False, "Faltan SMTP_USER/AUTH_GMAIL_USER o SMTP_PASSWORD/AUTH_GMAIL_PASSWORD en el .env"

    def _armar():
        msg = MIMEMultipart()
        msg["Subject"] = asunto
        msg["From"] = from_addr
        msg["To"] = destinatario
        msg.attach(MIMEText(cuerpo_html, "html"))
        for a in (_audio_a_mp3(x) for x in adjuntos):
            part = MIMEBase(*a.get("mime", "application/octet-stream").split("/"))
            part.set_payload(base64.b64decode(a.get("base64", "")))
            encoders.encode_base64(part)
            part.add_header("Content-Disposition", "attachment",
                            filename=a.get("nombre", "archivo"))
            msg.attach(part)
        return msg

    try:
        with smtplib.SMTP(host, port, timeout=30) as server:
            server.ehlo()
            if port == 465:
                server = smtplib.SMTP_SSL(host, port, timeout=30)
                server.login(user, pwd)
            else:
                server.starttls()
                server.login(user, pwd)
            server.send_message(_armar())
        return True, ""
    except Exception as e1:
        # Gmail a veces rechaza la conexión por motivos transitorios: se
        # reintenta el envío completo (con espera) antes de dar por fallido.
        for _ in range(1):
            try:
                time.sleep(3)
                with smtplib.SMTP(host, port, timeout=30) as server:
                    server.ehlo()
                    if port == 465:
                        server = smtplib.SMTP_SSL(host, port, timeout=30)
                        server.login(user, pwd)
                    else:
                        server.starttls()
                        server.login(user, pwd)
                    server.send_message(_armar())
                return True, ""
            except Exception:
                continue
        detalle = str(e1).strip()
        if not detalle:
            detalle = "fallo SMTP repetido"
        if "Application-specific" in detalle or "password" in detalle.lower():
            detalle = ("Gmail rechazó la contraseña: usá una App Password "
                       "(cuenta → Seguridad → Contraseñas de aplicaciones).")
        elif "authentication" in detalle.lower():
            detalle = "Fallo de autenticación SMTP: usuario o contraseña incorrectos."
        return False, f"SMTP {host}:{port} → {detalle}"


def _refrescar_drive_token():
    """Renueva el access_token de Drive usando el refresh_token del admin.

    Devuelve {"ok": bool, "token": str} (token en blanco si falla).
    """
    failure = {"ok": False, "token": "", "error": ""}
    try:
        client_id = os.getenv("DRIVE_CLIENT_ID", "").strip()
        client_secret = os.getenv("DRIVE_CLIENT_SECRET", "").strip()
        conn = sqlite3.connect(os.path.join(os.path.dirname(os.path.abspath(__file__)), "empleados.db"))
        row = conn.execute(
            "SELECT drive_refresh FROM empleados WHERE rol=? LIMIT 1",
            (ROLE_ADMIN,)).fetchone()
        conn.close()
        refresh = _descifrar_drive_token(row[0]) if row and row[0] else ""
        if not (client_id and client_secret and refresh):
            failure["error"] = "Faltan DRIVE_CLIENT_ID/SECRET o refresh_token"
            return failure
        resp = requests.post("https://oauth2.googleapis.com/token", timeout=20, data={
            "grant_type": "refresh_token",
            "refresh_token": refresh,
            "client_id": client_id,
            "client_secret": client_secret,
        })
        data = resp.json() if resp.text else {}
        token = data.get("access_token", "")
        if resp.status_code == 200 and token:
            conn = sqlite3.connect(os.path.join(os.path.dirname(os.path.abspath(__file__)), "empleados.db"))
            conn.execute("UPDATE empleados SET drive_token=? WHERE rol=?",
                         (_cifrar_drive_token(token), ROLE_ADMIN))
            conn.commit()
            conn.close()
            return {"ok": True, "token": token}
        failure["error"] = f"HTTP {resp.status_code}: {data.get('error_description', data.get('error', ''))}"
        return failure
    except Exception as e:
        failure["error"] = str(e)
        return failure


def _identificar_usuario(email: str, password: str, rol: str = "", nombre: str = "") -> tuple[bool, str, str]:
    """Valida email+contraseña contra las bases de usuario (PBKDF2).

    Usa el mismo esquema que _verificar_password (sha256, salt, 100k).
    Si se pasa rol o nombre (usuario_db), se exigen coincidencias.
    Devuelve (ok, nombre, rol).
    """
    email = (email or "").strip().lower()
    rol = (rol or "").strip()
    nombre = (nombre or "").strip().lower()
    res = _buscar_rol_usuario(email, rol)
    if not res or not res[0]:
        return False, "", ""
    row, db_name = res
    db_row = dict(row)
    stored = db_row.get("password_hash") or ""
    salt = db_row.get("password_salt") or ""
    if not stored or not salt:
        return False, "", ""
    computed = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    if computed != stored:
        return False, "", ""
    fila_rol = str(db_row.get("rol") or "").lower()
    fila_nombre = str(
        db_row.get("usuario_db") or db_row.get("nombre") or "").strip().lower()
    if rol and fila_rol != rol:
        return False, "", ""
    if nombre and fila_nombre != nombre:
        return False, "", ""
    return True, (db_row.get("usuario_db") or db_row.get("nombre") or ""), fila_rol


def _buscar_rol_usuario(email: str, rol: str = ""):
    """Busca la fila de usuario (email + rol opcional) en la BD de usuarios.

    Recorre empleados.db / staging.db / final.db / clientes.db con las
    mismas reglas que _verificar_password (rol solicitado tiene prioridad).
    Devuelve (sqlite3.Row | dict, db_name) o (None, "").
    """
    email = (email or "").strip().lower()
    candidatos = []
    if rol in ALL_ROLES:
        candidatos.append(("empleados.db", "empleados", "worker_mail", rol))
        candidatos.append(("staging.db", "clientes", "worker_mail", rol))
        candidatos.append(("final.db", "clientes", "worker_mail", rol))
        candidatos.append(("clientes.db", "clientes", "worker_mail", rol))
    candidatos.append(("empleados.db", "empleados", "worker_mail", ""))
    candidatos.append(("staging.db", "clientes", "worker_mail", ""))
    candidatos.append(("final.db", "clientes", "worker_mail", ""))
    candidatos.append(("clientes.db", "clientes", "worker_mail", ""))
    for db_name, table, col, r in candidatos:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), db_name)
        if not os.path.exists(path):
            continue
        try:
            conn = sqlite3.connect(path)
            conn.row_factory = sqlite3.Row
            if r:
                row = conn.execute(
                    f"SELECT * FROM {table} WHERE {col} = ? AND rol = ? LIMIT 1",
                    (email, r)).fetchone()
            else:
                row = conn.execute(
                    f"SELECT * FROM {table} WHERE {col} = ? LIMIT 1",
                    (email,)).fetchone()
            conn.close()
            if row:
                return row, db_name
        except Exception:
            continue
    return None, ""


def _cambiar_password(email: str, rol: str, nombre: str, nueva: str) -> tuple[bool, str]:
    """Cambia la contraseña de un empleado desde el celular (recuperación).

    Identifica al usuario por email + rol + nombre (sin pedir la contraseña
    anterior). Devuelve (ok, mensaje).
    """
    email = (email or "").strip().lower()
    rol = (rol or "").strip()
    nombre = (nombre or "").strip().lower()
    nueva = (nueva or "").strip()
    if len(nueva) < 6:
        return False, "La contraseña debe tener mínimo 6 caracteres"
    if len(nueva) > 32:
        return False, "Máximo 32 caracteres"
    res = _buscar_rol_usuario(email, rol)
    if not res or not res[0]:
        return False, "No se encontró el email para ese rol"
    row, db_name = res
    db_row = dict(row)
    fila_nombre = str(
        db_row.get("usuario_db") or db_row.get("nombre") or "").strip().lower()
    if nombre and fila_nombre != nombre:
        return False, "El nombre no coincide con el email"
    salt = secrets.token_hex(16)
    pwd_hash = hashlib.pbkdf2_hmac(
        "sha256", nueva.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    table = "empleados" if db_name == "empleados.db" else "clientes"
    col = "worker_mail"
    pk = "emple_id" if db_name == "empleados.db" else "id"
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), db_name)
    conn = sqlite3.connect(path)
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute(
            f"UPDATE {table} SET password_hash=?, password_salt=? WHERE {col}=? AND {pk}=?",
            (pwd_hash, salt, email, db_row.get(pk)))
        try:
            conn.execute(
                "UPDATE verif_tokens SET usado=1 WHERE email=? AND tipo='recuperacion'",
                (email,))
        except Exception:
            pass
        conn.commit()
    except Exception:
        conn.rollback()
        conn.close()
        return False, "No se pudo guardar el cambio"
    conn.close()
    return True, "Contraseña cambiada correctamente"


def _listar_registros_por_rol(rol: str, filtro: str = ""):
    """Devuelve los registros visibles para el rol (bases + permisos).

    Estructura: {"ok": True, "grupos": [{"db": key, "display": nombre,
                   "registros": [{cliente_id, nombre, email, cel, lat, lng, dir}]}]}
    """
    grupos = []
    filtro = (filtro or "").strip().lower()
    for db_key in PRIMARY_DBS:
        cfg = DB_CONFIG.get(db_key)
        if not cfg or not cfg.get("db_file"):
            continue
        try:
            recs = fetch_records(cfg, {rol}, limit=700)
        except Exception:
            recs = []
        fila = []
        for r in recs:
            nombre = str(r.get("NOMBRE") or "").strip()
            apellido = str(r.get("APELLIDO") or "").strip()
            nombre_completo = (nombre + (" " + apellido if apellido else "")).strip()
            email = str(r.get("EMAIL") or "").strip()
            if filtro and filtro not in nombre_completo.lower() and filtro not in email.lower():
                continue
            fila.append({
                "cliente_id": r.get("CLIENTE_ID") or "",
                "nombre": nombre_completo,
                "email": email,
                "cel": str(r.get("WHATSAPP") or r.get("TEL") or "").strip(),
                "lat": r.get("LATITUD") or r.get("latitud"),
                "lng": r.get("LONGITUD") or r.get("longitud"),
                "dir": str(r.get("DIRECENVIO") or r.get("DIREWORKER") or "").strip(),
            })
        if fila:
            grupos.append({"db": db_key, "display": cfg["display"], "registros": fila})
    return {"ok": True, "grupos": grupos}


def _armar_recorrido_web(rol: str, nombre: str, worker_email: str,
                         emails: list, origen_dir: str = ""):
    """Arma el mapa de recorrido desde la app del celular (por email de registro).

    Valida los registros elegidos contra las bases según el rol, geocodifica
    los que falten y regenera recorrido.html con _render_html_mapa.
    """
    emails = [str(e).strip().lower() for e in (emails or []) if str(e).strip()]
    if not emails:
        return {"ok": False, "error": "Seleccione al menos un registro."}
    base = os.path.dirname(os.path.abspath(__file__))
    datos = _datos_seguridad_empleado(worker_email or "", nombre=nombre or "", rol=rol)
    # WhatsApp real del promotor (54 9 11 2854-4622): la base puede traer el
    # marcador de prueba "5491100000000", se trata como si no tuviera número.
    datosc = dict(datos or {})
    # WhatsApp real del promotor: la base puede traer el marcador de prueba
    # "5491100000000" o "549...", se guarda en formato local (1111111111).
    workerwhapp = (datosc.get("workerwhapp") or "").strip()
    workerwhapp = _formato_wa_local(workerwhapp) or "1111111111"
    contacto = {
        "ADMIN_WHAPP": workerwhapp,
        "TEL_FAMILIAR": workerwhapp,
        "TEL_PROMOTOR": workerwhapp,
        "POLICIA": _formato_wa_local(datosc.get("numero_policia", "")) or "101",
        "WORKER_MAIL": worker_email or datosc.get("worker_mail", ""),
        "EMAIL_FAMILIAR": datosc.get("email_familiar", "rol@gmail.com"),
        "EMAIL_EMPRESA": datosc.get("email_empresa", "rol@gmail.com"),
        "DRIVE_MAIL": datosc.get("drive_mail", ""),
        "DRIVE_TOKEN": "",
    }
    seg = {"dni": datos.get("dni", ""), "zona_asignada": datos.get("zona_asignada", ""),
           "fotoworker": datos.get("fotoworker", ""), "audioworker": datos.get("audioworker", "")}

    vistos = set()
    matching = []
    for db_key in PRIMARY_DBS:
        cfg = DB_CONFIG.get(db_key)
        if not cfg or not cfg.get("db_file"):
            continue
        try:
            recs = fetch_records(cfg, {rol}, limit=1500)
        except Exception:
            recs = []
        for r in recs:
            em = str(r.get("EMAIL") or "").strip().lower()
            if em in emails and em not in vistos:
                vistos.add(em)
                nombre_r = " ".join(x for x in (r.get("NOMBRE"), r.get("APELLIDO")) if x).strip()
                matching.append({
                    "nombre": nombre_r,
                    "email": em,
                    "cel": str(r.get("WHATSAPP") or "").strip(),
                    "dir": str(r.get("DIRECENVIO") or r.get("DIREWORKER") or "").strip(),
                    "lat": r.get("LATITUD") or r.get("latitud"),
                    "lng": r.get("LONGITUD") or r.get("longitud"),
                })
    if not matching:
        return {"ok": False, "error": "Ningún registro de los elegidos es visible para su rol."}

    destinos = []
    avisos = []
    for m in matching:
        lat, lng = m["lat"], m["lng"]
        try:
            lat, lng = float(lat), float(lng)
        except (TypeError, ValueError):
            lat, lng = geocode(m["dir"])
        if lat is None or lng is None:
            avisos.append(f"{m['nombre'] or m['email']} (sin ubicación: {m['dir'] or 'sin dirección en la base'})")
        destinos.append({"nombre": m["nombre"] or m["email"], "direccion": m["dir"],
                         "email": m["email"], "cel": m["cel"], "lat": lat, "lng": lng})

    o_dir = (origen_dir or "").strip()
    olat = olng = None
    if o_dir:
        olat, olng = geocode(o_dir)
    if (olat is None or olng is None) and datos.get("latitud") is not None:
        olat = float(datos["latitud"]); olng = float(datos["longitud"])
        o_dir = o_dir or (datos.get("direccion") or "Inicio del recorrido")
    if olat is None and destinos:
        olat = destinos[0]["lat"]; olng = destinos[0]["lng"]
        o_dir = o_dir or ("Inicio junto a: " + destinos[0]["nombre"])
    if olat is None:
        return {"ok": False, "error": "No se pudo resolver la dirección de inicio (escríbala explícitamente)."}

    prom_nombre = (nombre or worker_email or "Sin nombre").strip()
    slug = re.sub(r"[^A-Za-z0-9]+", "_", prom_nombre).strip("_")
    ficha_name = f"ficha_policial_{slug}.txt"
    ficha_rel = os.path.join("reportes", ficha_name).replace("\\", "/")
    ficha_path = os.path.join(base, ficha_rel)
    try:
        _generar_ficha_policial(prom_nombre, rol, datos, ficha_path)
    except Exception:
        ficha_rel = ""

    ok, html = _render_html_mapa({"lat": olat, "lng": olng, "dir": o_dir},
                                 destinos, seg, contacto, prom_nombre, rol, ficha_rel)
    if not ok:
        return {"ok": False, "error": html}
    try:
        with open(os.path.join(base, "recorrido.html"), "w", encoding="utf-8") as f:
            f.write(html)
    except Exception as e:
        return {"ok": False, "error": f"No se pudo guardar el mapa: {e}"}
    return {"ok": True, "destinos": len(destinos), "archivo": "recorrido.html",
            "avisos": avisos}


class _RecorridoHTTPHandler(SimpleHTTPRequestHandler):
    """Sirve el mapa de recorrido + endpoints POST:
      /guardar_reporte  — guarda auxilio (JSON) en reportes/
      /enviar_evidencia — email con adjuntos (JSON)
      /identificar      — valida email+contraseña (login del celular)
    """

    def end_headers(self):
        if getattr(self, "_cache_no_store", False):
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        super().end_headers()

    def _parsear_body(self):
        raw = getattr(self, "_post_raw", None)
        if raw is None:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            self._post_raw = raw
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def do_GET(self):
        if self.path.split("?")[0] == "/envio_estado":
            user = os.getenv("SMTP_USER") or os.getenv("AUTH_GMAIL_USER")
            pwd = os.getenv("SMTP_PASSWORD") or os.getenv("AUTH_GMAIL_PASSWORD")
            self._json({"ok": True, "email": "ok" if (user and pwd) else "falta"})
            return
        super().do_GET()

    def do_POST(self):
        data = self._parsear_body()
        base = self.directory
        if self.path == "/guardar_reporte":
            filename = str(data.get("filename", "reporte.txt"))
            content = str(data.get("content", ""))
            safe = os.path.basename(filename)
            ruta = os.path.join(base, "reportes", safe)
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(content)
            self._json({"ok": True, "archivo": f"reportes/{safe}"})
        elif self.path == "/enviar_evidencia":
            to = str(data.get("to", "") or "").strip()
            if not to:
                self._json({"ok": False, "error": "Sin destinatario"})
                return
            adjuntos = list(data.get("adjuntos", []))
            ok, error = _enviar_email_evidencia(
                to, str(data.get("asunto", "Evidencia de recorrido")),
                str(data.get("cuerpo", "")), adjuntos)
            # Log de diagnóstico: cada envío queda registrado para distinguir
            # fallo de túnel (no llega) vs fallo de SMTP (llega y falla).
            try:
                peso_kb = sum(len(str(a.get("base64", ""))) for a in adjuntos) * 3 // 4 // 1024
                with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "envios.log"),
                          "a", encoding="utf-8") as f:
                    f.write(f"{datetime.now().isoformat(timespec='seconds')} | to={to} | "
                            f"ok={ok} | adj={len(adjuntos)} | kb={peso_kb} | err={error or '-'}\n")
            except Exception:
                pass
            self._json({"ok": ok, "error": error})
        elif self.path == "/refrescar_token":
            self._json(_refrescar_drive_token())
        elif self.path == "/identificar":
            ok, nombre, rol = _identificar_usuario(
                str(data.get("email", "")), str(data.get("password", "")),
                str(data.get("rol", "")), str(data.get("nombre", "")))
            self._json({"ok": ok, "nombre": nombre, "rol": rol})
        elif self.path == "/registros":
            ok, nombre, rol = _identificar_usuario(
                str(data.get("email", "")), str(data.get("password", "")),
                str(data.get("rol", "")), str(data.get("nombre", "")))
            if not ok:
                self._json({"ok": False, "error": "Credenciales inválidas"})
                return
            self._json(_listar_registros_por_rol(rol, str(data.get("filtro", ""))))
        elif self.path == "/armar_recorrido":
            ok, nombre, rol = _identificar_usuario(
                str(data.get("email", "")), str(data.get("password", "")),
                str(data.get("rol", "")), str(data.get("nombre", "")))
            if not ok:
                self._json({"ok": False, "error": "Credenciales inválidas"})
                return
            origen_dir = str(data.get("origen", "") or "").strip()
            self._json(_armar_recorrido_web(
                rol, nombre, str(data.get("email", "")).strip().lower(),
                list(data.get("emails", [])), origen_dir))
        else:
            self._json({"ok": False, "error": f"Endpoint no encontrado: {self.path}"})

    def _json(self, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        # El mapa debe servirse SIEMPRE fresco (evita que el navegador
        # muestre un recorrido.html cacheado sin los círculos/botones).
        try:
            self.send_header("Cache-Control", "no-store")
            self.send_header("Pragma", "no-cache")
            self.send_header("Expires", "0")
        except Exception:
            pass
        super().end_headers()

    def log_message(self, fmt, *args):
        pass


def get_fields_for_role(rol: str) -> set[str]:
    perms = get_permissions()
    visible = set()
    for db_name in ALL_DBS:
        db_perms = perms.get(db_name, {})
        for field_name, fp in db_perms.items():
            read_roles = fp.get("read", [])
            create_roles = fp.get("create", [])
            if rol in read_roles or rol in create_roles or "*" in read_roles or "*" in create_roles:
                visible.add(field_name)
    return visible


def fetch_records(db_config: dict, roles: set[str],
                  filters: dict[str, str] | None = None,
                  selected_fields: list[str] | None = None,
                  limit: int = 500,
                  user_name: str | None = None,
                  order_fields: list[str] | None = None):
    conn = get_db_connection(db_config)
    if not conn:
        return []
    table = db_config["table"]
    try:
        cursor = conn.execute(f"PRAGMA table_info({table})")
        real_cols = {r[1] for r in cursor.fetchall()}
    except Exception:
        conn.close()
        return []

    perm_group = db_config["perm_group"]
    perms = get_permissions().get(perm_group, {})

    visible_cols = set()
    for field_name, fp in perms.items():
        if not roles:
            continue
        read_roles = fp.get("read", [])
        create_roles = fp.get("create", [])
        # Never expose password fields
        if field_name.upper() in ("PASSWORD_HASH", "PASSWORD_SALT"):
            continue
        for r in roles:
            if r in read_roles or r in create_roles or "*" in read_roles or "*" in create_roles:
                visible_cols.add(field_name)
                break

    # Always include tracking fields + cliente_id for all roles, regardless of permissions
    for _tf in ("CLIENTE_ID", "DATE", "ORIGEN_DB", "USUARIO",
                "ROL_INGRESO", "USUARIO_DB", "ROL"):
        if perm_field_to_db_col(_tf) in real_cols:
            visible_cols.add(_tf)
    if "ROL_INGRESO" in visible_cols:
        visible_cols.remove("ROL_INGRESO")
        if "ROL" not in visible_cols:
            visible_cols.add("ROL")

    db_cols = []
    header_map = {}
    for fn in sorted(visible_cols, key=lambda x: list(perms.keys()).index(x) if x in perms else 999):
        col = perm_field_to_db_col(fn)
        if col in real_cols:
            db_cols.append(col)
            header_map[col] = fn
        elif fn == "ROL" and "rol_ingreso" in real_cols:
            db_cols.append("rol_ingreso")
            header_map["rol_ingreso"] = "ROL"
        elif col == "fecha_alta" and "fecha_alta" not in real_cols:
            for alt in ["date", "fecha"]:
                if alt in real_cols:
                    db_cols.append(alt)
                    header_map[alt] = fn
                    break

    # Always include email column for record merging, regardless of permissions
    if "email" in real_cols and "email" not in db_cols:
        db_cols.append("email")
        header_map["email"] = "EMAIL"

    # If user selected specific fields, filter to only those (plus DATE always)
    if selected_fields is not None:
        filtered_cols = []
        for c in db_cols:
            fn = header_map.get(c, c)
            if fn in selected_fields or fn.upper() in ("DATE", "EMAIL"):
                filtered_cols.append(c)
        if not filtered_cols:
            # At least include DATE if nothing else
            for dc in ["date", "fecha_alta", "fecha"]:
                if dc in real_cols:
                    filtered_cols = [dc]
                    break
        db_cols = filtered_cols

    if not db_cols:
        conn.close()
        return []

    date_col = None
    for dc in ["date", "fecha_alta", "fecha"]:
        if dc in real_cols:
            date_col = dc
            break

    order_clause = ""
    if order_fields:
        order_clause = _build_order_clause(order_fields, real_cols)
        # SELECT DISTINCT requires every ORDER BY column to be in the
        # SELECT list; otherwise the query fails and returns no rows.
        for fn in order_fields:
            col = perm_field_to_db_col(fn)
            if col in real_cols and col not in db_cols:
                db_cols.append(col)
                header_map[col] = header_map.get(col, fn)
    if not order_clause and date_col:
        order_clause = f"ORDER BY {date_col} DESC"

    # WHERE conditions: each checked field filters its OWN column
    conditions = []
    params = []
    if filters:
        for fname, val in filters.items():
            col = perm_field_to_db_col(fname)
            if col in real_cols:
                conditions.append(f"{col} LIKE ?")
                params.append(f"%{val}%")

    # Isolation by fuente column: each role sees only its own source
    is_admin = "admin" in roles
    has_fuente = "fuente" in real_cols
    if not is_admin and has_fuente:
        if "promotor" in roles and user_name and "usuario" in real_cols:
            conditions.append("usuario = ?")
            params.append(user_name)
            conditions.append("fuente = 'promotor'")
        elif "socio" in roles and user_name and "usuario" in real_cols:
            conditions.append("usuario = ?")
            params.append(user_name)
            conditions.append("fuente = 'socio'")
        elif "analista" in roles:
            conditions.append("fuente = 'web'")
        else:
            # Other non-admin roles: only see organic records
            conditions.append("fuente = 'web'")

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    col_list = ", ".join(db_cols)

    sql = f"SELECT DISTINCT {col_list} FROM {table} {where} {order_clause} LIMIT {limit}"
    try:
        cursor = conn.execute(sql, params)
        rows = cursor.fetchall()
    except Exception:
        conn.close()
        return []

    conn.close()
    result = []
    for row in rows:
        record = {}
        for i, col in enumerate(db_cols):
            record[header_map.get(col, col)] = row[i] if i < len(row) else ""
        # Reorder: DATE and EMAIL first
        ordered = {}
        for prio in ("DATE", "EMAIL"):
            if prio in record:
                ordered[prio] = record.pop(prio)
        ordered.update(record)
        result.append(_descifrar_registro(ordered))
    return result


# ===============================================================
# Aplicación principal
# ===============================================================
class ConsultaDB:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Consulta DB — Salud Natura")
        self.root.configure(bg=TK_BG)
        self.style = configurar_estilo()

        self.selected_role: str = ""
        self.selected_db: str | None = None
        self.selected_dbs: list[str] = []
        self.current_records: list[dict] = []
        self.selected_records: list[dict] = []
        self.accumulated_records: list[dict] = []
        self._db_queue: list[str] = []
        self._field_selection_mode = False
        self.viewed_record: dict | None = None
        self.comment_text = ""
        self.auth_email: str = ""
        self.auth_nombre: str = ""
        self.auth_apellido: str = ""
        self._field_perms: dict[str, str] = {}  # field_name → "READ"|"CREATE"|"NONE"
        self._tk4_view_fields: list[str] | None = None  # global VER field selection
        self._primary_order_fields: list[str] = []  # primary DB fields available for ordering
        self._primary_order_text: str = ""  # last typed order text
        self._active_order_fields: list[str] = []  # order applied to last CONSULTAR

        self._build_main_window()

    def _clear_root(self):
        for w in self.root.winfo_children():
            w.destroy()

    def _responsive_grid(self, parent, rows=1, cols=1):
        for r in range(rows):
            parent.grid_rowconfigure(r, weight=1)
        for c in range(cols):
            parent.grid_columnconfigure(c, weight=1)

    # ===========================================================
    # PANTALLA INICIAL — Selección de Rol y Base de Datos
    # ===========================================================
    def _save_filter_state(self):
        state = {}
        filters_ok = False
        state["role"] = self._role_var.get() if hasattr(self, '_role_var') else ""
        if hasattr(self, '_db_vars'):
            state["db_vars"] = {k: v.get() for k, v in self._db_vars.items()}
        if hasattr(self, '_filter_widgets'):
            fv = {}
            fc = {}
            for fn, (var, ent) in self._filter_widgets.items():
                try:
                    fv[fn] = ent.get()
                    fc[fn] = var.get()
                    filters_ok = True
                except tk.TclError:
                    pass
            state["filter_vals"] = fv
            state["filter_checks"] = fc
        if hasattr(self, '_sec_field_vars'):
            state["sec_vars"] = {k: v.get() for k, v in self._sec_field_vars.items()}
        if getattr(self, '_primary_order_fields', None):
            state["primary_order_fields"] = list(self._primary_order_fields)
            if getattr(self, '_primary_order_text', ""):
                state["primary_order_selected"] = self._primary_order_text
        if filters_ok or not hasattr(self, '_saved_state'):
            self._saved_state = state

    def _restore_filter_state(self):
        if not hasattr(self, '_saved_state'):
            return
        s = self._saved_state
        if s.get("role") and hasattr(self, '_role_var'):
            self._role_var.set(s["role"])
        if hasattr(self, '_db_vars') and "db_vars" in s:
            for k, val in s["db_vars"].items():
                if k in self._db_vars:
                    self._db_vars[k].set(val)
        if hasattr(self, '_filter_widgets') and "filter_vals" in s:
            for fn, val in s["filter_vals"].items():
                if fn in self._filter_widgets:
                    var, ent = self._filter_widgets[fn]
                    try:
                        ent.delete(0, "end")
                        ent.insert(0, val)
                    except Exception:
                        pass
            if "filter_checks" in s:
                for fn, chk in s["filter_checks"].items():
                    if fn in self._filter_widgets:
                        var, _ = self._filter_widgets[fn]
                        try:
                            var.set(chk)
                        except Exception:
                            pass
        if hasattr(self, '_sec_field_vars') and "sec_vars" in s:
            for k, val in s["sec_vars"].items():
                if k in self._sec_field_vars:
                    self._sec_field_vars[k].set(val)
        if "primary_order_fields" in s:
            self._primary_order_fields = list(s["primary_order_fields"])
        if "primary_order_selected" in s:
            self._primary_order_text = s["primary_order_selected"]

    def _build_main_window(self):
        self._clear_root()
        self.root.geometry("700x650")
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - 700) // 2
        y = (sh - 650) // 2
        self.root.geometry(f"700x650+{x}+{y}")

        was_authed = bool(self.auth_email)

        main = ttk.Frame(self.root, style="TFrame")
        main.pack(fill="both", expand=True, padx=10, pady=10)
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=1)

        can = tk.Canvas(main, bg=TK_BG, highlightthickness=0)
        vbar = ttk.Scrollbar(main, orient="vertical", command=can.yview)
        scroll_f = ttk.Frame(can, style="Card.TFrame")
        scroll_f.bind("<Configure>", lambda e: can.configure(scrollregion=can.bbox("all")))
        can.create_window((0, 0), window=scroll_f, anchor="nw", width=can.winfo_width())
        can.bind("<Configure>", lambda e: can.itemconfig("all", width=e.width))
        can.configure(yscrollcommand=vbar.set)
        can.grid(row=0, column=0, sticky="nsew")
        vbar.grid(row=0, column=1, sticky="ns")
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(0, weight=1)
        def _mw(e):
            can.yview_scroll(int(-1*(e.delta/120)), "units")
        def _mw_up(e):
            can.yview_scroll(-3, "units")
        def _mw_dn(e):
            can.yview_scroll(3, "units")
        can.bind("<Enter>", lambda e: (
            can.bind_all("<MouseWheel>", _mw),
            can.bind_all("<Button-4>", _mw_up),
            can.bind_all("<Button-5>", _mw_dn),
        ))
        can.bind("<Leave>", lambda e: (
            can.unbind_all("<MouseWheel>"),
            can.unbind_all("<Button-4>"),
            can.unbind_all("<Button-5>"),
        ))
        card = ttk.Frame(scroll_f, style="Card.TFrame")
        card.pack(fill="both", expand=True, padx=8, pady=8)

        inner = ttk.Frame(card, style="Card.TFrame")
        inner.pack(fill="both", expand=True, padx=12, pady=10)

        ttk.Label(inner, text="Consulta Bases de Datos",
                  style="CardTitle.TLabel").pack(pady=(4, 2))
        ttk.Label(inner, text="Indique su rol y autentíquese.",
                  style="CardSubtitle.TLabel").pack(pady=(0, 10))

        # ── Roles (single selection) ──
        role_frame = ttk.LabelFrame(inner, text="  ROL  ", style="TLabelframe")
        role_frame.pack(fill="x", pady=(0, 10))

        self._role_var = tk.StringVar(value="")
        rf_inner = ttk.Frame(role_frame, style="Card.TFrame")
        rf_inner.pack(fill="x", padx=6, pady=6)

        cols = 3
        for i, rol in enumerate(ALL_ROLES):
            display = ROLE_DISPLAY.get(rol, rol.upper())
            rb = ttk.Radiobutton(rf_inner, text=display,
                                 variable=self._role_var, value=rol,
                                 style="Gold.TRadiobutton")
            rb.grid(row=i // cols, column=i % cols, sticky="w", padx=4, pady=1)

        if was_authed:
            self._auth_label = ttk.Label(inner, text="",
                                         font=FONT_SMALL, foreground=TK_SUCCESS_TEXT,
                                         background=TK_CARD)
            self._auth_label.pack(pady=(4, 0))
            role_disp = ROLE_DISPLAY.get(self.selected_role, self.selected_role.upper())
            self._auth_label.config(
                text=f"Autenticado: {self.auth_nombre} {self.auth_apellido} ({self.auth_email}) — {role_disp}",
                foreground=TK_SUCCESS_TEXT)
            auth_btn_f = ttk.Frame(inner, style="Card.TFrame")
            auth_btn_f.pack(pady=2)
            ttk.Button(auth_btn_f, text="CAMBIAR ROL", style="Dim.TButton",
                       command=self._cambiar_rol).pack(side="left", padx=4)
            self._post_auth_frame = ttk.Frame(inner, style="Card.TFrame")
            self._build_post_auth()
            self._post_auth_frame.pack(fill="both", expand=True, pady=(10, 0))
            self._restore_filter_state()
            return
        else:
            # ── Botón autenticar ──
            self._auth_label = ttk.Label(inner, text="",
                                         font=FONT_SMALL, foreground=TK_SUCCESS_TEXT,
                                         background=TK_CARD)
            self._auth_label.pack(pady=(4, 0))

            auth_btn_f = ttk.Frame(inner, style="Card.TFrame")
            auth_btn_f.pack(pady=6)
            ttk.Button(auth_btn_f, text="AUTENTICAR", style="Gold.TButton",
                       command=self._auth_desde_menu).pack(side="left", padx=4)
            ttk.Button(auth_btn_f, text="SALIR", style="Dim.TButton",
                       command=self.root.destroy).pack(side="left", padx=4)

            # ── Sección post-autenticación (inicia oculta) ──
            self._post_auth_frame = ttk.Frame(inner, style="Card.TFrame")

        self._build_post_auth()

    def _build_post_auth(self):
        # Bases de datos primarias (clientes: staging, final, clientes.db)
        db_frame = ttk.LabelFrame(self._post_auth_frame, text="  BASES DE DATOS (clientes)  ",
                                  style="TLabelframe")
        db_frame.pack(fill="x", pady=(0, 6))

        self._db_vars: dict[str, tk.BooleanVar] = {}
        dbinner = ttk.Frame(db_frame, style="Card.TFrame")
        dbinner.pack(fill="x", padx=6, pady=6)

        for db_key in PRIMARY_DBS + SECONDARY_DBS:
            cfg = DB_CONFIG[db_key]
            if cfg.get("db_file"):
                fpath = os.path.join(os.path.dirname(__file__), cfg["db_file"])
                if not os.path.exists(fpath):
                    continue
            else:
                continue
            var = tk.BooleanVar(value=False)
            self._db_vars[db_key] = var
            cb = ttk.Checkbutton(dbinner, text=cfg["display"],
                                 variable=var,
                                 style="Gold.TCheckbutton")
            cb.pack(anchor="w", padx=4, pady=1)
            var.trace_add("write", lambda *_: self._actualizar_filtros())

        # Filtros
        self._filt_frame = ttk.LabelFrame(
            self._post_auth_frame,
            text="  FILTROS (marque campos y escriba valor)  ",
            style="TLabelframe")
        self._filt_frame.pack(fill="x", pady=(0, 6))
        self._filt_inner = ttk.Frame(self._filt_frame, style="Card.TFrame")
        self._filt_inner.pack(fill="x", padx=6, pady=4)
        self._filter_widgets: dict[str, tuple[tk.BooleanVar, tk.Entry]] = {}

        # Botones post-auth
        btn_f = ttk.Frame(self._post_auth_frame, style="Card.TFrame")
        btn_f.pack(pady=10)

        ttk.Button(btn_f, text="CONSULTAR", style="Gold.TButton",
                   command=self._consultar).pack(side="left", padx=4)
        ttk.Button(btn_f, text="DATOS DE SEGURIDAD", style="Gold.TButton",
                   command=self._datos_seguridad).pack(side="left", padx=4)
        ttk.Button(btn_f, text="SALIR", style="Dim.TButton",
                   command=self.root.destroy).pack(side="left", padx=4)

        self._status_label = ttk.Label(self._post_auth_frame, text="",
                                        font=FONT_SMALL, foreground=TK_TEXT_DIM,
                                        background=TK_CARD)
        self._status_label.pack(pady=(4, 0))

    def _datos_seguridad(self):
        """Ventana de Datos de Seguridad del empleado autenticado.

        Lee/escribe empleados.db. Los campos sensibles (direworker, drive_token)
        se guardan cifrados y se muestran descifrados.
        """
        if not self.auth_email:
            messagebox.showwarning("Sin autenticar",
                                   "Debe autenticarse antes de acceder a sus datos.")
            return
        db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "empleados.db")
        full_name = f"{self.auth_nombre} {self.auth_apellido}".strip()
        emple_row = None
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            emple_row = _buscar_empleado(conn, self.auth_email, full_name,
                                         self.selected_role)
            conn.close()
        except sqlite3.Error:
            emple_row = None
        if not emple_row:
            messagebox.showwarning("Error",
                                   "No se encontró el empleado en empleados.db.")
            return
        emple_id = emple_row["emple_id"]

        dialog = tk.Toplevel(self.root)
        dialog.title("Datos de Seguridad")
        dialog.configure(bg=TK_CARD)
        dialog.transient(self.root)
        dialog.grab_set()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        dw, dh = 700, 600
        dialog.geometry(f"{dw}x{dh}+{(sw - dw) // 2}+{(sh - dh) // 2}")

        main = ttk.Frame(dialog, style="Card.TFrame")
        main.pack(fill="both", expand=True, padx=12, pady=10)
        ttk.Label(main, text="Datos de Seguridad",
                  style="CardTitle.TLabel", font=("Cinzel", 11, "bold")).pack(pady=(0, 4))

        start_f = ttk.Frame(main, style="Card.TFrame")
        start_f.pack(fill="x", padx=2, pady=(0, 4))
        ttk.Label(start_f, text="DIRECCIÓN INICIAL DEL RECORRIDO (opcional):",
                  style="FieldLabel.TLabel",
                  font=("EB Garamond", 9, "bold"), wraplength=560,
                  justify="left").pack(anchor="w")
        self._start_var = tk.StringVar(value=getattr(self, "_direccion_inicial", ""))
        start_e = ttk.Entry(start_f, textvariable=self._start_var, font=FONT_BODY)
        start_e.pack(fill="x", ipady=2)
        start_e.bind("<Return>", lambda _ev: _guardar())
        ttk.Label(start_f, text="Si queda vacía, el recorrido usa el domicilio "
                                "registrado para este rol.",
                  style="FieldLabel.TLabel", foreground=TK_TEXT_DIM).pack(anchor="w")

        canvas = tk.Canvas(main, bg=TK_CARD, highlightthickness=0)
        scrollbar = ttk.Scrollbar(main, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas, style="Card.TFrame")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        FIELDS = [
            ("DATE (fecha del registro en empleados.db):", "date", "", False),
            ("EMAIL del trabajador:", "worker_mail", "", False),
            ("WHATSAPP del trabajador:", "workerwhapp", "", False),
            ("DOMICILIO (calle y número):", "direworker", "", False),
            ("ZONA:", "zona", "", False),
            ("DNI:", "dni", "", False),
            ("SALUD (grupo sanguíneo, alergias):", "salud", "", True),
            ("MOVILIDAD (medio, vehículo patente/color/modelo, licencia):", "movilidad", "", True),
            ("CONTACTO / SEGURIDAD (whatsapp familiar 1 y 2, horarios):",
             "contacto_seguridad", "", True),
            ("Teléfono Empresa (llamada problemas):", "tel_empresa", "", False),
            ("Número de Policía (llamada emergencia):", "numero_policia", "", False),
            ("Google Drive (correo donde se respalda la evidencia):", "drive_mail", "", False),
            ("Token OAuth de Google Drive (se guarda cifrado):", "drive_token", "", True),
            ("Refresh token OAuth de Google Drive (renovación automática):", "drive_refresh", "", True),
            ("PROVINCIA, PAÍS:", "provincia_pais", "", False),
            ("PERFIL FÍSICO (edad, altura, peso, cabello, tez, ojos):", "perfil_fisico", "", True),
            ("LABORAL (horario laboral, días de trabajo):", "laboral", "", True),
            ("FOTO del trabajador (ruta/nombre de archivo, ej. analopez.jpg):",
             "fotoworker", "", False),
            ("AUDIO del trabajador (ruta/nombre de archivo, ej. analopez.mp3):",
             "audioworker", "", False),
        ]
        vars_map = {}

        def _add_row(canvas_inner, key, label, default, multiline, readonly=False):
            f = ttk.Frame(canvas_inner, style="Card.TFrame")
            f.pack(fill="x", pady=2)
            ttk.Label(f, text=label, style="FieldLabel.TLabel",
                      font=("EB Garamond", 9, "bold"), wraplength=500,
                      justify="left").pack(anchor="w")
            if multiline:
                w = tk.Text(f, height=3, bg="#ffffff", fg=TK_BLACK,
                            insertbackground=TK_BLACK, font=FONT_BODY,
                            relief="flat", bd=4, wrap="word")
                w.pack(fill="x", ipady=2)
                vars_map[key] = w
            else:
                v = tk.StringVar(value=default)
                vars_map[key] = v
                e = ttk.Entry(f, textvariable=v, font=FONT_BODY,
                              style="Seguridad.TEntry")
                e.pack(fill="x", ipady=2)
                if readonly:
                    e.configure(state="readonly")
                e.bind("<Return>", lambda _ev: _guardar())

        for label, key, default, multiline in FIELDS:
            _add_row(inner, key, label, default, multiline,
                     readonly=(key in ("date", "worker_mail")))

        def _set(key, val):
            if not val:
                return
            target = vars_map.get(key)
            if target is None:
                return
            if isinstance(target, tk.Text):
                target.insert("1.0", val)
            else:
                target.set(val)

        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            row = _buscar_empleado(conn, self.auth_email, full_name, self.selected_role)
            if row:
                for key, col in [
                        ("date", "date"), ("worker_mail", "worker_mail"),
                        ("workerwhapp", "workerwhapp"), ("direworker", "direworker"),
                        ("zona", "zona"), ("provincia_pais", "provincia_pais"),
                        ("dni", "dni"), ("perfil_fisico", "perfil_fisico"),
                        ("salud", "salud"), ("movilidad", "movilidad"),
                        ("contacto_seguridad", "contacto_seguridad"),
                        ("laboral", "laboral"), ("fotoworker", "fotoworker"),
                        ("audioworker", "audioworker")]:
                    val = _descifrar_campo(row[col]) if col == "direworker" else row[col]
                    _set(key, val)
            admin_row = conn.execute(
                "SELECT tel_empresa, numero_policia, drive_mail, drive_token, drive_refresh "
                "FROM empleados WHERE rol=? LIMIT 1", (ROLE_ADMIN,)).fetchone()
            conn.close()
            if admin_row:
                if admin_row[0]:
                    _set("tel_empresa", admin_row[0])
                if admin_row[1]:
                    _set("numero_policia", admin_row[1])
                if admin_row[2]:
                    _set("drive_mail", admin_row[2])
                if admin_row[3]:
                    _set("drive_token", _descifrar_drive_token(admin_row[3]))
                if admin_row[4]:
                    _set("drive_refresh", _descifrar_drive_token(admin_row[4]))
        except Exception:
            pass

        # Campos de solo lectura autocompletados
        _set("worker_mail", self.auth_email)
        date_target = vars_map.get("date")
        if date_target is None or not date_target.get():
            _set("date", datetime.now().strftime("%d-%m-%Y"))

        def _guardar():
            def _val(key):
                target = vars_map.get(key)
                if isinstance(target, tk.Text):
                    return target.get("1.0", "end-1c").strip()
                return target.get().strip() if target else ""

            try:
                self._direccion_inicial = self._start_var.get().strip()
                emp_cols = ["worker_mail", "workerwhapp", "direworker", "zona",
                            "provincia_pais", "dni", "perfil_fisico", "salud",
                            "movilidad", "contacto_seguridad", "laboral",
                            "fotoworker", "audioworker"]
                sets = {c: _val(c) for c in emp_cols}
                sets["direworker"] = _cifrar_campo(sets.get("direworker", ""))
                sets_str = ", ".join(f"{c}=?" for c in sets)
                conn = sqlite3.connect(db_path)
                conn.execute(f"UPDATE empleados SET {sets_str} WHERE emple_id=?",
                             list(sets.values()) + [emple_id])

                admin_cols = {"tel_empresa": _val("tel_empresa"),
                              "numero_policia": _val("numero_policia"),
                              "drive_mail": _val("drive_mail"),
                              "drive_token": _cifrar_drive_token(_val("drive_token")),
                              "drive_refresh": _cifrar_drive_token(_val("drive_refresh"))}
                acol_str = ", ".join(f"{c}=?" for c in admin_cols)
                conn.execute(f"UPDATE empleados SET {acol_str} WHERE rol=?",
                             list(admin_cols.values()) + [ROLE_ADMIN])
                conn.commit()
                conn.close()
                messagebox.showinfo("Guardado", "Datos de Seguridad actualizados.")
                dialog.destroy()
            except Exception as e:
                try:
                    conn.close()
                except Exception:
                    pass
                messagebox.showerror("Error", f"No se pudo guardar:\n{e}")

        btn_f = ttk.Frame(main, style="Card.TFrame")
        btn_f.pack(pady=8)
        ttk.Button(btn_f, text="GUARDAR", style="Gold.TButton",
                   command=_guardar).pack(side="left", padx=4)
        ttk.Button(btn_f, text="CANCELAR", style="Dim.TButton",
                   command=dialog.destroy).pack(side="left", padx=4)

    def _configurar_zonas(self):
        """Admin: configura el punto de referencia para la asignación de zonas."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Configurar Zonas y Referencia")
        dialog.configure(bg=TK_CARD)
        dialog.transient(self.root)
        dialog.grab_set()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        dw, dh = 500, 360
        dialog.geometry(f"{dw}x{dh}+{(sw - dw) // 2}+{(sh - dh) // 2}")

        main = ttk.Frame(dialog, style="Card.TFrame")
        main.pack(fill="both", expand=True, padx=8, pady=8)
        ttk.Label(main, text="Configuración de Zonas",
                  style="CardTitle.TLabel", font=("Cinzel", 11, "bold")).pack(pady=(4, 2))

        domicilio = ""
        try:
            _d = _datos_seguridad_empleado(
                self.auth_email,
                nombre=f"{self.auth_nombre} {self.auth_apellido}".strip(),
                rol=self.selected_role)
            domicilio = (_d.get("direccion") or "").strip()
        except Exception:
            domicilio = ""

        ref = _cargar_referencia()
        ref_frame = tk.LabelFrame(main, text="Punto de Referencia", bg=TK_CARD,
                                  fg=TK_GOLD, font=FONT_LABEL, padx=6, pady=6)
        ref_frame.pack(fill="x", padx=6, pady=4)
        tk.Label(ref_frame, text="Dirección (por defecto: domicilio del "
                                 "empleado logueado):", bg=TK_CARD, fg=TK_TEXT,
                 font=FONT_BODY, wraplength=460, justify="left").pack(anchor="w")
        ref_entry = tk.Entry(ref_frame, bg=TK_INPUT, fg=TK_TEXT,
                             insertbackground=TK_GOLD, font=FONT_BODY,
                             relief="flat", bd=4)
        ref_entry.pack(fill="x", ipady=2)
        ref_entry.insert(0, domicilio or ref.get("direccion", ""))
        info_var = tk.StringVar()
        if ref.get("latitud"):
            info_var.set(f"Referencia guardada: {ref['latitud']}, {ref['longitud']} "
                         f"({ref.get('zona', 'A')})")
        info_lbl = tk.Label(ref_frame, textvariable=info_var, bg=TK_CARD,
                            fg=TK_SUCCESS_TEXT, font=FONT_SMALL, wraplength=450,
                            justify="left")
        info_lbl.pack(anchor="w", pady=(4, 0))

        tk.Label(main, text="Zonas (A-E) asignadas por distancia desde el punto "
                            "de referencia: A ≤2km, B ≤5km, C ≤10km, D ≤20km, E +20km",
                 style="FieldLabel.TLabel", font=("EB Garamond", 9),
                 wraplength=460, justify="left").pack(anchor="w", padx=8, pady=(10, 0))

        def _geocodificar():
            direccion = ref_entry.get().strip()
            if not direccion:
                messagebox.showwarning("Sin dirección",
                                       "Ingrese una dirección para geocodificar.")
                return
            lat, lng = geocode(direccion)
            if lat is None:
                info_var.set("No se pudo geocodificar la dirección (sin conexión o no encontrada).")
                info_lbl.configure(foreground=TK_ERROR_TEXT)
                return
            info_var.set(f"Coordenadas: {lat}, {lng}")
            info_lbl.configure(foreground=TK_SUCCESS_TEXT)

        def _guardar_config():
            direccion = ref_entry.get().strip()
            if not direccion:
                messagebox.showwarning("Sin dirección", "La referencia no puede estar vacía.")
                return
            lat, lng = geocode(direccion)
            if lat is None:
                messagebox.showwarning("Sin geocodificar",
                                       "Primero geocodifique la dirección (o revise la conexión).")
                return
            _guardar_referencia(direccion, lat, lng)
            db_keys = ([k for k, v in self._db_vars.items() if v.get()]
                       if hasattr(self, "_db_vars") else [])
            if not db_keys:
                messagebox.showinfo("Guardado", "Punto de referencia guardado.")
                dialog.destroy()
                return
            if not messagebox.askyesno(
                    "Asignar zonas",
                    "Punto de referencia guardado.\n\n"
                    "¿Asignar zona (A-E) a los registros de las bases de datos marcadas?\n"
                    "(Requiere conexión a Internet)"):
                dialog.destroy()
                return
            total, asignadas, sin_geo = self._asignar_zonas_en_bd(db_keys, lat, lng)
            messagebox.showinfo("Zonas asignadas",
                                f"{asignadas} de {total} registros con zona asignada.\n"
                                f"{sin_geo} sin geocodificar (sin dirección o sin conexión).")
            dialog.destroy()

        btn_f = ttk.Frame(main, style="Card.TFrame")
        btn_f.pack(pady=8)
        ttk.Button(btn_f, text="GEOCODIFICAR", style="Dim.TButton",
                   command=_geocodificar).pack(side="left", padx=4)
        ttk.Button(btn_f, text="GUARDAR", style="Gold.TButton",
                   command=_guardar_config).pack(side="left", padx=4)
        ttk.Button(btn_f, text="CANCELAR", style="Dim.TButton",
                   command=dialog.destroy).pack(side="left", padx=4)

    def _asignar_zonas_en_bd(self, db_keys, ref_lat, ref_lng):
        """Geocodifica y asigna zona (A-E) a los registros de las BD marcadas."""
        total = asignadas = sin_geo = 0
        for db_key in db_keys:
            cfg = DB_CONFIG.get(db_key)
            if not cfg or not cfg.get("db_file"):
                continue
            table = cfg["table"]
            conn = get_db_connection(cfg)
            if not conn:
                continue
            try:
                cols_info = conn.execute(f"PRAGMA table_info({table})").fetchall()
                cols = [c[1] for c in cols_info]
                real_cols = set(cols)
                addr_col = next((c for c in ("direcenvio", "direccion_completa",
                                             "direccion1", "direccion2", "direccion",
                                             "direworker")
                                 if c in real_cols), None)
                lat_col = "latitud" if "latitud" in real_cols else None
                lng_col = "longitud" if "longitud" in real_cols else None
                zona_col = "zona" if "zona" in real_cols else None
                if not addr_col or not zona_col:
                    conn.close()
                    continue
                rows = conn.execute(f"SELECT * FROM {table}").fetchall()
                for r in rows:
                    rec = dict(zip(cols, r))
                    total += 1
                    lat = rec.get(lat_col) if lat_col else None
                    lng = rec.get(lng_col) if lng_col else None
                    if not lat or not lng:
                        direccion = _descifrar_campo(rec.get(addr_col) or "")
                        if not direccion:
                            sin_geo += 1
                            continue
                        lat, lng = geocode(direccion)
                        if lat is None:
                            sin_geo += 1
                            continue
                    try:
                        lat, lng = float(lat), float(lng)
                    except (TypeError, ValueError):
                        sin_geo += 1
                        continue
                    km = haversine(float(ref_lat), float(ref_lng), lat, lng)
                    zona = _zona_por_distancia(km)
                    updates = {}
                    if lat_col:
                        updates[lat_col] = lat
                    if lng_col:
                        updates[lng_col] = lng
                    if zona_col:
                        updates[zona_col] = zona
                    where, where_args = None, []
                    email = (str(rec.get("email") or "").strip().lower()
                             if "email" in real_cols else "")
                    if email:
                        where, where_args = "LOWER(email)=?", [email]
                    elif "cliente_id" in real_cols and rec.get("cliente_id"):
                        where, where_args = "cliente_id=?", [rec["cliente_id"]]
                    elif "emple_id" in real_cols and rec.get("emple_id"):
                        where, where_args = "emple_id=?", [rec["emple_id"]]
                    if not where:
                        sin_geo += 1
                        continue
                    set_clause = ", ".join(f"{c}=?" for c in updates)
                    conn.execute(f"UPDATE {table} SET {set_clause} WHERE {where}",
                                 list(updates.values()) + where_args)
                    asignadas += 1
                conn.commit()
            except Exception:
                pass
            finally:
                try:
                    conn.close()
                except Exception:
                    pass
        return total, asignadas, sin_geo

    def _asignar_zonas(self, records: list[dict]):
        """Geocodifica los registros visibles y guarda lat/lng/zona en su BD."""
        ref = _cargar_referencia()
        if not ref.get("latitud"):
            messagebox.showinfo("Sin referencia",
                                "Primero configure el punto de referencia (admin).")
            return
        if not records:
            messagebox.showinfo("Sin registros", "No hay registros para asignar zonas.")
            return
        if not messagebox.askyesno("Asignar zonas",
                                   f"¿Geocodificar y asignar zona a {len(records)} "
                                   "registro(s)?\n(Requiere conexión a Internet)"):
            return
        asignadas = 0
        sin_geo = 0
        for rec in records:
            lat = rec.get("LATITUD") or rec.get("latitud")
            lng = rec.get("LONGITUD") or rec.get("longitud")
            direccion = rec.get("DIRECENVIO") or rec.get("direcenvio") or ""
            if not lat or not lng:
                if not direccion:
                    sin_geo += 1
                    continue
                lat, lng = geocode(direccion)
                if lat is None:
                    sin_geo += 1
                    continue
            try:
                lat, lng = float(lat), float(lng)
            except (TypeError, ValueError):
                sin_geo += 1
                continue
            km = haversine(float(ref["latitud"]), float(ref["longitud"]), lat, lng)
            zona = _zona_por_distancia(km)
            rec["ZONA"] = zona
            rec["LATITUD"] = lat
            rec["LONGITUD"] = lng
            self._guardar_coordenadas_cliente(rec, lat, lng, zona)
            asignadas += 1
        messagebox.showinfo("Zonas asignadas",
                            f"{asignadas} registros con zona asignada.\n"
                            f"{sin_geo} sin geocodificar (sin dirección o sin conexión).")

    def _guardar_coordenadas_cliente(self, rec: dict, lat, lng, zona: str):
        """Persiste lat/lng/zona en la fila del cliente (por email o cliente_id)."""
        cfg = DB_CONFIG.get(self.selected_db)
        if not cfg or not cfg.get("db_file"):
            return
        table = cfg["table"]
        email = str(rec.get("EMAIL") or rec.get("email") or "").strip().lower()
        try:
            conn = get_db_connection(cfg)
            if not conn:
                return
            real_cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
            updates = {}
            if "latitud" in real_cols:
                updates["latitud"] = lat
            if "longitud" in real_cols:
                updates["longitud"] = lng
            if "zona" in real_cols:
                updates["zona"] = zona
            if not updates:
                conn.close()
                return
            set_clause = ", ".join(f"{c}=?" for c in updates)
            if email and "email" in real_cols:
                conn.execute(f"UPDATE {table} SET {set_clause} WHERE LOWER(email)=?",
                             list(updates.values()) + [email])
            elif "cliente_id" in real_cols and rec.get("CLIENTE_ID"):
                conn.execute(f"UPDATE {table} SET {set_clause} WHERE cliente_id=?",
                             list(updates.values()) + [rec["CLIENTE_ID"]])
            conn.commit()
            conn.close()
        except Exception:
            try:
                conn.close()
            except Exception:
                pass

    def _recorrido(self):
        """Genera el recorrido (mapa HTML) para los registros acumulados marcados."""
        records = []

        # 1) Prioridad: registros acumulados de las 3 bases (tkinter4 / listado final).
        #    Se respeta solo el subconjunto marcado en el listado final si hay vars.
        acc = getattr(self, "accumulated_records", []) or []
        tk2 = getattr(self, "_tk2_check_vars", [])
        if acc:
            if tk2 and len(tk2) == len(acc):
                records = [rec for var, rec in tk2 if var.get()]
                if not records:
                    records = list(acc)
            else:
                records = list(acc)
        # 2) Ordenar por los campos primarios elegidos (secuencia del usuario)
        order_fields = getattr(self, "_active_order_fields", None) or []
        if records and order_fields:
            def _key(rec):
                vals = []
                for fn in order_fields:
                    col = perm_field_to_db_col(fn)
                    v = rec.get(fn, rec.get(col, ""))
                    vals.append(("" if v is None else str(v)).lower())
                return vals
            records.sort(key=_key)
        if not records:
            # 3) Fallback: registros marcados de la pantalla en curso
            check_vars = getattr(self, "_check_vars", [])
            if check_vars:
                records = [r for r, v in zip(self.current_records, check_vars) if v.get()]
        if not records:
            records = list(getattr(self, "current_records", []) or [])
        if not records:
            messagebox.showinfo("Sin selección",
                                "Seleccione al menos un registro para el recorrido.")
            return
        if self.selected_role not in ("admin", "promotor", "delivery"):
            messagebox.showwarning("Permiso",
                                   "El recorrido está disponible para promotor, delivery y admin.")
            return

        datos = _datos_seguridad_empleado(
            self.auth_email,
            nombre=f"{self.auth_nombre} {self.auth_apellido}".strip(),
            rol=self.selected_role)
        emp_dir = (datos.get("direccion") or "").strip()
        default_dir = (getattr(self, "_direccion_inicial", "") or "").strip() or emp_dir
        dialog = tk.Toplevel(self.root)
        dialog.title("Origen del Recorrido")
        dialog.configure(bg=TK_CARD)
        dialog.transient(self.root)
        dialog.grab_set()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        dw, dh = 450, 300
        dialog.geometry(f"{dw}x{dh}+{(sw - dw) // 2}+{(sh - dh) // 2}")
        main = ttk.Frame(dialog, style="Card.TFrame")
        main.pack(fill="both", expand=True, padx=8, pady=8)
        ttk.Label(main, text="Seleccione el origen del recorrido",
                  style="CardTitle.TLabel", font=("Cinzel", 10, "bold")).pack(pady=(4, 6))

        origen_var = tk.StringVar(value="empleado")
        tk.Radiobutton(main, text="Dirección inicial: " + (default_dir or "(sin registrar)"),
                       variable=origen_var, value="empleado", bg=TK_CARD, fg=TK_TEXT,
                       selectcolor=TK_GOLD, activebackground=TK_CARD,
                       activeforeground=TK_GOLD, font=FONT_BODY, anchor="w",
                       justify="left").pack(anchor="w", padx=10, pady=2, fill="x")
        tk.Radiobutton(main, text="Otra dirección:",
                       variable=origen_var, value="manual", bg=TK_CARD, fg=TK_TEXT,
                       selectcolor=TK_GOLD, activebackground=TK_CARD,
                       activeforeground=TK_GOLD, font=FONT_BODY).pack(anchor="w", padx=10)
        manual_entry = tk.Entry(main, bg=TK_INPUT, fg=TK_TEXT, insertbackground=TK_GOLD,
                                font=FONT_BODY, relief="flat", bd=4)
        manual_entry.pack(fill="x", padx=10, ipady=2, pady=(0, 6))
        ttk.Label(main, text=f"{len(records)} registro(s) con coordenadas.",
                  style="FieldLabel.TLabel", font=("EB Garamond", 9)).pack(anchor="w", padx=10)

        def _iniciar():
            origen = default_dir if origen_var.get() == "empleado" else manual_entry.get().strip()
            if not origen:
                messagebox.showwarning("Sin origen", "Indique el origen del recorrido.")
                return
            dialog.destroy()
            self._generar_recorrido(records, origen)

        btn_f = ttk.Frame(main, style="Card.TFrame")
        btn_f.pack(pady=6)
        ttk.Button(btn_f, text="INICIAR RECORRIDO", style="Gold.TButton",
                   command=_iniciar).pack(side="left", padx=6)
        ttk.Button(btn_f, text="CANCELAR", style="Dim.TButton",
                   command=dialog.destroy).pack(side="left", padx=6)

    def _generar_recorrido(self, records, origen_dir):
        base = os.path.dirname(os.path.abspath(__file__))
        olat, olng = geocode(origen_dir)
        if olat is None:
            messagebox.showwarning("Sin geocodificar",
                                   "No se pudo geocodificar el origen (revise conexión).")
            return
        destinos = []
        for rec in records:
            lat = rec.get("LATITUD") or rec.get("latitud")
            lng = rec.get("LONGITUD") or rec.get("longitud")
            direccion = rec.get("DIRECENVIO") or rec.get("direcenvio") or ""
            if not lat or not lng:
                if not direccion:
                    continue
                lat, lng = geocode(direccion)
            if not lat or not lng:
                continue
            try:
                lat, lng = float(lat), float(lng)
            except (TypeError, ValueError):
                continue
            destinos.append({
                "nombre": (f"{rec.get('NOMBRE', '')} {rec.get('APELLIDO', '')}"
                           ).strip() or rec.get("EMAIL", ""),
                "direccion": _descifrar_campo(direccion),
                "email": rec.get("EMAIL") or rec.get("email") or "",
                "cel": rec.get("WHATSAPP") or rec.get("whatsapp") or "",
                "lat": lat, "lng": lng,
            })
        if not destinos:
            messagebox.showwarning("Sin destinos",
                                   "Ningún registro pudo geocodificarse.")
            return

        datos = _datos_seguridad_empleado(
            self.auth_email,
            nombre=f"{self.auth_nombre} {self.auth_apellido}".strip(),
            rol=self.selected_role)
        prom_nombre = f"{self.auth_nombre} {self.auth_apellido}".strip() or "Sin nombre"
        slug = re.sub(r"[^A-Za-z0-9]+", "_", prom_nombre).strip("_")
        ficha_name = f"ficha_policial_{slug}.txt"
        ficha_rel = os.path.join("reportes", ficha_name).replace("\\", "/")
        ficha_path = os.path.join(base, ficha_rel)
        _generar_ficha_policial(prom_nombre, self.selected_role, datos, ficha_path)

        origen = {"lat": olat, "lng": olng, "dir": origen_dir}
        seg = {"dni": datos.get("dni", ""), "zona_asignada": datos.get("zona_asignada", ""),
               "fotoworker": datos.get("fotoworker", ""), "audioworker": datos.get("audioworker", "")}
        contacto = {
            "ADMIN_WHAPP": datos.get("workerwhapp", ""),
            "TEL_FAMILIAR": datos.get("workerwhapp", ""),
            "TEL_PROMOTOR": datos.get("workerwhapp", ""),
            "POLICIA": datos.get("numero_policia", "101"),
            "WORKER_MAIL": self.auth_email or datos.get("worker_mail", ""),
            "EMAIL_FAMILIAR": datos.get("email_familiar", "rol@gmail.com"),
            "EMAIL_EMPRESA": datos.get("email_empresa", "rol@gmail.com"),
            "DRIVE_MAIL": datos.get("drive_mail", ""),
            "DRIVE_TOKEN": datos.get("drive_token", ""),
        }
        ok, html = _render_html_mapa(origen, destinos, seg, contacto,
                                     prom_nombre, self.selected_role, ficha_rel)
        if not ok:
            messagebox.showerror("Error", html)
            return
        html_path = os.path.join(base, "recorrido.html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)

        try:
            handler = functools.partial(_RecorridoHTTPHandler, directory=base)
            for port in range(8000, 8030):
                try:
                    httpd = ThreadingHTTPServer(("0.0.0.0", port), handler)
                    break
                except OSError:
                    continue
            else:
                messagebox.showerror("Error", "No hay puerto libre para mostrar el mapa.")
                return
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo abrir el mapa:\n{e}")
            return

        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        webbrowser.open(f"http://127.0.0.1:{port}/recorrido.html")

        worker_mail = (contacto or {}).get("WORKER_MAIL", "") or ""
        aviso = (f"Mapa generado con {len(destinos)} destino(s).\n"
                 f"Ficha policial: {ficha_rel}\n\n"
                 f"Mapa en: http://127.0.0.1:{port}/recorrido.html")
        try:
            ip_local = socket.gethostbyname(socket.gethostname())
        except Exception:
            ip_local = ""
        if ip_local:
            aviso += f"\nDesde el celular (misma red WiFi):\nhttp://{ip_local}:{port}/recorrido.html"

        aviso += f"\n\n🌐 URL pública (ngrok):\n{URL_PUBLICA_APP}/movil.html"
        if worker_mail:
            asunto = "🌐 Tu app de recorrido está lista"
            cuerpo = (f"<b>Tu app de recorrido está lista.</b><br><br>"
                      f"Desde tu celular abrí:<br><br>"
                      f"<b>{URL_PUBLICA_APP}/movil.html</b><br><br>"
                      f"Ingresá con tu rol, nombre, email y contraseña. Ahí podés "
                      f"consultar las bases, elegir tus destinos y armar tu recorrido.")
            try:
                email_ok, _ = _enviar_email_evidencia(worker_mail, asunto, cuerpo, [])
            except Exception:
                email_ok = False
            if email_ok:
                aviso += f"\n✅ Enlace enviado al correo del promotor ({worker_mail})."
            else:
                aviso += "\n⚠ No se pudo enviar el correo; pasá el enlace manualmente."
        messagebox.showinfo("Recorrido", aviso)

    def _auth_desde_menu(self):
        rol = self._role_var.get()
        if not rol:
            messagebox.showwarning("Sin rol", "Debe seleccionar un rol.")
            return
        self.selected_role = rol
        if self._pedir_credenciales():
            display = ROLE_DISPLAY.get(rol, rol.upper())
            self._auth_label.config(
                text=f"Autenticado: {self.auth_nombre} {self.auth_apellido} ({self.auth_email}) — {display}",
                foreground=TK_SUCCESS_TEXT)
            self._post_auth_frame.pack(fill="both", expand=True, pady=(10, 0))

    def _cambiar_rol(self):
        new_rol = self._role_var.get()
        if not new_rol:
            messagebox.showwarning("Sin rol", "Debe seleccionar un rol.")
            return
        old_role = self.selected_role
        self.selected_role = new_rol
        if not self._pedir_credenciales():
            self.selected_role = old_role if old_role else new_rol
            return
        if hasattr(self, '_role_var'):
            self._role_var.set(self.selected_role)
        # Limpiar estado guardado para que REGRESAR no restaure filtros viejos
        if hasattr(self, '_saved_state'):
            del self._saved_state
        # Desmarcar todas las bases de datos (el nuevo rol debe elegirlas)
        if hasattr(self, '_db_vars'):
            for var in self._db_vars.values():
                var.set(False)
        role_disp = ROLE_DISPLAY.get(new_rol, new_rol.upper())
        self._auth_label.config(
            text=f"Autenticado: {self.auth_nombre} {self.auth_apellido} ({self.auth_email}) — {role_disp}",
            foreground=TK_SUCCESS_TEXT)
        self._actualizar_filtros()

    def _build_primary_order_ui(self, parent, primary_fields: list[str]):
        """Guarda los campos de las bases primarias (staging.db, final.db,
        clientes.db) disponibles para ordenar. El ORDEN NO se pide con
        desplegables ni con ningún otro control: se pide con un prompt de
        texto plano (askstring) justo antes de mostrar los registros, con la
        frase «Ingrese la secuencia de campos...». La secuencia tipiada (ej.
        "cp, dni, nombre...") es el orden de clasificación y, a la vez, el
        orden de las columnas del resultado (primera columna = primer campo).
        """
        if not primary_fields:
            return
        self._primary_order_fields = list(primary_fields)

    def _primary_order_active(self) -> list[str]:
        """Campos de orden elegidos en la secuencia tipiada en el prompt
        (separados por coma y espacio, ej. "cp, dni, nombre").

        La coincidencia no distingue mayúsculas ni espacios, así la usuaria
        puede tipear "cp, DNI, nombre" o "cp,dni,nombre"; se devuelven los
        nombres canónicos en el orden tipiado.
        """
        raw = getattr(self, '_primary_order_text', "") or ""
        if not raw.strip():
            return []
        available = {fn.upper(): fn for fn in self._primary_order_fields}
        result = []
        for part in raw.split(","):
            canonical = available.get(part.strip().upper())
            if canonical and canonical not in result:
                result.append(canonical)
        return result

    def _actualizar_filtros(self):
        for w in self._filt_inner.winfo_children():
            w.destroy()
        self._filter_widgets.clear()

        selected_dbs = [
            k for k, v in self._db_vars.items() if v.get()
        ]
        if not selected_dbs:
            return

        sel_role = self.selected_role or self._role_var.get()
        roles = {sel_role} if sel_role else set()
        if not roles:
            return

        EXCLUDED_FIELDS = {"PASSWORD_HASH", "PASSWORD_SALT", "FECHA", "ORIGEN_DB"}

        # DATE H2 heading
        now_dt = datetime.now()
        mes = MESES_ES[now_dt.month - 1]
        date_str = f"{now_dt.day} {mes} {now_dt.year} {now_dt.hour} {now_dt.minute} {now_dt.second}"
        tk.Label(self._filt_inner, text=f"DATE: {date_str}",
                 bg=TK_CARD, fg=TK_GOLD,
                 font=("Cinzel", 10, "bold")).pack(anchor="w", padx=2, pady=(2, 4))

        visible = set()
        seen_by_group: dict[str, set[str]] = {}
        per_db_visible: dict[str, list[str]] = {}
        for db_key in selected_dbs:
            cfg = DB_CONFIG.get(db_key)
            if not cfg:
                continue
            perm_group = cfg["perm_group"]
            perms = get_permissions().get(perm_group, {})
            conn = get_db_connection(cfg)
            if not conn:
                continue
            table = cfg["table"]
            try:
                real_cols = {r[1] for r in conn.execute(
                    f"PRAGMA table_info({table})").fetchall()}
            except Exception:
                conn.close()
                continue
            conn.close()

            if perm_group not in seen_by_group:
                seen_by_group[perm_group] = set()
            group_seen = seen_by_group[perm_group]

            db_visible = []
            for fn in DB_FIELDS_ORDERED.get(perm_group, []):
                fname = fn[1] if isinstance(fn, tuple) and len(fn) == 2 else fn
                if fname in group_seen or fname in EXCLUDED_FIELDS:
                    continue
                col = perm_field_to_db_col(fname)
                if col not in real_cols:
                    continue
                fp = perms.get(fname, {"read": [], "create": []})
                read_r = fp.get("read", [])
                create_r = fp.get("create", [])
                for r in roles:
                    if r in read_r or r in create_r or "*" in read_r or "*" in create_r:
                        visible.add(fname)
                        group_seen.add(fname)
                        db_visible.append(fname)
                        break
            if db_visible:
                per_db_visible[cfg["display"]] = db_visible

        if not visible:
            tk.Label(self._filt_inner,
                     text="No hay campos visibles para el rol seleccionado.",
                     bg=TK_CARD, fg=TK_TEXT_DIM, font=FONT_SMALL).pack(
                         padx=4, pady=6)
            self._visible_filter_fields = []
            return

        self._visible_filter_fields = list(visible)

        outer = ttk.Frame(self._filt_inner, style="Card.TFrame")
        outer.pack(fill="x")
        can = tk.Canvas(outer, bg=TK_CARD, highlightthickness=0, height=360)
        scroll = ttk.Scrollbar(outer, orient="vertical", command=can.yview)
        inner_f = ttk.Frame(can, style="Card.TFrame")

        def _update_scrollregion(event=None):
            can.configure(scrollregion=can.bbox("all"))
            bbox = can.bbox("all")
            if bbox and bbox[3] <= can.winfo_height():
                scroll.pack_forget()
            else:
                scroll.pack(side="right", fill="y")

        inner_f.bind("<Configure>", _update_scrollregion)
        can.create_window((0, 0), window=inner_f, anchor="nw")
        can.configure(yscrollcommand=scroll.set)
        def _on_mw(e):
            can.yview_scroll(int(-1*(e.delta/120)), "units")
        def _on_mw_linux_up(e):
            can.yview_scroll(-3, "units")
        def _on_mw_linux_dn(e):
            can.yview_scroll(3, "units")
        inner_f.bind("<Enter>", lambda e: (
            inner_f.bind_all("<MouseWheel>", _on_mw),
            inner_f.bind_all("<Button-4>", _on_mw_linux_up),
            inner_f.bind_all("<Button-5>", _on_mw_linux_dn),
        ))
        inner_f.bind("<Leave>", lambda e: (
            inner_f.unbind_all("<MouseWheel>"),
            inner_f.unbind_all("<Button-4>"),
            inner_f.unbind_all("<Button-5>"),
        ))
        can.pack(side="left", fill="x", expand=True)

        # ─── ORDEN DE CAMPOS (PRIMARIAS): sorting + column order ──
        primary_selected_here = [dk for dk in PRIMARY_DBS if dk in selected_dbs]
        primary_display_set = {DB_CONFIG[dk]["display"] for dk in PRIMARY_DBS
                               if dk in primary_selected_here}
        if primary_selected_here:
            primary_order_fields = []
            seen_order = set()
            for disp, dbf in per_db_visible.items():
                if disp in primary_display_set:
                    for fnm in dbf:
                        if fnm not in seen_order:
                            seen_order.add(fnm)
                            primary_order_fields.append(fnm)
            if primary_order_fields:
                self._build_primary_order_ui(inner_f, primary_order_fields)

        # ─── Group and display fields by DB group ────────────────
        secondary_selected_here = [dk for dk in SECONDARY_DBS if dk in selected_dbs]

        PRIMARY_DISPLAYS = {DB_CONFIG[dk]["display"] for dk in PRIMARY_DBS}
        SECONDARY_DISPLAYS = {DB_CONFIG[dk]["display"] for dk in SECONDARY_DBS}

        shown_primary = False
        for db_display, db_fields in per_db_visible.items():
            is_primary = db_display in PRIMARY_DISPLAYS
            is_secondary = db_display in SECONDARY_DISPLAYS

            if is_primary and primary_selected_here:
                if not shown_primary:
                    shown_primary = True
                    heading = " · ".join(
                        DB_CONFIG[dk]["display"] for dk in primary_selected_here)
                    ttk.Label(inner_f, text=f"─ {heading} ─",
                              style="FieldLabel.TLabel",
                              background=TK_CARD,
                              font=("EB Garamond", 9, "bold")).pack(
                        anchor="w", padx=2, pady=(4, 0))
                    for fname in db_fields:
                        row_f = tk.Frame(inner_f, bg=TK_CARD)
                        row_f.pack(fill="x", padx=2, pady=1)
                        var = tk.BooleanVar(value=False)
                        cb = tk.Checkbutton(row_f, variable=var, bg=TK_CARD, fg=TK_BLACK,
                                            selectcolor=TK_GOLD, activebackground=TK_CARD,
                                            activeforeground=TK_BLACK, font=CHECK_FONT)
                        cb.pack(side="left")
                        lbl = tk.Label(row_f, text=fname, bg=TK_CARD, fg=TK_GOLD,
                                       font=FONT_LABEL, width=18, anchor="w")
                        lbl.pack(side="left", padx=(0, 4))
                        entry = tk.Entry(row_f, bg=TK_INPUT, fg=TK_TEXT,
                                         insertbackground=TK_GOLD,
                                         font=FONT_BODY, relief="flat", bd=3)
                        entry.pack(side="left", fill="x", expand=True, ipady=1)
                        self._filter_widgets[fname] = (var, entry)
                continue

            if is_secondary:
                ttk.Label(inner_f, text=f"─ {db_display} ─",
                          style="FieldLabel.TLabel",
                          background=TK_CARD,
                          font=("EB Garamond", 9, "bold")).pack(
                    anchor="w", padx=2, pady=(4, 0))
                for fname in db_fields:
                    row_f = tk.Frame(inner_f, bg=TK_CARD)
                    row_f.pack(fill="x", padx=2, pady=1)
                    var = tk.BooleanVar(value=False)
                    cb = tk.Checkbutton(row_f, variable=var, bg=TK_CARD, fg=TK_BLACK,
                                        selectcolor=TK_GOLD, activebackground=TK_CARD,
                                        activeforeground=TK_BLACK, font=CHECK_FONT)
                    cb.pack(side="left")
                    lbl = tk.Label(row_f, text=fname, bg=TK_CARD, fg=TK_GOLD,
                                   font=FONT_LABEL, width=18, anchor="w")
                    lbl.pack(side="left", padx=(0, 4))
                    entry = tk.Entry(row_f, bg=TK_INPUT, fg=TK_TEXT,
                                     insertbackground=TK_GOLD,
                                     font=FONT_BODY, relief="flat", bd=3)
                    entry.pack(side="left", fill="x", expand=True, ipady=1)
                    self._filter_widgets[fname] = (var, entry)

    def _verificar_password(self, email: str, password: str,
                             rol_buscado: str = "") -> tuple[bool, str, str, str]:
        cache = getattr(self, '_pwd_cache', {})
        if email in cache and cache[email]["password"] == password:
            c = cache[email]
            if not rol_buscado or c["rol"] == rol_buscado:
                return True, c["nombre"], c["apellido"], c["rol"]
        for db_name, table in (("empleados.db", "empleados"),
                                ("staging.db", "clientes"),
                                ("final.db", "clientes")):
            path = os.path.join(os.path.dirname(__file__), db_name)
            if not os.path.exists(path):
                continue
            try:
                conn = sqlite3.connect(path)
                conn.row_factory = sqlite3.Row
                # Filter by role if empleados table (multiple rows same worker_mail)
                if db_name == "empleados.db" and rol_buscado:
                    intentos = [
                        ("worker_mail = ? AND rol = ?", (email, rol_buscado)),
                    ]
                    if rol_buscado == ROLE_ADMIN:
                        intentos.append(("rol = ?", (ROLE_ADMIN,)))
                    intentos.append(("worker_mail = ?", (email,)))
                    rows = []
                    for where, args in intentos:
                        cur = conn.execute(
                            f"SELECT * FROM {table} WHERE {where} LIMIT 1", args)
                        row = cur.fetchone()
                        if row:
                            rows.append(row)
                    row = rows[0] if rows else None
                else:
                    row = conn.execute(
                        f"SELECT * FROM {table} WHERE worker_mail = ?", (email,)
                    ).fetchone()
                conn.close()
                if row:
                    stored_hash = row["password_hash"]
                    salt = row["password_salt"]
                    computed = hashlib.pbkdf2_hmac(
                        "sha256",
                        password.encode("utf-8"),
                        salt.encode("utf-8"),
                        100_000,
                    ).hex()
                    self._auth_debug = (
                        f"db={db_name} "
                        f"stored={stored_hash[:12]}... "
                        f"computed={computed[:12]}... "
                        f"match={'ok' if computed == stored_hash else 'NO'}"
                    )
                    if computed == stored_hash:
                        nombre = row["usuario_db"] if "usuario_db" in row.keys() else (row["nombre"] if "nombre" in row.keys() else (row["name"] if "name" in row.keys() else ""))
                        apellido = "" if "usuario_db" in row.keys() else (row["apellido"] if "apellido" in row.keys() else "")
                        rol = row["rol"] if "rol" in row.keys() else ""
                        return True, nombre, apellido, rol
            except Exception as e:
                self._auth_debug = f"EXCEPTION in {db_name}: {e}"
                continue
        return False, "", "", ""

    def _check_email_exists(self, email: str) -> str:
        found = []
        for db_name, table in (("empleados.db", "empleados"),
                                ("staging.db", "clientes"),
                                ("final.db", "clientes")):
            path = os.path.join(os.path.dirname(__file__), db_name)
            if not os.path.exists(path):
                continue
            try:
                conn = sqlite3.connect(path)
                where_col = "worker_mail" if db_name == "empleados.db" else "email"
                row = conn.execute(
                    f"SELECT 1 FROM {table} WHERE {where_col}=?", (email,)
                ).fetchone()
                conn.close()
                if row:
                    found.append(db_name)
            except Exception:
                continue
        return "+".join(found) if found else "ninguna"

    def _pedir_credenciales(self) -> bool:
        dialog = tk.Toplevel(self.root)
        dialog.title("Autenticación")
        dialog.configure(bg=TK_CARD)
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - 380) // 2
        y = (sh - 320) // 2
        dialog.geometry(f"420x400+{x}+{y}")

        f = ttk.Frame(dialog, style="Card.TFrame")
        f.pack(fill="both", expand=True, padx=15, pady=15)

        role_display = ROLE_DISPLAY.get(self.selected_role, self.selected_role.upper()) if self.selected_role else ""
        ttk.Label(f, text=f"Autenticación — {role_display}",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).pack(pady=(0, 5))
        ttk.Label(f, text="Ingrese sus credenciales para acceder",
                  style="CardSubtitle.TLabel").pack(pady=(0, 8))

        ttk.Label(f, text="NOMBRE + APELLIDO", style="FieldLabel.TLabel").pack(anchor="w")
        entry_name = tk.Entry(f, bg=TK_INPUT, fg=TK_TEXT,
                              insertbackground=TK_GOLD,
                              font=FONT_BODY, relief="flat", bd=5)
        entry_name.pack(fill="x", pady=(2, 6), ipady=2)

        ttk.Label(f, text="EMAIL", style="FieldLabel.TLabel").pack(anchor="w")
        entry_email = tk.Entry(f, bg=TK_INPUT, fg=TK_TEXT,
                               insertbackground=TK_GOLD,
                               font=FONT_BODY, relief="flat", bd=5)
        entry_email.pack(fill="x", pady=(2, 6), ipady=2)

        ttk.Label(f, text="CONTRASEÑA", style="FieldLabel.TLabel").pack(anchor="w")
        entry_pass = tk.Entry(f, show="•", bg=TK_INPUT, fg=TK_TEXT,
                              insertbackground=TK_GOLD,
                              font=FONT_BODY, relief="flat", bd=5)
        entry_pass.pack(fill="x", pady=(2, 2), ipady=2)

        olvido = ttk.Label(f, text="¿Olvidó su contraseña?",
                           style="Link.TLabel", cursor="hand2",
                           font=("EB Garamond", 9, "underline"))
        olvido.pack(anchor="e", pady=(0, 4))
        olvido.bind("<Button-1>", lambda e: self._mostrar_recuperacion_consulta(
            entry_email, dialog, resultado))

        err_label = ttk.Label(f, text="", foreground=TK_ERROR_TEXT,
                               background=TK_CARD, font=FONT_SMALL)
        err_label.pack()

        resultado = [False]

        def _ok():
            email_val = entry_email.get().strip().lower()
            pass_val = entry_pass.get()
            name_val = entry_name.get().strip()
            if not email_val or not pass_val or not name_val:
                err_label.config(text="Complete todos los campos")
                return
            cache_debug = "✓" if (hasattr(self, '_pwd_cache') and email_val in self._pwd_cache) else "✗"
            ok, nombre, apellido, rol = self._verificar_password(email_val, pass_val, self.selected_role)
            if not ok:
                db_exists = self._check_email_exists(email_val)
                debug = getattr(self, '_auth_debug', '?')
                err_label.config(
                    text=f"Email o contraseña inválidos\n(caché={cache_debug}, db={db_exists})\n{debug}")
                return
            db_full = f"{nombre} {apellido}".strip().lower()
            if name_val.lower() != db_full and name_val.lower() not in db_full and db_full not in name_val.lower():
                err_label.config(text="Nombre y apellido no coinciden con los registrados.")
                return
            if rol != self.selected_role and rol != "admin":
                err_label.config(
                    text="Credenciales no válidas para el rol seleccionado.")
                return
            self.auth_email = email_val
            self.auth_nombre = nombre
            self.auth_apellido = apellido
            resultado[0] = True
            dialog.destroy()

        btn_f = ttk.Frame(f, style="Card.TFrame")
        btn_f.pack(pady=10)
        ttk.Button(btn_f, text="ACEPTAR", style="Gold.TButton",
                   command=_ok).pack(side="left", padx=4)
        ttk.Button(btn_f, text="CANCELAR", style="Dim.TButton",
                   command=dialog.destroy).pack(side="left", padx=4)

        entry_email.focus()
        self.root.wait_window(dialog)
        return resultado[0]

    def _mostrar_recuperacion_consulta(self, entry_email_parent=None,
                                       auth_dialog=None, auth_resultado=None):
        import secrets
        from datetime import datetime, timedelta

        dialog = tk.Toplevel(self.root)
        dialog.title("Recuperar contraseña")
        dialog.configure(bg=TK_CARD)
        dialog.geometry("420x300")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - 420) // 2
        y = (sh - 300) // 2
        dialog.geometry(f"420x300+{x}+{y}")

        f = ttk.Frame(dialog, style="Card.TFrame")
        f.pack(fill="both", expand=True, padx=15, pady=15)

        ttk.Label(f, text="Recuperar Contraseña",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).pack()
        ttk.Label(f, text="Ingrese su email para recibir un código",
                  style="CardSubtitle.TLabel").pack(pady=(4, 12))

        ttk.Label(f, text="EMAIL", style="FieldLabel.TLabel").pack(anchor="w")
        rec_email = tk.Entry(f, bg=TK_INPUT, fg=TK_TEXT,
                              insertbackground=TK_GOLD,
                              font=FONT_BODY, relief="flat", bd=5)
        rec_email.pack(fill="x", pady=(2, 8), ipady=2)
        if entry_email_parent:
            rec_email.insert(0, entry_email_parent.get().strip())

        err_label = ttk.Label(f, text="", foreground=TK_ERROR_TEXT,
                              background=TK_CARD, font=FONT_SMALL, wraplength=380)
        err_label.pack(pady=(4, 0))

        sec_frame = ttk.Frame(f, style="Card.TFrame")
        self._recovery_token_global = None

        def _enviar():
            email_val = rec_email.get().strip().lower()
            if not email_val:
                err_label.config(text="Ingrese su email")
                return
            conn = _con_empleados()
            existe = conn.execute(
                "SELECT 1 FROM empleados WHERE worker_mail=?", (email_val,)
            ).fetchone()
            conn.close()
            if not existe:
                err_label.config(text="Email no registrado")
                return
            token = secrets.token_urlsafe(8)
            expira = (datetime.now() + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")
            conn = _con_empleados()
            conn.execute(
                "INSERT INTO verif_tokens (email,token,tipo,expira) VALUES (?,?,'recuperacion',?)",
                (email_val, token, expira),
            )
            conn.commit()
            conn.close()

            self._recovery_email = email_val
            self._recovery_token_global = token

            enviado = self._enviar_email_simple(email_val, "Recuperación de contraseña", token)
            if enviado:
                err_label.config(text=f"Código enviado a {email_val}",
                                foreground=TK_GOLD)
            else:
                err_label.config(
                    text=f"SMTP no disponible. Use este código: {token}",
                    foreground=TK_GOLD)

            dialog.geometry("480x480")
            sec_frame.pack(fill="x", pady=(8, 0), padx=5)
            for w in sec_frame.winfo_children():
                w.destroy()
            ttk.Label(sec_frame, text="CÓDIGO RECIBIDO",
                      style="FieldLabel.TLabel", background=TK_CARD).pack(anchor="w")
            r_token = tk.Entry(sec_frame, bg=TK_INPUT, fg=TK_TEXT,
                               insertbackground=TK_GOLD,
                               font=FONT_BODY, relief="flat", bd=5)
            r_token.pack(fill="x", ipady=2)

            ttk.Label(sec_frame, text="NUEVA CONTRASEÑA",
                      style="FieldLabel.TLabel", background=TK_CARD).pack(anchor="w")
            rec_pass = tk.Entry(sec_frame, show="•", bg=TK_INPUT, fg=TK_TEXT,
                                insertbackground=TK_GOLD,
                                font=FONT_BODY, relief="flat", bd=5)
            rec_pass.pack(fill="x", pady=(2, 4), ipady=2)

            def _restablecer():
                code = r_token.get().strip()
                new_pass = rec_pass.get()
                if not code or not new_pass:
                    err_label.config(text="Complete todos los campos")
                    return
                if len(new_pass) < 6:
                    err_label.config(text="Mínimo 6 caracteres")
                    return
                try:
                    salt = secrets.token_hex(16)
                    pwd_hash = hashlib.pbkdf2_hmac(
                        "sha256", new_pass.encode("utf-8"), salt.encode("utf-8"), 100_000
                    ).hex()
                    db_dir = os.path.dirname(__file__)
                    # Verify token first
                    conn_v = _con_empleados()
                    token_row = conn_v.execute(
                        "SELECT * FROM verif_tokens WHERE email=? AND token=? "
                        "AND tipo='recuperacion' AND usado=0 AND expira>?",
                        (email_val, code, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                    ).fetchone()
                    if not token_row:
                        conn_v.close()
                        err_label.config(text="Código inválido o expirado")
                        return
                    conn_v.close()
                    # Update password in all DBs where user exists
                    updated = False
                    for db_name, table in (
                        ("empleados.db", "empleados"),
                        ("staging.db", "clientes"),
                        ("final.db", "clientes"),
                    ):
                        path = os.path.join(db_dir, db_name)
                        if not os.path.exists(path):
                            continue
                        c = sqlite3.connect(path)
                        # Use DELETE mode to force checkpoint any existing WAL
                        c.execute("PRAGMA journal_mode=DELETE").fetchall()
                        where_col = "worker_mail" if db_name == "empleados.db" else "email"
                        exists = c.execute(
                            f"SELECT 1 FROM {table} WHERE {where_col}=?", (email_val,)
                        ).fetchone()
                        if exists:
                            c.execute(
                                f"UPDATE {table} SET password_hash=?,password_salt=? WHERE {where_col}=?",
                                (pwd_hash, salt, email_val))
                            c.row_factory = sqlite3.Row
                            check = c.execute(
                                f"SELECT password_hash FROM {table} WHERE {where_col}=?",
                                (email_val,)).fetchone()
                            if not check or check["password_hash"] != pwd_hash:
                                c.close()
                                err_label.config(
                                    text=f"Error de verificación en {db_name}/{table}",
                                    foreground=TK_ERROR_TEXT)
                                return
                            updated = True
                        c.commit()
                        # Force checkpoint so main file is up-to-date
                        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                        c.close()
                    if not updated:
                        err_label.config(text="Email no encontrado en ninguna BD")
                        return

                    # Mark token used
                    empleados_path = os.path.join(db_dir, "empleados.db")
                    c2 = sqlite3.connect(empleados_path)
                    c2.execute("PRAGMA journal_mode=DELETE").fetchall()
                    c2.execute("UPDATE verif_tokens SET usado=1 WHERE token=?", (code,))
                    c2.commit()
                    c2.close()

                    # Verify password was saved correctly with a fresh connection
                    fresh = sqlite3.connect(empleados_path)
                    fresh.execute("PRAGMA journal_mode=DELETE").fetchall()
                    fresh.row_factory = sqlite3.Row
                    fresh_row = fresh.execute(
                        "SELECT password_hash,password_salt FROM empleados WHERE worker_mail=?",
                        (email_val,)
                    ).fetchone()
                    fresh.close()
                    if not fresh_row:
                        err_label.config(
                            text=f"No encontrado en {empleados_path}",
                            foreground=TK_ERROR_TEXT)
                        return
                    stored = fresh_row["password_hash"]
                    if stored != pwd_hash:
                        err_label.config(
                            text=f"Hash difiere en {empleados_path}: "
                                 f"esp={pwd_hash[:12]}... "
                                 f"alm={stored[:12]}...",
                            foreground=TK_ERROR_TEXT)
                        return

                    err_label.config(text="Contraseña actualizada correctamente.",
                                    foreground=TK_SUCCESS_TEXT)
                    conn2 = _con_empleados()
                    conn2.row_factory = sqlite3.Row
                    user_row = conn2.execute(
                        "SELECT usuario_db FROM empleados WHERE worker_mail=?",
                        (email_val,)).fetchone()
                    conn2.close()
                    nombre = user_row["usuario_db"] if user_row else email_val
                    apellido = ""
                    self.auth_email = email_val
                    self.auth_nombre = nombre
                    self.auth_apellido = apellido
                    # Fetch actual role from DB for cache
                    conn3 = _con_empleados()
                    conn3.row_factory = sqlite3.Row
                    role_row = conn3.execute(
                        "SELECT rol FROM empleados WHERE worker_mail=?", (email_val,)
                    ).fetchone()
                    conn3.close()
                    user_rol = role_row["rol"] if role_row else ""
                    if not hasattr(self, '_pwd_cache'):
                        self._pwd_cache = {}
                    self._pwd_cache[email_val] = {
                        "password": new_pass, "nombre": nombre,
                        "apellido": apellido, "rol": user_rol,
                    }
                    err_label.config(text="✓ Contraseña actualizada. Cierre esta ventana.",
                                    foreground=TK_SUCCESS_TEXT)
                    if auth_resultado is not None:
                        auth_resultado[0] = True
                    if auth_dialog is not None:
                        auth_dialog.destroy()
                except Exception as e:
                    err_label.config(
                        text=f"Error al guardar: {e}",
                        foreground=TK_ERROR_TEXT)

            ttk.Button(sec_frame, text="RESTABLECER", style="Gold.TButton",
                       command=_restablecer).pack(pady=4)
            ttk.Button(sec_frame, text="CERRAR", style="Dim.TButton",
                       command=dialog.destroy).pack(pady=(0, 4))

        btn_f = ttk.Frame(f, style="Card.TFrame")
        btn_f.pack(pady=10)
        ttk.Button(btn_f, text="ENVIAR CÓDIGO", style="Gold.TButton",
                   command=_enviar).pack(side="left", padx=4)
        ttk.Button(btn_f, text="CANCELAR", style="Dim.TButton",
                   command=dialog.destroy).pack(side="left", padx=4)

        rec_email.focus()
        self.root.wait_window(dialog)

    def _enviar_email_simple(self, destinatario: str, asunto: str, token: str) -> bool:
        host = os.getenv("SMTP_HOST") or os.getenv("AUTH_SMTP_HOST", "smtp.gmail.com")
        port = int(os.getenv("SMTP_PORT") or os.getenv("AUTH_SMTP_PORT", "587"))
        user = os.getenv("SMTP_USER") or os.getenv("AUTH_GMAIL_USER")
        pwd = os.getenv("SMTP_PASSWORD") or os.getenv("AUTH_GMAIL_PASSWORD")
        from_addr = os.getenv("EMAIL_FROM", user)
        if not user or not pwd:
            return False
        cuerpo = f"""
        <html><body style="font-family:Arial;padding:20px;">
        <h2>Recuperación de contraseña</h2>
        <p>Tu código de recuperación:</p>
        <p style="font-size:1.5em;font-weight:bold;text-align:center;
                  padding:15px;background:#162618;color:#d4af37;">{token}</p>
        <p>Ingresa este código en la aplicación.</p>
        <p style="color:#888;">Expira en 1 hora.</p>
        </body></html>
        """
        try:
            msg = MIMEText(cuerpo, "html")
            msg["Subject"] = asunto
            msg["From"] = from_addr
            msg["To"] = destinatario
            with smtplib.SMTP(host, port, timeout=10) as server:
                server.starttls()
                server.login(user, pwd)
                server.send_message(msg)
            return True
        except Exception:
            try:
                msg = MIMEText(cuerpo, "html")
                msg["Subject"] = asunto
                msg["From"] = from_addr
                msg["To"] = destinatario
                with smtplib.SMTP_SSL(host, port, timeout=10) as server:
                    server.login(user, pwd)
                    server.send_message(msg)
                return True
            except Exception:
                return False

    TRACKING_FIELDS = {"CLIENTE_ID", "DATE", "ORIGEN_DB", "USUARIO",
                       "USUARIO_DB", "ROL", "FUENTE"}

    def _calcular_permisos_campos(self):
        self._field_perms.clear()
        # Tracking fields always have CREATE for all roles
        for tf in self.TRACKING_FIELDS:
            self._field_perms[tf] = "CREATE"
        for db_key in getattr(self, 'selected_dbs', [self.selected_db]):
            cfg = DB_CONFIG.get(db_key)
            if not cfg:
                continue
            perm_group = cfg["perm_group"]
            perms = get_permissions().get(perm_group, {})
            roles = {self.selected_role} if self.selected_role else set()
            for field_name, fp in perms.items():
                if field_name in ("PASSWORD_HASH", "PASSWORD_SALT"):
                    continue
                read_r = fp.get("read", [])
                create_r = fp.get("create", [])
                perm = "NONE"
                for r in roles:
                    if r in create_r or "*" in create_r:
                        perm = "CREATE"
                        break
                    if r in read_r or "*" in read_r:
                        perm = "READ"
                cur = self._field_perms.get(field_name, "NONE")
                if perm == "CREATE" or (perm == "READ" and cur == "NONE"):
                    self._field_perms[field_name] = perm

    def _get_visible_secondary_fields(self) -> list[str]:
        roles = {self.selected_role} if self.selected_role else set()
        if not roles:
            return []
        visible = []
        seen = set()
        for db_key in SECONDARY_DBS:
            cfg = DB_CONFIG.get(db_key)
            if not cfg or not cfg.get("db_file"):
                continue
            fpath = os.path.join(os.path.dirname(__file__), cfg["db_file"])
            if not os.path.exists(fpath):
                continue
            perm_group = cfg["perm_group"]
            perms = get_permissions().get(perm_group, {})
            conn = get_db_connection(cfg)
            if not conn:
                continue
            try:
                real_cols = {r[1] for r in conn.execute(
                    f"PRAGMA table_info({cfg['table']})").fetchall()}
            except Exception:
                conn.close()
                continue
            conn.close()
            for fn in DB_FIELDS_ORDERED.get(perm_group, []):
                fname = fn[1] if isinstance(fn, tuple) and len(fn) == 2 else fn
                if fname in seen or fname in ("PASSWORD_HASH", "PASSWORD_SALT"):
                    continue
                if fname in self.TRACKING_FIELDS:
                    continue
                col = perm_field_to_db_col(fname)
                if col not in real_cols:
                    continue
                fp = perms.get(fname, {"read": [], "create": []})
                read_r = fp.get("read", [])
                create_r = fp.get("create", [])
                for r in roles:
                    if r in read_r or r in create_r or "*" in read_r or "*" in create_r:
                        visible.append(fname)
                        seen.add(fname)
                        break
        return visible

    def _agregar_campos_secundarios(self):
        if not self._sec_field_vars:
            return
        selected_fields = [fn for fn, v in self._sec_field_vars.items() if v.get()]
        if not selected_fields:
            messagebox.showinfo("Sin campos",
                                "Seleccione al menos un campo de otras bases.")
            return
        if not self.selected_records:
            return

        roles = {self.selected_role} if self.selected_role else set()
        for db_key in SECONDARY_DBS:
            cfg = DB_CONFIG.get(db_key)
            if not cfg or not cfg.get("db_file"):
                continue
            fpath = os.path.join(os.path.dirname(__file__), cfg["db_file"])
            if not os.path.exists(fpath):
                continue
            conn = get_db_connection(cfg)
            if not conn:
                continue
            try:
                real_cols = {r[1] for r in conn.execute(
                    f"PRAGMA table_info({cfg['table']})").fetchall()}
            except Exception:
                conn.close()
                continue

            # Determine which selected fields belong to this DB
            db_fields = []
            for fn in selected_fields:
                col = perm_field_to_db_col(fn)
                if col not in real_cols:
                    continue
                db_fields.append((fn, col))
            if not db_fields:
                conn.close()
                continue

            if "email" not in real_cols:
                conn.close()
                continue

            # Fetch by email for each selected record
            email_list = []
            for rec in self.selected_records:
                email_val = (rec.get("EMAIL") or "").strip().lower()
                if email_val:
                    email_list.append(email_val)

            if not email_list:
                conn.close()
                continue

            placeholders = ", ".join(["?"] * len(email_list))
            col_names = ", ".join(c for _, c in db_fields)
            try:
                cursor = conn.execute(
                    f"SELECT email, {col_names} FROM {cfg['table']} "
                    f"WHERE LOWER(email) IN ({placeholders})",
                    email_list,
                )
                rows = cursor.fetchall()
                col_index = {i + 1: fn for i, (fn, _) in enumerate(db_fields)}
                email_idx = 0
                conn.close()

                email_data: dict[str, dict] = {}
                for row in rows:
                    row_email = str(row[email_idx]).strip().lower()
                    if row_email not in email_data:
                        email_data[row_email] = {}
                    for i, fn in col_index.items():
                        val = row[i] if i < len(row) else ""
                        if val not in (None, ""):
                            email_data[row_email][fn] = val

                # Merge into selected_records
                for rec in self.selected_records:
                    rec_email = (rec.get("EMAIL") or "").strip().lower()
                    if rec_email in email_data:
                        for fn, val in email_data[rec_email].items():
                            rec[fn] = val
                            if fn not in self._field_perms or self._field_perms[fn] == "NONE":
                                self._field_perms[fn] = "READ"
            except Exception as e:
                conn.close()
                messagebox.showerror("Error",
                                     f"Error al consultar {cfg['display']}: {e}")
                return

        messagebox.showinfo("Campos agregados",
                            "Campos adicionales cargados correctamente.\n"
                            "Haga clic en VER para ver el detalle completo.")
        # Refresh the tkinter2 display
        self._mostrar_tkinter2()

    def _consultar(self):
        if not self.auth_email:
            messagebox.showwarning("Sin autenticar",
                                    "Debe autenticarse antes de consultar.")
            return
        selected_dbs = [
            k for k, v in self._db_vars.items() if v.get()
        ]
        if not selected_dbs:
            messagebox.showwarning("Sin base de datos",
                                    "Debe seleccionar al menos una base de datos.")
            return

        self.selected_dbs = selected_dbs
        # Only primary DBs go through the per-record selection flow
        primary_selected = [db for db in selected_dbs if db in PRIMARY_DBS]
        if not primary_selected:
            messagebox.showwarning("Sin base primaria",
                                    "Debe seleccionar al menos staging.db, final.db o clientes.db.")
            return
        self.selected_db = primary_selected[0]
        self._db_queue = list(primary_selected[1:])
        self.accumulated_records = []
        self._field_selection_mode = False
        self._calcular_permisos_campos()

        # Collect filter values across all selected fields
        filters = {}
        for fname, (var, entry) in self._filter_widgets.items():
            val = entry.get().strip()
            if val:
                filters[fname] = val

        # Antes de mostrar los registros se pide (SIEMPRE en texto plano,
        # sin desplegables ni ningún otro control) la secuencia de campos
        # por los que ordenar staging.db / final.db / clientes.db. Esa
        # secuencia ordena los registros y define el orden de las columnas:
        # la primera columna es el primer campo, la segunda el segundo, etc.
        if getattr(self, '_primary_order_fields', None):
            raw = simpledialog.askstring(
                "ORDENAR BASES DE DATOS",
                "Ingrese la secuencia de campos por los que quiera ordenar "
                "las bases de datos staging.db, final.db y clientes.db:\n\n"
                "(ingrese los campos separados por \", \" y espacio)\n"
                "Ejemplo: cp, dni, nombre...",
                initialvalue=getattr(self, '_primary_order_text', "") or "",
                parent=self.root)
            if raw is not None:
                self._primary_order_text = raw.strip()

        self._active_order_fields = self._primary_order_active()
        self._consultar_db(primary_selected[0], filters)

    def _consultar_db(self, db_key: str, filters: dict):
        cfg = DB_CONFIG.get(db_key)
        if not cfg:
            return
        self.selected_db = db_key
        user_full = f"{self.auth_nombre} {self.auth_apellido}".strip()
        records = fetch_records(cfg, {self.selected_role}, filters, selected_fields=None,
                                user_name=user_full,
                                order_fields=self._active_order_fields or None)
        for rec in records:
            rec["ORIGEN_DB"] = cfg["display"]
        self.current_records = records
        self._merge_secondary_fields(records)
        if not records:
            if self._db_queue:
                self._consultar_db(self._db_queue.pop(0), filters)
            else:
                self._status_label.config(
                    text="No se encontraron registros o no tiene permisos para ver campos.",
                    foreground=TK_ERROR_TEXT)
            return
        db_display = cfg["display"]
        next_db_key = self._db_queue[0] if self._db_queue else None
        next_db_count = 0
        if next_db_key:
            next_cfg = DB_CONFIG.get(next_db_key)
            next_conn = get_db_connection(next_cfg)
            if next_conn:
                try:
                    next_db_count = next_conn.execute(
                        f"SELECT COUNT(*) FROM {next_cfg['table']}"
                    ).fetchone()[0]
                except Exception:
                    pass
                next_conn.close()
        self._mostrar_tkinter1(self.current_records, db_display,
                               remaining_dbs=len(self._db_queue),
                               next_db_key=next_db_key,
                               next_db_count=next_db_count,
                               filters=filters)

    # ===========================================================
    # TKINTER 1 — Visualización de registros con checkboxes
    # ===========================================================
    def _mostrar_tkinter1(self, records: list[dict], db_display: str,
                          remaining_dbs=0, next_db_key=None,
                          next_db_count=0, filters=None):
        self._save_filter_state()
        self._clear_root()
        self.root.title(f"Consulta DB — {db_display}")
        self.root.geometry("800x700")
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - 800) // 2
        y = (sh - 700) // 2
        self.root.geometry(f"800x700+{x}+{y}")

        main = ttk.Frame(self.root, style="TFrame")
        main.pack(fill="both", expand=True, padx=8, pady=8)
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=1)

        card = ttk.Frame(main, style="Card.TFrame")
        card.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        card.grid_rowconfigure(1, weight=1)
        card.grid_columnconfigure(0, weight=1)

        ttk.Label(card, text=f"Registros — {db_display}",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).grid(
            row=0, column=0, pady=(8, 2))
        role_disp = ROLE_DISPLAY.get(self.selected_role, self.selected_role.upper())
        ttk.Label(card, text=f"Usuario: {self.auth_nombre} {self.auth_apellido} — {role_disp}",
                  style="CardSubtitle.TLabel").grid(row=1, column=0, pady=(0, 2))
        now_dt = datetime.now()
        mes = MESES_ES[now_dt.month - 1]
        date_str = f"{now_dt.day} {mes} {now_dt.year} {now_dt.hour} {now_dt.minute} {now_dt.second}"
        ttk.Label(card, text=f"DATE: {date_str}",
                  style="CardSubtitle.TLabel").grid(row=2, column=0, pady=(0, 2))
        ttk.Label(card, text=f"{len(records)} registro(s) encontrado(s). "
                  "Active la casilla para seleccionar.",
                  style="CardSubtitle.TLabel").grid(row=3, column=0, pady=(0, 4))
        card.grid_rowconfigure(1, weight=0)
        card.grid_rowconfigure(2, weight=0)
        card.grid_rowconfigure(3, weight=0)

        # Scrollable table
        outer = ttk.Frame(card, style="Card.TFrame")
        outer.grid(row=4, column=0, sticky="nsew", padx=6, pady=4)
        outer.grid_rowconfigure(0, weight=1)
        outer.grid_columnconfigure(0, weight=1)

        can = tk.Canvas(outer, bg=TK_CARD, highlightthickness=0)
        vbar = ttk.Scrollbar(outer, orient="vertical", command=can.yview)
        hbar = ttk.Scrollbar(outer, orient="horizontal", command=can.xview)
        table_f = ttk.Frame(can, style="Card.TFrame")

        table_f.bind("<Configure>", lambda e: can.configure(scrollregion=can.bbox("all")))
        can.create_window((0, 0), window=table_f, anchor="nw")
        can.configure(yscrollcommand=vbar.set, xscrollcommand=hbar.set)

        can.grid(row=0, column=0, sticky="nsew")
        vbar.grid(row=0, column=1, sticky="ns")
        hbar.grid(row=1, column=0, sticky="ew")
        outer.grid_columnconfigure(0, weight=1)
        outer.grid_rowconfigure(0, weight=1)

        def _mw(ev):
            can.yview_scroll(int(-1*(ev.delta/120)), "units")
        def _mw_up(ev):
            can.yview_scroll(-3, "units")
        def _mw_dn(ev):
            can.yview_scroll(3, "units")
        can.bind("<Enter>", lambda e: (
            can.bind_all("<MouseWheel>", _mw),
            can.bind_all("<Button-4>", _mw_up),
            can.bind_all("<Button-5>", _mw_dn),
        ))
        can.bind("<Leave>", lambda e: (
            can.unbind_all("<MouseWheel>"),
            can.unbind_all("<Button-4>"),
            can.unbind_all("<Button-5>"),
        ))

        # Table headers — show only fields checked in filter widgets
        checked_filter_fields = [fn for fn, (var, _) in self._filter_widgets.items() if var.get()]
        if not checked_filter_fields:
            tk.Label(table_f, text="No seleccionó campos en los filtros.",
                     bg=TK_CARD, fg=TK_TEXT_DIM,
                     font=FONT_BODY, padx=10, pady=10).pack()
            btn_f = ttk.Frame(card, style="Card.TFrame")
            btn_f.grid(row=5, column=0, pady=8)
            ttk.Button(btn_f, text="REGRESAR", style="Dim.TButton",
                       command=self._build_main_window).pack(side="left", padx=4)
            return
        display_fields = list(checked_filter_fields)
        if records:
            for tf in self.TRACKING_FIELDS:
                if tf in records[0] and tf not in display_fields:
                    display_fields.append(tf)
        display_fields = _sort_display_fields(display_fields)
        # The typed order fields become the leading columns, in that sequence
        if self._active_order_fields and records:
            for of in self._active_order_fields:
                if of in records[0] and of not in display_fields:
                    display_fields.append(of)
            lead = [f for f in self._active_order_fields if f in display_fields]
            rest = [f for f in display_fields if f not in lead]
            display_fields = lead + rest
        col_widths = _calc_col_widths(display_fields, records)
        self._check_vars: list[tk.BooleanVar] = []
        hdr = ttk.Frame(table_f, style="Card.TFrame")
        hdr.pack(fill="x")
        _select_all_var = tk.BooleanVar(value=False)
        def _toggle_all():
            val = _select_all_var.get()
            for v in self._check_vars:
                v.set(val)
        def _vsep(pr, bg_c):
            return tk.Frame(pr, bg=TK_TEXT_DIM, width=1)

        th = tk.Checkbutton(hdr, variable=_select_all_var, bg=TK_INPUT, fg=TK_BLACK,
                            selectcolor=TK_GOLD, font=("", 8), command=_toggle_all)
        th.pack(side="left", padx=(2, 0), ipady=3)

        for fname in display_fields:
            _vsep(hdr, TK_INPUT).pack(side="left", fill="y", padx=0)
            w = col_widths.get(fname, 28)
            lbl = tk.Label(hdr, text=fname[:w], bg=TK_INPUT, fg=TK_GOLD,
                           font=FONT_MONO, width=w, anchor="w")
            lbl.pack(side="left", padx=1, ipady=3)

        sep = tk.Frame(table_f, bg=TK_GOLD, height=1)
        sep.pack(fill="x", padx=4, pady=2)

        for idx, rec in enumerate(records):
            bg = TK_ROW_EVEN if idx % 2 == 0 else TK_ROW_ODD
            row_f = tk.Frame(table_f, bg=bg)
            row_f.pack(fill="x", padx=4, pady=1)

            var = tk.BooleanVar(value=False)
            self._check_vars.append(var)
            cb = tk.Checkbutton(row_f, variable=var, bg=bg,
                                fg=TK_BLACK, selectcolor=TK_GOLD,
                                activebackground=bg, font=("", 8))
            cb.pack(side="left", padx=2)

            for fname in display_fields:
                _vsep(row_f, bg).pack(side="left", fill="y", padx=0)
                val = rec.get(fname, "")
                w = col_widths.get(fname, 28)
                if fname == "DATE":
                    try:
                        val_str = fecha_espanol(datetime.strptime(str(val)[:10], "%Y-%m-%d"))
                    except (ValueError, TypeError):
                        val_str = str(val)[:w] if val else ""
                else:
                    val_str = str(val)[:w] if val else ""
                lbl = tk.Label(row_f, text=val_str, bg=bg, fg=TK_TEXT,
                               font=FONT_MONO, width=w, anchor="w")
                lbl.pack(side="left", padx=1)

        # Buttons
        btn_f = ttk.Frame(card, style="Card.TFrame")
        btn_f.grid(row=5, column=0, pady=8)

        if remaining_dbs > 0:
            next_display = DB_CONFIG.get(next_db_key, {}).get("display", next_db_key or "")
            btn_text = f"SIGUIENTE BASE: {next_display} ({next_db_count} registros)"
        else:
            btn_text = "FINALIZAR SELECCIÓN"
        ttk.Button(btn_f, text=btn_text, style="Gold.TButton",
                   command=lambda: self._tkinter1_continuar(filters or {})).pack(side="left", padx=4)
        ttk.Button(btn_f, text="ADD NEW", style="Gold.TButton",
                   command=self._agregar_nuevo_registro).pack(side="left", padx=4)
        ttk.Button(btn_f, text="REGRESAR", style="Dim.TButton",
                   command=self._build_main_window).pack(side="left", padx=4)

        if self.selected_role == "admin":
            # ── Admin: administración de registros completos ──
            tk.Label(card, text="Administración de registros completos",
                     bg=TK_CARD, fg=TK_GOLD,
                     font=FONT_LABEL, anchor="w").grid(
                row=6, column=0, sticky="w", padx=12, pady=(6, 0))
            adm_full_f = ttk.Frame(card, style="Card.TFrame")
            adm_full_f.grid(row=7, column=0, pady=(2, 4))
            ttk.Button(adm_full_f, text="NUEVO REGISTRO", style="Gold.TButton",
                       command=self._nuevo_registro_admin).pack(side="left", padx=4)
            ttk.Button(adm_full_f, text="MODIFICAR", style="Gold.TButton",
                       command=self._modificar_registro_admin).pack(side="left", padx=4)

    def _tkinter1_continuar(self, filters=None):
        selected = []
        for i, var in enumerate(self._check_vars):
            if var.get() and i < len(self.current_records):
                selected.append(self.current_records[i])
        if not selected:
            if not messagebox.askyesno("Sin selección",
                                        "No activó ningún registro. ¿Desea continuar sin seleccionar?"):
                return
        for r in selected:
            if r not in self.accumulated_records:
                self.accumulated_records.append(r)

        if self._db_queue:
            next_db = self._db_queue.pop(0)
            self._consultar_db(next_db, filters or {})
        else:
            # All primary DBs processed — merge secondary fields
            self._tk2_check_vars = [(tk.BooleanVar(value=True), rec)
                                    for rec in self.accumulated_records]
            self._tkinter1_finalizar()

    # ===========================================================
    # AGREGAR NUEVO REGISTRO
    # ===========================================================
    def _agregar_nuevo_registro(self):
        try:
            self._agregar_nuevo_registro_impl()
        except Exception as e:
            import traceback
            traceback.print_exc()
            messagebox.showerror("Error inesperado",
                                 f"Error al abrir ADD NEW:\n{e}")

    def _agregar_nuevo_registro_impl(self):
        cfg = DB_CONFIG.get(self.selected_db)
        if not cfg:
            return

        selected_fields = [
            fn for fn, (var, _) in self._filter_widgets.items()
            if var.get()
        ]
        if not selected_fields:
            messagebox.showinfo("Sin campos",
                                "No seleccionó campos en los filtros.\n"
                                "Marque al menos un campo para agregar.")
            return
        create_fields = []
        read_fields = []
        for fn in selected_fields:
            perm = self._field_perms.get(fn, "NONE")
            if perm == "NONE":
                continue
            (create_fields if perm == "CREATE" else read_fields).append(fn)
        if not create_fields:
            messagebox.showinfo("Sin campos editables",
                                "No tiene campos con permiso CREATE.\n"
                                "No hay datos que ingresar.")
            return

        selected_set = {k for k, v in self._db_vars.items() if v.get()}
        target_db_keys: set[str] = set()
        for fn in create_fields + read_fields:
            target_db_keys.update(
                _field_to_db_keys(fn, allowed_dbs=selected_set, prefer_primary=self.selected_db))
        if not target_db_keys:
            messagebox.showinfo("Sin destino",
                                "Los campos seleccionados no pertenecen a ninguna base de datos.")
            return

        has_sec = any(dk in SECONDARY_DBS for dk in target_db_keys)
        has_pri = any(dk in PRIMARY_DBS for dk in target_db_keys)
        _sec_set = set(SECONDARY_DBS)
        def _fn_to_sec(fn):
            return bool(set(_field_to_db_keys(fn, allowed_dbs=selected_set, prefer_primary=self.selected_db)) & _sec_set)
        sec_create_fields = [fn for fn in create_fields if _fn_to_sec(fn)]
        pri_create_fields = [fn for fn in create_fields if not _fn_to_sec(fn)]
        sec_read_fields = [fn for fn in read_fields if _fn_to_sec(fn)]
        pri_read_fields = [fn for fn in read_fields if not _fn_to_sec(fn)]

        _batch_state: dict = {}  # set by _mount_sec_ui when batch mode selected

        # ─── build dialog ───────────────────────────────────────
        dialog = tk.Toplevel(self.root)
        target_labels = []
        for dk in sorted(target_db_keys, key=lambda x: DB_ORDER.index(x) if x in DB_ORDER else 999):
            target_labels.append(DB_CONFIG.get(dk, {}).get("display", dk))
        dialog.title(f"Nuevo Registro — {' · '.join(target_labels)}")
        dialog.configure(bg=TK_CARD)
        dialog.transient(self.root)
        dialog.grab_set()
        self.root.update_idletasks()
        pw = self.root.winfo_width()
        ph = self.root.winfo_height()
        dw = max(pw - 40, 1000)
        dh = max(ph - 40, 800)
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - dw) // 2
        y = (sh - dh) // 2
        dialog.geometry(f"{dw}x{dh}+{x}+{y}")

        main = ttk.Frame(dialog, style="Card.TFrame")
        main.pack(fill="both", expand=True, padx=8, pady=8)
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=1)

        # scrollable canvas for the whole form
        c_can = tk.Canvas(main, bg=TK_CARD, highlightthickness=0)
        c_vbar = ttk.Scrollbar(main, orient="vertical", command=c_can.yview)
        c_hbar = ttk.Scrollbar(main, orient="horizontal", command=c_can.xview)
        form_f = ttk.Frame(c_can, style="Card.TFrame")
        def _update_scrollregion_outer(event=None):
            c_can.configure(scrollregion=c_can.bbox("all"))
        form_f.bind("<Configure>", _update_scrollregion_outer)
        c_can.create_window((0, 0), window=form_f, anchor="nw")
        c_can.configure(yscrollcommand=c_vbar.set, xscrollcommand=c_hbar.set)
        def _mw_can(e):
            c_can.yview_scroll(int(-1*(e.delta/120)), "units")
        def _mw_can_up(e):
            c_can.yview_scroll(-3, "units")
        def _mw_can_dn(e):
            c_can.yview_scroll(3, "units")
        form_f.bind("<Enter>", lambda e: (
            form_f.bind_all("<MouseWheel>", _mw_can),
            form_f.bind_all("<Button-4>", _mw_can_up),
            form_f.bind_all("<Button-5>", _mw_can_dn),
        ))
        form_f.bind("<Leave>", lambda e: (
            form_f.unbind_all("<MouseWheel>"),
            form_f.unbind_all("<Button-4>"),
            form_f.unbind_all("<Button-5>"),
        ))
        c_can.grid(row=0, column=0, sticky="nsew")
        c_vbar.grid(row=0, column=1, sticky="ns")
        c_hbar.grid(row=1, column=0, sticky="ew")
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(0, weight=1)

        ttk.Label(form_f, text=f"Nuevo Registro  ·  {cfg['display']}",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).pack(pady=(4, 2))

        entries: dict[str, tk.Entry | ttk.Combobox] = {}

        # ─── SECONDARY fields: range selector + table ───────────
        table_rows: list[dict] = []  # [{cliente_id, email, cells: {fn: entry}}]
        range_entry: tk.Entry | None = None
        if has_sec:
            ttk.Label(form_f, text="▸ Datos por registro",
                      style="CardSubtitle.TLabel",
                      font=("EB Garamond", 10, "bold")).pack(anchor="w", padx=6, pady=(6, 0))
            av_ids = set()
            for rec in getattr(self, 'current_records', []):
                cid = rec.get("CLIENTE_ID", "")
                if cid:
                    av_ids.add(str(int(cid)))
            rf = tk.Frame(form_f, bg=TK_CARD)
            rf.pack(fill="x", padx=6, pady=2)
            tk.Label(rf, text="CLIENTE_ID(s)", bg=TK_CARD, fg=TK_GOLD,
                     font=FONT_LABEL, width=18, anchor="w").pack(side="left")
            range_entry = tk.Entry(rf, bg=TK_INPUT, fg=TK_TEXT,
                                   insertbackground=TK_GOLD,
                                   font=FONT_BODY, relief="flat", bd=4)
            range_entry.pack(side="left", fill="x", expand=True, ipady=1)
            range_entry.delete(0, "end")
            def _on_focus_in_range(e):
                range_entry.selection_range(0, "end")
            range_entry.bind("<FocusIn>", _on_focus_in_range, add="+")
            tk.Label(form_f, text="Rangos: ej. 1-5, 8, 10-12  (déjelo vacío para todos los registros visibles)",
                     bg=TK_CARD, fg=TK_TEXT_DIM,
                     font=FONT_SMALL).pack(padx=24, anchor="w")

            def _parse_id_ranges(text: str) -> list[int]:
                ids: set[int] = set()
                for part in text.split(","):
                    part = part.strip()
                    if not part:
                        continue
                    if "-" in part:
                        a, b = part.split("-", 1)
                        try:
                            ids.update(range(int(a.strip()), int(b.strip()) + 1))
                        except ValueError:
                            pass
                    else:
                        try:
                            ids.add(int(part))
                        except ValueError:
                            pass
                return sorted(ids)

            def _resolve_cliente_ids(cid_list):
                result: list[tuple[int, str]] = []
                pcfg = DB_CONFIG.get(self.selected_db)
                if not pcfg or not pcfg.get("db_file"):
                    return result
                try:
                    pconn = get_db_connection(pcfg)
                    if not pconn:
                        return result
                    ph = ", ".join(["?"] * len(cid_list))
                    rows = pconn.execute(
                        f"SELECT cliente_id, email FROM {pcfg['table']} "
                        f"WHERE cliente_id IN ({ph})", cid_list).fetchall()
                    pconn.close()
                    for r in rows:
                        if r[1]:
                            result.append((int(r[0]), r[1].strip().lower()))
                except Exception:
                    pass
                return result

            # ─── batch mode flag ────────────────────────────────
            _batch_mode = tk.BooleanVar(value=False)
            table_rows.clear()

            def _mount_sec_ui(text: str):
                cid_list = _parse_id_ranges(text)
                if not cid_list:
                    return
                resolved = _resolve_cliente_ids(cid_list)
                if not resolved:
                    messagebox.showinfo("Sin resultados",
                                        "No se encontraron registros con esos números.")
                    return
                email_lookup = {e for _, e in resolved}
                # Fetch existing secondary data
                existing_data: dict[str, dict[str, str]] = {}
                for dk in SECONDARY_DBS:
                    if dk not in target_db_keys:
                        continue
                    scfg = DB_CONFIG.get(dk)
                    if not scfg or not scfg.get("db_file"):
                        continue
                    try:
                        sconn = get_db_connection(scfg)
                        if not sconn:
                            continue
                        stable = scfg["table"]
                        sreal = {r[1] for r in sconn.execute(f"PRAGMA table_info({stable})").fetchall()}
                        sec_cols = [(fn, perm_field_to_db_col(fn)) for fn in sec_create_fields
                                    if perm_field_to_db_col(fn) in sreal]
                        if sec_cols:
                            col_str = ", ".join(c for _, c in sec_cols)
                            elist = list(email_lookup)
                            eph = ", ".join(["?"] * len(elist))
                            erows = sconn.execute(
                                f"SELECT email, {col_str} FROM {stable} "
                                f"WHERE LOWER(email) IN ({eph})",
                                [e.lower() for e in elist]).fetchall()
                            for er in erows:
                                ee = (er[0] or "").strip().lower()
                                if ee not in existing_data:
                                    existing_data[ee] = {}
                                for i_, (fn_, _) in enumerate(sec_cols):
                                    v_ = er[i_ + 1] if i_ + 1 < len(er) else None
                                    if v_ is not None:
                                        existing_data[ee][fn_] = str(v_)
                        sconn.close()
                    except Exception:
                        pass
                all_sec_cols = []
                seen_sec = set()
                src_fields = sec_create_fields
                for fn in src_fields:
                    if fn not in seen_sec:
                        all_sec_cols.append(fn)
                        seen_sec.add(fn)
                if not all_sec_cols:
                    return

                # Ask: same content for all?
                db_label = cfg.get("display", self.selected_db)
                answer = messagebox.askyesnocancel(
                    "Modo de carga",
                    f"¿Desea cargar el mismo contenido para los\n"
                    f"{len(resolved)} registros de la base de datos\n"
                    f"{db_label} seleccionada?")
                if answer is None:
                    return  # user closed the dialog
                batch = answer
                _batch_mode.set(batch)
                for w in table_f.winfo_children():
                    w.destroy()

                if batch:
                    # ── Batch mode: field form stacked above preview table ──
                    table_f.pack(fill="both", expand=True, padx=4, pady=4)
                    # Range reference header
                    ref_f = tk.Frame(table_f, bg=TK_CARD)
                    ref_f.pack(fill="x", padx=4, pady=(4, 0))
                    tk.Label(ref_f, text="REGISTROS DEL RANGO:", bg=TK_CARD, fg=TK_GOLD,
                             font=("Consolas", 9, "bold")).pack(anchor="w", pady=(0, 2))
                    for cid_, email_ in sorted(resolved, key=lambda x: x[0]):
                        tk.Label(ref_f, text=f"  ID {cid_}  \u2192  {email_}",
                                 bg=TK_CARD, fg=TK_TEXT,
                                 font=("Consolas", 9)).pack(anchor="w")
                    # ── SUBVENTANA 1: Valores para todos ────────────
                    tk.Frame(table_f, bg=TK_GOLD, height=1).pack(fill="x", padx=4, pady=(6, 2))
                    tk.Label(table_f, text="VALORES PARA TODOS LOS REGISTROS:",
                             bg=TK_CARD, fg=TK_GOLD,
                             font=("Consolas", 9, "bold")).pack(anchor="w", padx=4, pady=(0, 2))
                    batch_wrapper = tk.Frame(table_f, bg=TK_CARD)
                    batch_wrapper.pack(fill="both", expand=True, padx=4, pady=2)
                    batch_can = tk.Canvas(batch_wrapper, bg=TK_CARD, highlightthickness=0, height=350)
                    batch_vbar = ttk.Scrollbar(batch_wrapper, orient="vertical", command=batch_can.yview)
                    batch_hbar = ttk.Scrollbar(batch_wrapper, orient="horizontal", command=batch_can.xview)
                    batch_inner = ttk.Frame(batch_can, style="Card.TFrame")
                    def _update_batch_scroll(event=None):
                        batch_can.configure(scrollregion=batch_can.bbox("all"))
                    batch_inner.bind("<Configure>", _update_batch_scroll)
                    batch_can.create_window((0, 0), window=batch_inner, anchor="nw")
                    def _mw_batch(e):
                        batch_can.yview_scroll(int(-1*(e.delta/120)), "units")
                    def _mw_batch_up(e):
                        batch_can.yview_scroll(-3, "units")
                    def _mw_batch_dn(e):
                        batch_can.yview_scroll(3, "units")
                    batch_inner.bind("<Enter>", lambda e: (
                        batch_inner.bind_all("<MouseWheel>", _mw_batch),
                        batch_inner.bind_all("<Button-4>", _mw_batch_up),
                        batch_inner.bind_all("<Button-5>", _mw_batch_dn),
                    ))
                    batch_inner.bind("<Leave>", lambda e: (
                        batch_inner.unbind_all("<MouseWheel>"),
                        batch_inner.unbind_all("<Button-4>"),
                        batch_inner.unbind_all("<Button-5>"),
                    ))
                    batch_can.configure(yscrollcommand=batch_vbar.set, xscrollcommand=batch_hbar.set)
                    batch_can.pack(side="left", fill="both", expand=True)
                    batch_vbar.pack(side="right", fill="y")
                    batch_hbar.pack(side="bottom", fill="x")
                    BATCH_READONLY = {"CLIENTE_ID", "NOMBRE", "APELLIDO", "EMAIL", "DATE"}
                    batch_ent: dict[str, tk.Entry] = {}
                    for fn in all_sec_cols:
                        row_f = tk.Frame(batch_inner, bg=TK_CARD)
                        row_f.pack(fill="x", padx=4, pady=1)
                        tk.Label(row_f, text=fn, bg=TK_CARD, fg=TK_GOLD,
                                 font=("Consolas", 9, "bold"), width=24, anchor="w"
                                 ).pack(side="left", padx=(0, 4))
                        perm = self._field_perms.get(fn, "NONE")
                        is_readonly = fn in BATCH_READONLY or perm != "CREATE"
                        if is_readonly:
                            ent = tk.Entry(row_f, bg=TK_INPUT, fg=TK_TEXT_DIM,
                                           font=("Consolas", 9), relief="flat", bd=3)
                            ent.pack(side="left", fill="x", expand=True, ipady=1)
                            placeholder = "(solo lectura)"
                            if resolved:
                                first_val = existing_data.get(resolved[0][1], {}).get(fn, "")
                                if first_val:
                                    placeholder = first_val
                            ent.insert(0, placeholder)
                            ent.config(state="disabled")
                        else:
                            ent = tk.Entry(row_f, bg=TK_INPUT, fg=TK_TEXT,
                                           insertbackground=TK_GOLD,
                                           font=("Consolas", 9), relief="flat", bd=3)
                            ent.pack(side="left", fill="x", expand=True, ipady=1)
                            if resolved:
                                first_val = existing_data.get(resolved[0][1], {}).get(fn, "")
                                if first_val:
                                    ent.insert(0, first_val)
                        batch_ent[fn] = ent
                    _batch_state["entries"] = batch_ent
                    _batch_state["resolved"] = resolved
                    # ── SUBVENTANA 2: Vista previa (scrollable) ─────
                    if resolved and all_sec_cols:
                        tk.Frame(table_f, bg=TK_GOLD, height=1).pack(fill="x", padx=4, pady=(6, 2))
                        tk.Label(table_f, text="VISTA PREVIA (todos recibirán los mismos valores):",
                                 bg=TK_CARD, fg=TK_GOLD,
                                 font=("Consolas", 9, "bold")).pack(anchor="w", padx=4, pady=(0, 2))
                        pre_wrapper = tk.Frame(table_f, bg=TK_CARD)
                        pre_wrapper.pack(fill="both", expand=True, padx=4, pady=2)
                        preview_can = tk.Canvas(pre_wrapper, bg=TK_CARD, highlightthickness=0)
                        pre_hbar = ttk.Scrollbar(pre_wrapper, orient="horizontal", command=preview_can.xview)
                        pre_vbar = ttk.Scrollbar(pre_wrapper, orient="vertical", command=preview_can.yview)
                        pre_inner = ttk.Frame(preview_can, style="Card.TFrame")
                        def _update_preview_scroll(event=None):
                            preview_can.configure(scrollregion=preview_can.bbox("all"))
                        pre_inner.bind("<Configure>", _update_preview_scroll)
                        preview_can.create_window((0, 0), window=pre_inner, anchor="nw")
                        preview_can.configure(yscrollcommand=pre_vbar.set, xscrollcommand=pre_hbar.set)
                        preview_can.pack(side="left", fill="both", expand=True)
                        pre_vbar.pack(side="right", fill="y")
                        pre_hbar.pack(side="bottom", fill="x")
                        # Header
                        pre_hdr = tk.Frame(pre_inner, bg=TK_CARD)
                        pre_hdr.pack(fill="x")
                        hdr_cols = ["CLIENTE_ID", "EMAIL"] + all_sec_cols
                        pre_widths = {"CLIENTE_ID": 12, "EMAIL": 24}
                        for fn in all_sec_cols:
                            pre_widths[fn] = max(len(fn) + 2, 16)
                        for fname in hdr_cols:
                            w = pre_widths.get(fname, 16)
                            tk.Label(pre_hdr, text=fname, bg=TK_INPUT, fg=TK_GOLD,
                                     font=("Consolas", 9, "bold"), width=w, anchor="w"
                                     ).pack(side="left", padx=1, ipady=2)
                        tk.Frame(pre_inner, bg=TK_GOLD, height=1).pack(fill="x", padx=4)
                        for pi, (cid_, email_) in enumerate(sorted(resolved, key=lambda x: x[0])):
                            bg_p = TK_ROW_EVEN if pi % 2 == 0 else TK_ROW_ODD
                            prf = tk.Frame(pre_inner, bg=bg_p)
                            prf.pack(fill="x", padx=2, pady=1)
                            tk.Label(prf, text=str(cid_), bg=bg_p, fg=TK_TEXT,
                                     font=("Consolas", 9), width=5, anchor="w"
                                     ).pack(side="left", padx=1)
                            tk.Label(prf, text=email_, bg=bg_p, fg=TK_TEXT,
                                     font=("Consolas", 9), width=24, anchor="w"
                                     ).pack(side="left", padx=1)
                            for fn in all_sec_cols:
                                placeholder_val = existing_data.get(email_, {}).get(fn, "—")
                                tk.Label(prf, text=placeholder_val, bg=bg_p, fg=TK_TEXT_DIM,
                                         font=("Consolas", 9), width=pre_widths.get(fn, 16), anchor="w"
                                         ).pack(side="left", padx=1)
                else:
                    # ── Individual mode: vertical + horizontal scroll table ──
                    table_f.pack(fill="both", expand=True, padx=4, pady=4)
                    tw = tk.Canvas(table_f, bg=TK_CARD, highlightthickness=0)
                    tv_scroll = ttk.Scrollbar(table_f, orient="vertical", command=tw.yview)
                    th_scroll = ttk.Scrollbar(table_f, orient="horizontal", command=tw.xview)
                    inner_t = ttk.Frame(tw, style="Card.TFrame")
                    def _update_tw_scroll(event=None):
                        tw.configure(scrollregion=tw.bbox("all"))
                    inner_t.bind("<Configure>", _update_tw_scroll)
                    tw.create_window((0, 0), window=inner_t, anchor="nw")
                    tw.configure(yscrollcommand=tv_scroll.set, xscrollcommand=th_scroll.set)
                    tw.pack(side="left", fill="both", expand=True)
                    tv_scroll.pack(side="right", fill="y")
                    th_scroll.pack(side="bottom", fill="x")

                    col_widths: dict[str, int] = {}
                    for fname, def_w in (("CLIENTE_ID", 4), ("EMAIL", 20)):
                        hdr_len = len(fname)
                        max_len = max(def_w, hdr_len)
                        for cid_, e in resolved:
                            val = str(e if fname == "EMAIL" else (str(cid_) if fname == "CLIENTE_ID" else ""))
                            max_len = max(max_len, len(val))
                        col_widths[fname] = max_len
                    for fn in all_sec_cols:
                        max_len = len(fn)
                        for _, e in resolved:
                            val = existing_data.get(e, {}).get(fn, "")
                            max_len = max(max_len, len(str(val)))
                        col_widths[fn] = max(max_len, 10)

                    hdr_cols = list(col_widths.items())

                    def _sep(parent):
                        tk.Frame(parent, bg=TK_GOLD, width=1).pack(side="left", fill="y", padx=2)

                    def _build_row(parent, bb, vals: dict):
                        for i, (fname, w) in enumerate(hdr_cols[:2]):
                            tk.Label(parent, text=str(vals.get(fname, "")),
                                     bg=bb, fg=TK_TEXT,
                                     font=("Consolas", 9), width=w, anchor="w"
                                     ).pack(side="left", padx=(0, 2))
                            if i < len(hdr_cols[:2]) - 1:
                                _sep(parent)

                    hdr_f = tk.Frame(inner_t, bg=TK_CARD)
                    hdr_f.pack(fill="x", padx=2)
                    for i, (fname, w) in enumerate(hdr_cols):
                        tk.Label(hdr_f, text=fname, bg=TK_INPUT, fg=TK_GOLD,
                                 font=("Consolas", 9, "bold"), width=w, anchor="w"
                                 ).pack(side="left", padx=(0, 2), ipady=2)
                        if i < len(hdr_cols) - 1:
                            _sep(hdr_f)
                    tk.Frame(inner_t, bg=TK_GOLD, height=1).pack(fill="x", padx=4)
                    for cid, email in sorted(resolved, key=lambda x: x[0]):
                        row_data = {"cliente_id": cid, "email": email, "cells": {}}
                        row_bg = TK_ROW_EVEN if len(table_rows) % 2 == 0 else TK_ROW_ODD
                        rrf = tk.Frame(inner_t, bg=row_bg)
                        rrf.pack(fill="x", padx=2, pady=1)
                        _build_row(rrf, row_bg, {"CLIENTE_ID": str(cid), "EMAIL": email})
                        if all_sec_cols:
                            _sep(rrf)
                        for i, fn in enumerate(all_sec_cols):
                            w = col_widths.get(fn, 16)
                            ent = tk.Entry(rrf, bg=TK_INPUT, fg=TK_TEXT,
                                           insertbackground=TK_GOLD,
                                           font=("Consolas", 9), width=w,
                                           relief="flat", bd=0, highlightthickness=0)
                            ent.pack(side="left", padx=(0, 2), ipady=1)
                            cur = existing_data.get(email, {}).get(fn, "")
                            if cur:
                                ent.insert(0, cur)
                            perm = getattr(self, '_field_perms', {}).get(fn, "NONE")
                            if perm != "CREATE":
                                ent.config(state="disabled", fg=TK_TEXT_DIM)
                            row_data["cells"][fn] = ent
                            if i < len(all_sec_cols) - 1:
                                _sep(rrf)
                        table_rows.append(row_data)
                table_f.update_idletasks()

            def _load_table():
                text = range_entry.get().strip()
                if not text:
                    all_ids = sorted(
                        int(cid) for cid in av_ids
                    ) if av_ids else []
                    if not all_ids:
                        messagebox.showinfo("Sin registros",
                                            "No hay registros disponibles en la base de datos principal.")
                        return
                    text = ",".join(str(i) for i in all_ids)
                _mount_sec_ui(text)

            table_f = ttk.Frame(form_f, style="Card.TFrame")
            cargar_btn = ttk.Button(form_f, text="CARGAR REGISTROS",
                                    style="Gold.TButton", command=_load_table)
            cargar_btn.pack(pady=2)

        db_labels = []
        for dk in sorted(target_db_keys, key=lambda x: DB_ORDER.index(x) if x in DB_ORDER else 999):
            db_labels.append(DB_CONFIG.get(dk, {}).get("display", dk))
        ttk.Label(form_f,
                  text=f"Destino: {' · '.join(db_labels)}",
                  style="CardSubtitle.TLabel",
                  font=("EB Garamond", 9)).pack(pady=(4, 2))

        # ─── GUARDAR ────────────────────────────────────────────
        def _safe_entry_get(entry):
            try:
                return entry.get().strip()
            except tk.TclError:
                return ""

        def _guardar_nuevo():
            # Collect primary field values
            db_data: dict[str, dict[str, str]] = {}
            email_val = ""
            has_value = False
            for fn, entry in entries.items():
                if isinstance(entry, tk.Entry):
                    try:
                        if entry.cget("state") == "disabled":
                            continue
                    except tk.TclError:
                        continue
                val = _safe_entry_get(entry)
                if fn == "EMAIL":
                    email_val = val
                    if not val and has_pri:
                        messagebox.showwarning("Campo requerido", "EMAIL es obligatorio")
                        return
                col = perm_field_to_db_col(fn)
                for dk in _field_to_db_keys(fn, allowed_dbs=selected_set, prefer_primary=self.selected_db):
                    db_data.setdefault(dk, {})[col] = val
                if val:
                    has_value = True

            def _entry_enabled(ent):
                try:
                    return isinstance(ent, tk.Entry) and ent.cget("state") != "disabled"
                except tk.TclError:
                    return False

            # Collect table rows (secondary)
            if has_sec and _batch_state.get("entries"):
                # Batch mode: same values apply to all resolved records
                for cid_, email_ in _batch_state.get("resolved", []):
                    for fn, ent in list(_batch_state["entries"].items()):
                        if not _entry_enabled(ent):
                            continue
                        val = _safe_entry_get(ent)
                        if val:
                            col = perm_field_to_db_col(fn)
                            for dk in _field_to_db_keys(fn, allowed_dbs=selected_set, prefer_primary=self.selected_db):
                                row_key = f"__row__{email_}__{dk}"
                                if row_key not in db_data:
                                    db_data[row_key] = {"_email": email_}
                                db_data[row_key][col] = val
            elif has_sec and table_rows:
                # Individual mode: per-record entries
                for row_data in table_rows:
                    email = row_data["email"]
                    for fn, ent in list(row_data["cells"].items()):
                        if not _entry_enabled(ent):
                            continue
                        val = _safe_entry_get(ent)
                        if val:
                            col = perm_field_to_db_col(fn)
                            for dk in _field_to_db_keys(fn, allowed_dbs=selected_set, prefer_primary=self.selected_db):
                                row_key = f"__row__{email}__{dk}"
                                if row_key not in db_data:
                                    db_data[row_key] = {"_email": email}
                                db_data[row_key][col] = val

            # Auto-fill tracking fields for all target DBs
            full_name = f"{self.auth_nombre} {self.auth_apellido}".strip()
            db_display = cfg.get("display", self.selected_db)
            now_str = fecha_espanol()
            full_ts = fecha_espanol_completa()
            for dk, data in list(db_data.items()):
                data.setdefault("fecha", full_ts)
                if dk.startswith("__row__"):
                    continue
                data.setdefault("date", now_str)
                data.setdefault("origen_db", db_display)
                if dk in PRIMARY_DBS:
                    data.setdefault("usuario", full_name)
                    data.setdefault("rol", self.selected_role)
                elif dk in SECONDARY_DBS:
                    data.setdefault("usuario_db", full_name)
                    data.setdefault("rol", self.selected_role)

            batch_has_val = any(
                _safe_entry_get(ent) for ent in _batch_state.get("entries", {}).values()
            ) if _batch_state.get("entries") else False
            if not has_value and not table_rows and not batch_has_val:
                messagebox.showinfo("Sin datos", "No ingresó ningún valor.\nNo hay nada que guardar.")
                return

            # Pre-check primary
            if email_val and has_pri:
                pcfg = DB_CONFIG.get(self.selected_db)
                if pcfg and pcfg.get("db_file"):
                    pconn = get_db_connection(pcfg)
                    if pconn:
                        exists = pconn.execute(
                            f"SELECT 1 FROM {pcfg['table']} WHERE email=?", (email_val,)).fetchone()
                        pconn.close()
                        if not exists:
                            messagebox.showwarning(
                                "Cliente no existe",
                                f"El email '{email_val}' no existe en la base de datos principal.\n\n"
                                "Use el registro de clientes para crear un nuevo cliente, "
                                "o seleccione un cliente existente.")
                            return

            errors = []
            saved_count = 0

            # Helper to UPSERT into secondary DB
            def _upsert_secondary(tconn, table: str, data: dict, target_email: str):
                d = _cifrar_cols(dict(data))
                d["email"] = target_email
                existing = tconn.execute(
                    f"SELECT rowid FROM {table} WHERE email=? ORDER BY rowid ASC",
                    (target_email,)).fetchall()
                if len(existing) > 1:
                    for dup in existing[1:]:
                        tconn.execute(f"DELETE FROM {table} WHERE rowid=?", (dup[0],))
                cols = [c for c in d if c != "email"]
                if not cols:
                    return
                if existing:
                    sc = ", ".join(f"{c}=?" for c in cols)
                    vals = [d[c] for c in cols] + [target_email]
                    tconn.execute(f"UPDATE {table} SET {sc} WHERE email=?", vals)
                else:
                    names = ", ".join(d.keys())
                    phs = ", ".join(["?"] * len(d))
                    tconn.execute(f"INSERT INTO {table} ({names}) VALUES ({phs})", list(d.values()))

            # Process primary DB updates
            for dk in PRIMARY_DBS:
                if dk not in db_data:
                    continue
                data = db_data[dk]
                tcfg = DB_CONFIG.get(dk)
                if not tcfg or not tcfg.get("db_file"):
                    continue
                tconn = get_db_connection(tcfg)
                if not tconn:
                    errors.append(f"{tcfg['display']}: conexión fallida")
                    continue
                try:
                    table = tcfg["table"]
                    _ensure_fecha(tconn, table)
                    real_cols = {r[1] for r in tconn.execute(f"PRAGMA table_info({table})").fetchall()}
                    filtered = _cifrar_cols({k: v for k, v in data.items() if k in real_cols})
                    if not email_val:
                        tconn.close()
                        continue
                    # Auto-assign globally unique cliente_id across all primary DBs
                    if "cliente_id" in real_cols and "cliente_id" not in filtered:
                        existing = tconn.execute(
                            f"SELECT cliente_id FROM {table} WHERE email=?", (email_val,)
                        ).fetchone()
                        if existing and existing[0] is not None:
                            pass  # already has an ID
                        else:
                            global_max = 0
                            for _dk_ in PRIMARY_DBS:
                                _tcfg_ = DB_CONFIG.get(_dk_)
                                if not _tcfg_ or not _tcfg_.get("db_file"):
                                    continue
                                _tconn_ = get_db_connection(_tcfg_)
                                if not _tconn_:
                                    continue
                                try:
                                    _r_ = _tconn_.execute(
                                        f"SELECT MAX(cliente_id) FROM {_tcfg_['table']}"
                                    ).fetchone()
                                    if _r_ and _r_[0] is not None:
                                        global_max = max(global_max, int(_r_[0]))
                                except Exception:
                                    pass
                                _tconn_.close()
                            filtered["cliente_id"] = str(global_max + 1)
                    filtered["email"] = email_val
                    set_cols = [c for c in filtered if c != "email"]
                    if set_cols:
                        sc = ", ".join(f"{c}=?" for c in set_cols)
                        tconn.execute(f"UPDATE {table} SET {sc} WHERE email=?",
                                      [filtered[c] for c in set_cols] + [email_val])
                    tconn.commit()
                    tconn.close()
                    saved_count += 1
                except Exception as e:
                    tconn.close()
                    errors.append(f"{tcfg['display']}: {e}")

            # Process __row__ entries for primary DBs (batch mode)
            for dk in PRIMARY_DBS:
                suffix = f"__{dk}"
                tcfg = DB_CONFIG.get(dk)
                if not tcfg or not tcfg.get("db_file"):
                    continue
                tconn = get_db_connection(tcfg)
                if not tconn:
                    continue
                try:
                    table = tcfg["table"]
                    real_cols = {r[1] for r in tconn.execute(f"PRAGMA table_info({table})").fetchall()}
                    for row_key, data in list(db_data.items()):
                        if not row_key.startswith("__row__") or not row_key.endswith(suffix):
                            continue
                        row_email = data.pop("_email", "")
                        if not row_email or not data:
                            continue
                        filtered = _cifrar_cols({k: v for k, v in data.items() if k in real_cols and k != "cliente_id"})
                        if not filtered:
                            continue
                        for col, val in (("date", now_str), ("origen_db", db_display),
                                         ("usuario", full_name), ("rol", self.selected_role)):
                            if col in real_cols:
                                filtered.setdefault(col, val)
                        sc = ", ".join(f"{c}=?" for c in filtered)
                        tconn.execute(
                            f"UPDATE {table} SET {sc} WHERE LOWER(email)=?",
                            list(filtered.values()) + [row_email.lower()])
                    tconn.commit()
                    tconn.close()
                    saved_count += 1
                except Exception as e:
                    tconn.close()
                    errors.append(f"{tcfg['display']} (batch primary): {e}")

            # Process secondary DB saves (per-record rows)
            for dk in SECONDARY_DBS:
                tcfg = DB_CONFIG.get(dk)
                if not tcfg or not tcfg.get("db_file"):
                    continue
                tconn = get_db_connection(tcfg)
                if not tconn:
                    errors.append(f"{tcfg['display']}: conexión fallida")
                    continue
                try:
                    table = tcfg["table"]
                    _ensure_fecha(tconn, table)
                    real_cols = {r[1] for r in tconn.execute(f"PRAGMA table_info({table})").fetchall()}
                    if "email" not in real_cols:
                        tconn.close()
                        continue
                    # Save per-record rows from table_rows (individual mode)
                    for rd in table_rows:
                        row_email = rd["email"]
                        row_data = {}
                        for fn, ent in rd["cells"].items():
                            col = perm_field_to_db_col(fn)
                            if col in real_cols and ent.get().strip():
                                row_data[col] = ent.get().strip()
                        if not row_data:
                            continue
                        # Add tracking
                        row_data.setdefault("date", now_str)
                        row_data.setdefault("origen_db", db_display)
                        row_data.setdefault("usuario_db", full_name)
                        row_data.setdefault("rol", self.selected_role)
                        row_data = {k: v for k, v in row_data.items() if k in real_cols}
                        if row_data:
                            _upsert_secondary(tconn, table, row_data, row_email)
                    # Save __row__ entries from db_data (batch mode)
                    for row_key, data in list(db_data.items()):
                        if not row_key.startswith("__row__") or not row_key.endswith(f"__{dk}"):
                            continue
                        row_email = data.pop("_email", "")
                        if not row_email or not data:
                            continue
                        filtered = _cifrar_cols({k: v for k, v in data.items() if k in real_cols})
                        if not filtered:
                            continue
                        filtered.setdefault("date", now_str)
                        filtered.setdefault("origen_db", db_display)
                        filtered.setdefault("usuario_db", full_name)
                        filtered.setdefault("rol", self.selected_role)
                        _upsert_secondary(tconn, table, filtered, row_email)
                    tconn.commit()
                    tconn.close()
                    saved_count += 1
                except Exception as e:
                    tconn.close()
                    errors.append(f"{tcfg['display']}: {e}")

            # Update primary DB tracking fields for all affected emails
            all_emails: set[str] = set()
            if email_val:
                all_emails.add(email_val)
            if _batch_state.get("resolved"):
                for cid_, e_ in _batch_state["resolved"]:
                    all_emails.add(e_)
            for rd in table_rows:
                e_ = rd.get("email")
                if e_:
                    all_emails.add(e_)
            for dk in PRIMARY_DBS:
                tcfg = DB_CONFIG.get(dk)
                if not tcfg or not tcfg.get("db_file"):
                    continue
                tconn = get_db_connection(tcfg)
                if not tconn:
                    continue
                try:
                    table = tcfg["table"]
                    real_cols = {r[1] for r in tconn.execute(f"PRAGMA table_info({table})").fetchall()}
                    tracking_updates = {}
                    if "usuario" in real_cols:
                        tracking_updates["usuario"] = full_name
                    if "rol" in real_cols:
                        tracking_updates["rol"] = self.selected_role
                    elif "rol_ingreso" in real_cols:
                        tracking_updates["rol_ingreso"] = self.selected_role
                    if "fuente" in real_cols:
                        tracking_updates["fuente"] = "web"

                    if "origen_db" in real_cols:
                        tracking_updates["origen_db"] = db_display
                    if "date" in real_cols:
                        tracking_updates["date"] = now_str
                    if tracking_updates:
                        sc = ", ".join(f"{c}=?" for c in tracking_updates)
                        for ue in all_emails:
                            tconn.execute(
                                f"UPDATE {table} SET {sc} WHERE LOWER(email)=?",
                                list(tracking_updates.values()) + [ue.lower()]
                            )
                    tconn.commit()
                    tconn.close()
                except Exception as e:
                    tconn.close()
                    errors.append(f"{tcfg['display']} (tracking): {e}")

            if errors:
                msg = "\n".join(errors)
                if saved_count > 0:
                    msg = f"Guardado parcial ({saved_count} base(s)). Errores:\n{msg}"
                messagebox.showerror("Error", f"No se pudo crear:\n{msg}")
            else:
                messagebox.showinfo("Creado",
                                    "Registro(s) creado(s) correctamente en las bases correspondientes.")
                dialog.destroy()
                if has_sec and _batch_state.get("resolved"):
                    self._mostrar_resultados_guardado(_batch_state["resolved"],
                                                       sec_create_fields)
                else:
                    cur_filters = {}
                    for fname_, (var_, ent_) in list(getattr(self, '_filter_widgets', {}).items()):
                        try:
                            val_ = ent_.get().strip()
                            if val_:
                                cur_filters[fname_] = val_
                        except tk.TclError:
                            pass
                    self._consultar_db(self.selected_db, cur_filters)

        btn_f = ttk.Frame(form_f, style="Card.TFrame")
        btn_f.pack(pady=8)
        ttk.Button(btn_f, text="GUARDAR", style="Gold.TButton",
                   command=_guardar_nuevo).pack(side="left", padx=6)
        ttk.Button(btn_f, text="CANCELAR", style="Dim.TButton",
                   command=dialog.destroy).pack(side="left", padx=6)

    # ===========================================================
    # ADMIN: Nuevo registro (auto cliente_id)
    # ===========================================================
    def _nuevo_registro_admin(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Nuevo Registro — Admin")
        dialog.configure(bg=TK_CARD)
        dialog.transient(self.root)
        dialog.grab_set()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        dw, dh = 700, 600
        x, y = (sw - dw) // 2, (sh - dh) // 2
        dialog.geometry(f"{dw}x{dh}+{x}+{y}")

        main = ttk.Frame(dialog, style="Card.TFrame")
        main.pack(fill="both", expand=True, padx=8, pady=8)
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=1)

        can = tk.Canvas(main, bg=TK_CARD, highlightthickness=0)
        vbar = ttk.Scrollbar(main, orient="vertical", command=can.yview)
        hbar = ttk.Scrollbar(main, orient="horizontal", command=can.xview)
        form_f = ttk.Frame(can, style="Card.TFrame")
        def _upd_scr(event=None):
            can.configure(scrollregion=can.bbox("all"))
        form_f.bind("<Configure>", _upd_scr)
        can.create_window((0, 0), window=form_f, anchor="nw")
        can.configure(yscrollcommand=vbar.set, xscrollcommand=hbar.set)
        can.grid(row=0, column=0, sticky="nsew")
        vbar.grid(row=0, column=1, sticky="ns")
        hbar.grid(row=1, column=0, sticky="ew")
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(0, weight=1)

        ttk.Label(form_f, text="NUEVO REGISTRO (Admin)",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).pack(pady=(4, 2))

        # CLIENTE_ID auto (read-only) — se asigna solo al guardar
        row_cid = tk.Frame(form_f, bg=TK_CARD)
        row_cid.pack(fill="x", padx=6, pady=2)
        tk.Label(row_cid, text="CLIENTE_ID", bg=TK_CARD, fg=TK_GOLD,
                 font=FONT_LABEL, width=18, anchor="w").pack(side="left")
        cid_lbl = tk.Label(row_cid, text="(se asigna al guardar)", bg=TK_INPUT, fg=TK_TEXT_DIM,
                           font=FONT_BODY, relief="flat", bd=4, padx=4)
        cid_lbl.pack(side="left", padx=2, ipady=1)

        # DB selector
        row_db = tk.Frame(form_f, bg=TK_CARD)
        row_db.pack(fill="x", padx=6, pady=2)
        tk.Label(row_db, text="BASE DE DATOS", bg=TK_CARD, fg=TK_GOLD,
                 font=FONT_LABEL, width=18, anchor="w").pack(side="left")
        target_db_var = tk.StringVar(value="staging.db")
        for dk in PRIMARY_DBS:
            disp = DB_CONFIG[dk]["display"]
            tk.Radiobutton(row_db, text=disp, variable=target_db_var, value=dk,
                           bg=TK_CARD, fg=TK_TEXT, selectcolor=TK_GOLD,
                           activebackground=TK_CARD, activeforeground=TK_GOLD,
                           font=FONT_BODY).pack(side="left", padx=4)

        ttk.Separator(form_f, orient="horizontal").pack(fill="x", padx=6, pady=6)

        # Fields from primarias (excluding PASSWORD_HASH, PASSWORD_SALT, CLIENTE_ID)
        prim_fields = DB_FIELDS_ORDERED.get("primarias", [])
        entries: dict[str, tk.Entry | ttk.Combobox] = {}
        for fn in prim_fields:
            fname = fn[1] if isinstance(fn, tuple) and len(fn) == 2 else fn
            if fname in ("CLIENTE_ID", "PASSWORD_HASH", "PASSWORD_SALT"):
                continue
            row_f = tk.Frame(form_f, bg=TK_CARD)
            row_f.pack(fill="x", padx=6, pady=1)
            tk.Label(row_f, text=fname, bg=TK_CARD, fg=TK_GOLD,
                     font=FONT_LABEL, width=18, anchor="w").pack(side="left")
            ent = tk.Entry(row_f, bg=TK_INPUT, fg=TK_TEXT,
                           insertbackground=TK_GOLD,
                           font=FONT_BODY, relief="flat", bd=4)
            ent.pack(side="left", fill="x", expand=True, ipady=1)
            if fname == "DATE":
                ent.insert(0, fecha_espanol())
            entries[fname] = ent

        def _guardar_admin_nuevo():
            cid = _get_next_cliente_id()
            tdb_key = target_db_var.get()
            tcfg = DB_CONFIG.get(tdb_key)
            if not tcfg or not tcfg.get("db_file"):
                messagebox.showerror("Error", "Base de datos inválida")
                return
            db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), tcfg["db_file"])
            table = tcfg["table"]
            data = {}
            for fname, ent in entries.items():
                val = ent.get().strip()
                if val:
                    col = perm_field_to_db_col(fname)
                    data[col] = val
            if not data:
                messagebox.showinfo("Sin datos", "No ingresó ningún valor.")
                return
            data["cliente_id"] = cid
            try:
                conn = sqlite3.connect(db_path)
                real_cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
                filtered = _cifrar_cols({k: v for k, v in data.items() if k in real_cols})
                if not filtered:
                    conn.close()
                    messagebox.showerror("Error", "No hay columnas válidas en la base.")
                    return
                names = ", ".join(filtered.keys())
                phs = ", ".join(["?"] * len(filtered))
                conn.execute(f"INSERT INTO {table} ({names}) VALUES ({phs})", list(filtered.values()))
                conn.commit()
                conn.close()
                cid_lbl.config(text=str(cid))
                dialog.update_idletasks()
                messagebox.showinfo("Creado", f"Registro creado en {tcfg['display']} con CLIENTE_ID={cid}")
                dialog.destroy()
                self._consultar_db(self.selected_db, {})
            except Exception as e:
                messagebox.showerror("Error", str(e))

        btn_f = ttk.Frame(form_f, style="Card.TFrame")
        btn_f.pack(pady=10)
        ttk.Button(btn_f, text="GUARDAR", style="Gold.TButton",
                   command=_guardar_admin_nuevo).pack(side="left", padx=6)
        ttk.Button(btn_f, text="CANCELAR", style="Dim.TButton",
                   command=dialog.destroy).pack(side="left", padx=6)

    # ===========================================================
    # ADMIN: Modificar registro (por cliente_id)
    # ===========================================================
    def _modificar_registro_admin(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Modificar Registro — Admin")
        dialog.configure(bg=TK_CARD)
        dialog.transient(self.root)
        dialog.grab_set()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        dw, dh = 700, 600
        x, y = (sw - dw) // 2, (sh - dh) // 2
        dialog.geometry(f"{dw}x{dh}+{x}+{y}")

        main = ttk.Frame(dialog, style="Card.TFrame")
        main.pack(fill="both", expand=True, padx=8, pady=8)

        ttk.Label(main, text="MODIFICAR REGISTRO EXISTENTE (Admin)",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).pack(pady=(4, 2))

        # CLIENTE_ID entry
        row_cid = tk.Frame(main, bg=TK_CARD)
        row_cid.pack(fill="x", padx=6, pady=4)
        tk.Label(row_cid, text="CLIENTE_ID", bg=TK_CARD, fg=TK_GOLD,
                 font=FONT_LABEL, width=18, anchor="w").pack(side="left")
        cid_ent = tk.Entry(row_cid, bg=TK_INPUT, fg=TK_TEXT,
                           insertbackground=TK_GOLD, font=FONT_BODY, relief="flat", bd=4)
        cid_ent.pack(side="left", fill="x", expand=True, ipady=1)

        # DB selector
        row_db = tk.Frame(main, bg=TK_CARD)
        row_db.pack(fill="x", padx=6, pady=2)
        tk.Label(row_db, text="BASE DE DATOS", bg=TK_CARD, fg=TK_GOLD,
                 font=FONT_LABEL, width=18, anchor="w").pack(side="left")
        target_db_var = tk.StringVar(value="staging.db")
        for dk in PRIMARY_DBS:
            disp = DB_CONFIG[dk]["display"]
            tk.Radiobutton(row_db, text=disp, variable=target_db_var, value=dk,
                           bg=TK_CARD, fg=TK_TEXT, selectcolor=TK_GOLD,
                           activebackground=TK_CARD, activeforeground=TK_GOLD,
                           font=FONT_BODY).pack(side="left", padx=4)

        # CARGAR button
        load_f = ttk.Frame(main, style="Card.TFrame")
        load_f.pack(pady=4)

        # Scrollable area for fields (hidden until loaded)
        outer = ttk.Frame(main, style="Card.TFrame")
        can = tk.Canvas(outer, bg=TK_CARD, highlightthickness=0, height=360)
        vbar = ttk.Scrollbar(outer, orient="vertical", command=can.yview)
        hbar = ttk.Scrollbar(outer, orient="horizontal", command=can.xview)
        form_f = ttk.Frame(can, style="Card.TFrame")
        def _upd_scr2(event=None):
            can.configure(scrollregion=can.bbox("all"))
        form_f.bind("<Configure>", _upd_scr2)
        can.create_window((0, 0), window=form_f, anchor="nw")
        can.configure(yscrollcommand=vbar.set, xscrollcommand=hbar.set)

        entries: dict[str, tk.Entry] = {}
        current_row: dict | None = None

        def _cargar():
            nonlocal current_row
            cid_str = cid_ent.get().strip()
            if not cid_str:
                messagebox.showwarning("Campo requerido", "Ingrese un CLIENTE_ID")
                return
            try:
                cid = int(cid_str)
            except ValueError:
                messagebox.showerror("Error", "CLIENTE_ID debe ser un número")
                return

            # Buscar en todas las DBs primarias y auto‑seleccionar la que tenga el registro
            found_db_key = None
            found_row = None
            for dk in PRIMARY_DBS:
                tcfg = DB_CONFIG.get(dk)
                if not tcfg or not tcfg.get("db_file"):
                    continue
                db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), tcfg["db_file"])
                table = tcfg["table"]
                try:
                    conn = sqlite3.connect(db_path)
                    conn.row_factory = sqlite3.Row
                    row = conn.execute(
                        f"SELECT * FROM {table} WHERE cliente_id=?", (cid,)
                    ).fetchone()
                    conn.close()
                    if row:
                        found_db_key = dk
                        found_row = dict(row)
                        break
                except Exception:
                    continue

            if not found_row:
                messagebox.showinfo("No encontrado",
                                    f"No existe ningún registro con CLIENTE_ID={cid} "
                                    f"en staging.db, final.db ni clientes.db")
                return
            current_row = found_row
            target_db_var.set(found_db_key)

            # Clear and rebuild form_f
            form_f.pack_forget()
            for w in form_f.winfo_children():
                w.destroy()
            entries.clear()

            perm_group = tcfg.get("perm_group", "primarias")
            field_list = DB_FIELDS_ORDERED.get(perm_group, [])
            for fn in field_list:
                fname = fn[1] if isinstance(fn, tuple) and len(fn) == 2 else fn
                if fname in ("PASSWORD_HASH", "PASSWORD_SALT"):
                    continue
                row_f = tk.Frame(form_f, bg=TK_CARD)
                row_f.pack(fill="x", padx=6, pady=1)
                tk.Label(row_f, text=fname, bg=TK_CARD, fg=TK_GOLD,
                         font=FONT_LABEL, width=18, anchor="w").pack(side="left")
                col = perm_field_to_db_col(fname)
                val = str(current_row.get(col, "") or "")
                if fname == "CLIENTE_ID":
                    lbl = tk.Label(row_f, text=val, bg=TK_INPUT, fg=TK_TEXT_DIM,
                                   font=FONT_BODY, relief="flat", bd=4, padx=4)
                    lbl.pack(side="left", padx=2, ipady=1)
                else:
                    ent = tk.Entry(row_f, bg=TK_INPUT, fg=TK_TEXT,
                                   insertbackground=TK_GOLD,
                                   font=FONT_BODY, relief="flat", bd=4)
                    ent.pack(side="left", fill="x", expand=True, ipady=1)
                    ent.insert(0, val)
                    entries[fname] = ent

            form_f.pack(fill="both", expand=True, padx=4, pady=4)

        ttk.Button(load_f, text="CARGAR REGISTRO", style="Gold.TButton",
                   command=_cargar).pack(pady=2)

        def _guardar_admin_mod():
            if current_row is None:
                messagebox.showinfo("Sin datos", "Primero cargue un registro.")
                return
            if not entries:
                messagebox.showinfo("Sin datos editables", "No hay campos que modificar.")
                return
            tdb_key = target_db_var.get()
            tcfg = DB_CONFIG.get(tdb_key)
            if not tcfg or not tcfg.get("db_file"):
                return
            db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), tcfg["db_file"])
            table = tcfg["table"]
            cid = current_row["cliente_id"]
            updates = {}
            for fname, ent in entries.items():
                val = ent.get().strip()
                if val:
                    col = perm_field_to_db_col(fname)
                    updates[col] = val
            if not updates:
                messagebox.showinfo("Sin cambios", "No ingresó ningún valor nuevo.")
                return
            try:
                conn = sqlite3.connect(db_path)
                real_cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
                filtered = _cifrar_cols({k: v for k, v in updates.items() if k in real_cols})
                if not filtered:
                    conn.close()
                    messagebox.showerror("Error", "No hay columnas válidas.")
                    return
                sc = ", ".join(f"{c}=?" for c in filtered)
                conn.execute(f"UPDATE {table} SET {sc} WHERE cliente_id=?",
                             list(filtered.values()) + [cid])
                conn.commit()
                conn.close()
                messagebox.showinfo("Actualizado",
                                    f"Registro CLIENTE_ID={cid} actualizado en {tcfg['display']}")
                dialog.destroy()
                self._consultar_db(self.selected_db, {})
            except Exception as e:
                messagebox.showerror("Error", str(e))

        # Pack canvas area
        can.pack(side="left", fill="both", expand=True)
        vbar.pack(side="right", fill="y")
        hbar.pack(side="bottom", fill="x")
        outer.pack(fill="both", expand=True, padx=6, pady=4)

        btn_f = ttk.Frame(main, style="Card.TFrame")
        btn_f.pack(pady=8)
        ttk.Button(btn_f, text="GUARDAR CAMBIOS", style="Gold.TButton",
                   command=_guardar_admin_mod).pack(side="left", padx=6)
        ttk.Button(btn_f, text="CANCELAR", style="Dim.TButton",
                   command=dialog.destroy).pack(side="left", padx=6)

    def _mostrar_resultados_guardado(self, resolved: list[tuple[int, str]],
                                      sec_fields: list[str]):
        """Show saved records with secondary fields merged."""
        if not resolved:
            return
        emails = [e for _, e in resolved]
        result_records = []
        # Re-fetch from ALL selected primary DBs
        for db_key in getattr(self, 'selected_dbs', [self.selected_db]):
            if db_key not in PRIMARY_DBS:
                continue
            pcfg = DB_CONFIG.get(db_key)
            if not pcfg or not pcfg.get("db_file"):
                continue
            pconn = get_db_connection(pcfg)
            if not pconn:
                continue
            try:
                table = pcfg["table"]
                real_cols = {r[1] for r in pconn.execute(f"PRAGMA table_info({table})").fetchall()}
                all_cols = [c for c in real_cols]
                col_list = ", ".join(f'"{c}"' for c in all_cols)
                ph = ", ".join(["?"] * len(emails))
                rows = pconn.execute(
                    f"SELECT {col_list} FROM {table} WHERE LOWER(email) IN ({ph})",
                    [e.lower() for e in emails]
                ).fetchall()
                pconn.close()
                for row in rows:
                    rec = {k.upper(): v for k, v in zip(all_cols, row)}
                    rec["ORIGEN_DB"] = pcfg["display"]
                    result_records.append(rec)
            except Exception:
                pconn.close()
                continue
        if not result_records:
            return
        # Merge secondary fields
        for db_key in SECONDARY_DBS:
            if db_key not in getattr(self, 'selected_dbs', [self.selected_db]):
                continue
            scfg = DB_CONFIG.get(db_key)
            if not scfg or not scfg.get("db_file"):
                continue
            sconn = get_db_connection(scfg)
            if not sconn:
                continue
            try:
                stable = scfg["table"]
                sreal = {r[1] for r in sconn.execute(f"PRAGMA table_info({stable})").fetchall()}
                if "email" not in sreal:
                    sconn.close()
                    continue
                s_cols = [(fn, perm_field_to_db_col(fn)) for fn in sec_fields
                          if perm_field_to_db_col(fn) in sreal]
                if not s_cols:
                    sconn.close()
                    continue
                s_col_str = ", ".join(f'"{c}"' for _, c in s_cols)
                ph2 = ", ".join(["?"] * len(emails))
                srows = sconn.execute(
                    f"SELECT email, {s_col_str} FROM {stable} WHERE LOWER(email) IN ({ph2})",
                    [e.lower() for e in emails]
                ).fetchall()
                sconn.close()
                sec_by_email = {}
                for sr in srows:
                    se = (sr[0] or "").strip().lower()
                    if se:
                        sec_by_email[se] = sr
                for rec in result_records:
                    re = (rec.get("EMAIL") or "").strip().lower()
                    if re in sec_by_email:
                        sr = sec_by_email[re]
                        for idx, (fn, _) in enumerate(s_cols):
                            val = sr[idx + 1] if idx + 1 < len(sr) else None
                            if val is not None:
                                rec[fn] = val
            except Exception:
                sconn.close()
                continue
        # Show results
        self.accumulated_records = result_records
        self._mostrar_resultados_view(result_records, sec_fields)

    def _mostrar_resultados_view(self, records: list[dict], sec_fields: list[str]):
        """Display saved records with all fields in a scrollable horizontal table."""
        self._clear_root()
        self.root.title("Resultados — Campos Guardados")
        self.root.geometry("1000x700")
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - 1000) // 2
        y = (sh - 700) // 2
        self.root.geometry(f"1000x700+{x}+{y}")

        main = ttk.Frame(self.root, style="TFrame")
        main.pack(fill="both", expand=True, padx=8, pady=8)
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=1)

        card = ttk.Frame(main, style="Card.TFrame")
        card.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        card.grid_rowconfigure(3, weight=1)
        card.grid_columnconfigure(0, weight=1)

        ttk.Label(card, text="Registros Guardados — Vista Completa",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).grid(
            row=0, column=0, pady=(6, 2))
        role_disp = ROLE_DISPLAY.get(self.selected_role, self.selected_role.upper())
        ttk.Label(card, text=f"Usuario: {self.auth_nombre} {self.auth_apellido} — {role_disp}",
                  style="CardSubtitle.TLabel").grid(row=1, column=0, pady=(0, 2))

        ttk.Label(card, text=f"{len(records)} registro(s) actualizado(s)",
                  style="CardSubtitle.TLabel").grid(row=2, column=0, pady=(0, 4))

        # Scrollable table with horizontal + vertical scroll
        outer = ttk.Frame(card, style="Card.TFrame")
        outer.grid(row=3, column=0, sticky="nsew", padx=6, pady=4)
        outer.grid_rowconfigure(0, weight=1)
        outer.grid_columnconfigure(0, weight=1)

        can = tk.Canvas(outer, bg=TK_CARD, highlightthickness=0)
        vbar = ttk.Scrollbar(outer, orient="vertical", command=can.yview)
        hbar = ttk.Scrollbar(outer, orient="horizontal", command=can.xview)
        inner = ttk.Frame(can, style="Card.TFrame")

        inner.bind("<Configure>", lambda e: can.configure(scrollregion=can.bbox("all")))
        can.create_window((0, 0), window=inner, anchor="nw")
        can.configure(yscrollcommand=vbar.set, xscrollcommand=hbar.set)

        can.grid(row=0, column=0, sticky="nsew")
        vbar.grid(row=0, column=1, sticky="ns")
        hbar.grid(row=1, column=0, sticky="ew")

        # Collect display fields
        display_fields = ["EMAIL"]
        for fn in sec_fields:
            if fn not in display_fields:
                display_fields.append(fn)
        for tf in self.TRACKING_FIELDS:
            if tf in records[0] and tf not in display_fields:
                display_fields.append(tf)
        checked = [fn for fn, (var_, _) in getattr(self, '_filter_widgets', {}).items() if var_.get()]
        for fn in checked:
            if fn not in display_fields:
                display_fields.append(fn)
        display_fields = _sort_display_fields(display_fields)

        col_widths = _calc_col_widths(display_fields, records, min_width=10, max_width=30)

        # Header
        hdr_frame = ttk.Frame(inner, style="Card.TFrame")
        hdr_frame.pack(fill="x")
        num_lbl = tk.Label(hdr_frame, text="#", bg=TK_INPUT, fg=TK_GOLD,
                           font=FONT_MONO, width=4, anchor="center")
        num_lbl.pack(side="left", padx=1, ipady=3)
        for fname in display_fields:
            w = col_widths.get(fname, 18)
            lbl = tk.Label(hdr_frame, text=fname[:w], bg=TK_INPUT, fg=TK_GOLD,
                           font=FONT_MONO, width=w, anchor="w")
            lbl.pack(side="left", padx=1, ipady=3)

        sep = tk.Frame(inner, bg=TK_GOLD, height=1)
        sep.pack(fill="x", padx=4, pady=2)

        for idx, rec in enumerate(records):
            bg = TK_ROW_EVEN if idx % 2 == 0 else TK_ROW_ODD
            rf = tk.Frame(inner, bg=bg)
            rf.pack(fill="x", padx=6, pady=1)
            tk.Label(rf, text=str(idx + 1), bg=bg, fg=TK_TEXT,
                     font=FONT_MONO, width=4, anchor="center").pack(side="left", padx=1)
            for fname in display_fields:
                val = rec.get(fname, "")
                w = col_widths.get(fname, 18)
                val_str = str(val)[:w] if val else ""
                tk.Label(rf, text=val_str, bg=bg, fg=TK_TEXT,
                         font=FONT_MONO, width=w, anchor="w").pack(side="left", padx=1)

        # Buttons
        btn_f = ttk.Frame(card, style="Card.TFrame")
        btn_f.grid(row=4, column=0, pady=8)
        ttk.Button(btn_f, text="CONTINUAR A LISTADO FINAL", style="Gold.TButton",
                   command=lambda: self._mostrar_resultados_tkinter4(records)).pack(side="left", padx=4)
        ttk.Button(btn_f, text="VOLVER A REGISTROS", style="Dim.TButton",
                   command=lambda: self._volver_a_registros(records)).pack(side="left", padx=4)

    def _volver_a_registros(self, records: list[dict]):
        cur_filters = {}
        for fname_, (var_, ent_) in list(getattr(self, '_filter_widgets', {}).items()):
            try:
                val_ = ent_.get().strip()
                if val_:
                    cur_filters[fname_] = val_
            except Exception:
                continue
        target = self.selected_db
        if target not in PRIMARY_DBS:
            sel = getattr(self, 'selected_dbs', [])
            target = next((db for db in sel if db in PRIMARY_DBS), PRIMARY_DBS[0])
        try:
            self._consultar_db(target, cur_filters)
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo volver a registros:\n{e}")

    def _mostrar_resultados_tkinter4(self, records: list[dict]):
        self.accumulated_records = records
        # Set up tk2 check vars so tkinter4 works
        self._tk2_check_vars = [(tk.BooleanVar(value=True), rec) for rec in records]
        self.selected_records = records
        self._mostrar_tkinter4()

    # ===========================================================
    # GUARDAR REGISTRO (desde tkinter3)
    # ===========================================================
    def _guardar_registro(self, record: dict, entries: dict,
                           dialog: tk.Toplevel | None = None):
        cfg = DB_CONFIG.get(self.selected_db)
        if not cfg:
            return

        data = {}
        has_value = False
        for fn, entry in entries.items():
            if isinstance(entry, tk.Entry) and entry.cget("state") != "disabled":
                col = perm_field_to_db_col(fn)
                val = entry.get().strip()
                # Preserve original value if empty and field was pre-filled
                if not val and record.get(fn):
                    val = record[fn]
                data[col] = val
                if val:
                    has_value = True

        conn = get_db_connection(cfg)
        if not conn:
            return

        # Schema-aware tracking fields
        full_name = f"{self.auth_nombre} {self.auth_apellido}".strip()
        db_display = cfg.get("display", self.selected_db)
        now_str = fecha_espanol()
        full_ts = fecha_espanol_completa()
        table = cfg["table"]
        real_cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if "fecha" in real_cols:
            data.setdefault("fecha", full_ts)
        if "date" in real_cols:
            data.setdefault("date", now_str)
        if "origen_db" in real_cols:
            data.setdefault("origen_db", db_display)
        if "usuario" in real_cols:
            data.setdefault("usuario", full_name)
        if "usuario_db" in real_cols:
            data.setdefault("usuario_db", full_name)
        if "rol" in real_cols:
            data.setdefault("rol", self.selected_role)
        elif "rol_ingreso" in real_cols:
            data.setdefault("rol_ingreso", self.selected_role)
        if "fuente" in real_cols:
            data.setdefault("fuente", "web")

        if not has_value:
            messagebox.showinfo("Sin datos",
                                "No ingresó ningún valor.\n"
                                "No hay nada que guardar.")
            conn.close()
            return

        data = _cifrar_cols(data)
        try:
            _ensure_fecha(conn, cfg["table"])
            email_val = (data.get("email") or record.get("EMAIL") or "").strip().lower()
            if email_val:
                set_clause = ", ".join(f"{c} = ?" for c in data if c != "email")
                params = [v for c, v in data.items() if c != "email"]
                params.append(email_val)
                conn.execute(
                    f"UPDATE {cfg['table']} SET {set_clause} WHERE email = ?",
                    params)
            else:
                cols = ", ".join(data.keys())
                placeholders = ", ".join(["?"] * len(data))
                conn.execute(
                    f"INSERT OR REPLACE INTO {cfg['table']} ({cols}) VALUES ({placeholders})",
                    list(data.values()))
            conn.commit()
            conn.close()
            messagebox.showinfo("Guardado", "Registro actualizado correctamente.")
            if dialog:
                dialog.destroy()
            # Refresh records
            cfg = DB_CONFIG.get(self.selected_db)
            if cfg:
                self.current_records = fetch_records(cfg, {self.selected_role},
                                                      user_name=f"{self.auth_nombre} {self.auth_apellido}".strip())
        except Exception as e:
            conn.close()
            messagebox.showerror("Error", f"No se pudo guardar:\n{e}")

    # ===========================================================
    # SELECCIÓN DE CAMPOS — Todos los campos habilitados para el rol
    # ===========================================================
    def _mostrar_seleccion_campos(self):
        self._clear_root()
        self.root.geometry("700x600")
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - 700) // 2
        y = (sh - 600) // 2
        self.root.geometry(f"700x600+{x}+{y}")

        main = ttk.Frame(self.root, style="TFrame")
        main.pack(fill="both", expand=True, padx=10, pady=10)
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=1)

        card = ttk.Frame(main, style="Card.TFrame")
        card.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        card.grid_rowconfigure(3, weight=1)
        card.grid_columnconfigure(0, weight=1)

        primary_show = " · ".join(
            DB_CONFIG[db]["display"] for db in PRIMARY_DBS if db in self.selected_dbs
        ) if any(db in self.selected_dbs for db in PRIMARY_DBS) else ""
        secondary_show = " + ".join(
            DB_CONFIG.get(db, {}).get("display", "") for db in self.selected_dbs
            if db in SECONDARY_DBS)
        parts = [p for p in (primary_show, secondary_show) if p]
        db_title = " — ".join(parts) if parts else ""
        ttk.Label(card, text=f"Seleccione campos — {db_title}",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).grid(
            row=0, column=0, pady=(8, 2))
        role_disp = ROLE_DISPLAY.get(self.selected_role, self.selected_role.upper())
        ttk.Label(card, text=f"Usuario: {self.auth_nombre} {self.auth_apellido} — {role_disp}",
                  style="CardSubtitle.TLabel").grid(row=1, column=0, pady=(0, 2))
        now_dt = datetime.now()
        mes = MESES_ES[now_dt.month - 1]
        date_str = f"{now_dt.day} {mes} {now_dt.year} {now_dt.hour} {now_dt.minute} {now_dt.second}"
        ttk.Label(card, text=f"DATE: {date_str}",
                  style="CardSubtitle.TLabel").grid(row=2, column=0, pady=(0, 4))

        # Collect all permitted fields for this role across all selected DBs
        all_permitted = set()
        for db_key in self.selected_dbs:
            cfg = DB_CONFIG.get(db_key)
            if not cfg:
                continue
            pg = cfg["perm_group"]
            perms = get_permissions().get(pg, {})
            for fname, fp in perms.items():
                if fname.upper() in ("PASSWORD_HASH", "PASSWORD_SALT"):
                    continue
                read_r = fp.get("read", [])
                create_r = fp.get("create", [])
                if self.selected_role in read_r or self.selected_role in create_r or "*" in read_r or "*" in create_r:
                    all_permitted.add(fname)

        permitted_sorted = sorted(all_permitted)

        # Scrollable checklist
        outer = ttk.Frame(card, style="Card.TFrame")
        outer.grid(row=3, column=0, sticky="nsew", padx=6, pady=4)
        outer.grid_rowconfigure(0, weight=1)
        outer.grid_columnconfigure(0, weight=1)

        can = tk.Canvas(outer, bg=TK_CARD, highlightthickness=0)
        vbar = ttk.Scrollbar(outer, orient="vertical", command=can.yview)
        inner_f = ttk.Frame(can, style="Card.TFrame")
        inner_f.bind("<Configure>", lambda e: can.configure(scrollregion=can.bbox("all")))
        can.create_window((0, 0), window=inner_f, anchor="nw")
        can.configure(yscrollcommand=vbar.set)
        can.grid(row=0, column=0, sticky="nsew")
        vbar.grid(row=0, column=1, sticky="ns")

        self._campo_vars: dict[str, tk.BooleanVar] = {}
        for fname in permitted_sorted:
            var = tk.BooleanVar(value=True)
            self._campo_vars[fname] = var
            row_f = tk.Frame(inner_f, bg=TK_CARD)
            row_f.pack(fill="x", padx=4, pady=1)
            cb = tk.Checkbutton(row_f, variable=var, bg=TK_CARD, fg=TK_BLACK,
                                selectcolor=TK_GOLD, activebackground=TK_CARD,
                                activeforeground=TK_GOLD, font=CHECK_FONT)
            cb.pack(side="left")
            tk.Label(row_f, text=fname, bg=TK_CARD, fg=TK_GOLD,
                     font=FONT_LABEL, anchor="w").pack(side="left", padx=4)

        btn_f = ttk.Frame(card, style="Card.TFrame")
        btn_f.grid(row=4, column=0, pady=8)

        ttk.Button(btn_f, text="CONTINUAR", style="Gold.TButton",
                   command=self._tkinter_seleccion_campos_continuar).pack(side="left", padx=4)
        ttk.Button(btn_f, text="REGRESAR", style="Dim.TButton",
                   command=self._build_main_window).pack(side="left", padx=4)

    def _tkinter_seleccion_campos_continuar(self):
        chosen = [fn for fn, var in self._campo_vars.items() if var.get()]
        if not chosen:
            messagebox.showwarning("Sin campos",
                                    "Debe seleccionar al menos un campo.")
            return
        self._last_checked_fields = chosen
        self._mostrar_tkinter2(chosen)

    # ===========================================================
    # TKINTER 2 — Registros acumulados con VER + casillero
    # ===========================================================
    def _mostrar_tkinter2(self, chosen_fields: list[str] | None = None):
        self._clear_root()
        self.root.geometry("850x700")
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - 850) // 2
        y = (sh - 700) // 2
        self.root.geometry(f"850x700+{x}+{y}")

        main = ttk.Frame(self.root, style="TFrame")
        main.pack(fill="both", expand=True, padx=8, pady=8)
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=1)

        card = ttk.Frame(main, style="Card.TFrame")
        card.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        card.grid_columnconfigure(0, weight=1)

        ttk.Label(card, text="Elija qué registro desea ver con mayor cantidad de campos",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).grid(
            row=0, column=0, pady=(8, 2))
        role_disp = ROLE_DISPLAY.get(self.selected_role, self.selected_role.upper())
        ttk.Label(card, text=f"Usuario: {self.auth_nombre} {self.auth_apellido} — {role_disp}",
                  style="CardSubtitle.TLabel").grid(row=1, column=0, pady=(0, 2))
        now_dt = datetime.now()
        mes = MESES_ES[now_dt.month - 1]
        date_str = f"{now_dt.day} {mes} {now_dt.year} {now_dt.hour} {now_dt.minute} {now_dt.second}"
        ttk.Label(card, text=f"DATE: {date_str}",
                  style="CardSubtitle.TLabel").grid(row=2, column=0, pady=(0, 2))

        n_records = len(self.accumulated_records)
        ttk.Label(card, text=f"{n_records} registro(s) acumulado(s). "
                  "Active la casilla para incluir en lista final.",
                  style="CardSubtitle.TLabel").grid(row=3, column=0, pady=(0, 4))

        # Records list with VER buttons and checkboxes
        can = tk.Canvas(card, bg=TK_CARD, highlightthickness=0)
        vbar = ttk.Scrollbar(card, orient="vertical", command=can.yview)
        list_f = ttk.Frame(can, style="Card.TFrame")

        list_f.bind("<Configure>", lambda e: can.configure(scrollregion=can.bbox("all")))
        can.create_window((0, 0), window=list_f, anchor="nw")
        can.configure(yscrollcommand=vbar.set)

        can.grid(row=4, column=0, sticky="nsew", padx=6, pady=4)
        vbar.grid(row=4, column=1, sticky="ns", pady=4)
        card.grid_rowconfigure(4, weight=1)

        def _mw(ev):
            can.yview_scroll(int(-1*(ev.delta/120)), "units")
        def _mw_up(ev):
            can.yview_scroll(-3, "units")
        def _mw_dn(ev):
            can.yview_scroll(3, "units")
        can.bind("<Enter>", lambda e: (
            can.bind_all("<MouseWheel>", _mw),
            can.bind_all("<Button-4>", _mw_up),
            can.bind_all("<Button-5>", _mw_dn),
        ))
        can.bind("<Leave>", lambda e: (
            can.unbind_all("<MouseWheel>"),
            can.unbind_all("<Button-4>"),
            can.unbind_all("<Button-5>"),
        ))

        # Show records with selected sub-fields
        self._tk2_check_vars: list[tuple[tk.BooleanVar, dict]] = []
        for idx, rec in enumerate(self.accumulated_records):
            bg = TK_ROW_EVEN if idx % 2 == 0 else TK_ROW_ODD
            rf = tk.Frame(list_f, bg=bg)
            rf.pack(fill="x", padx=6, pady=2)

            # Checkbox for final list
            var = tk.BooleanVar(value=False)
            cb = tk.Checkbutton(rf, variable=var, bg=bg,
                                fg=TK_BLACK, selectcolor=TK_GOLD,
                                activebackground=bg, font=("", 8))
            cb.pack(side="left", padx=2)
            self._tk2_check_vars.append((var, rec))

            # Preview fields (chosen_fields limited to 3)
            if chosen_fields:
                preview_fields = chosen_fields[:3]
            else:
                all_k = list(rec.keys())
                preview_fields = [k for k in all_k if k not in ("PASSWORD_HASH", "PASSWORD_SALT", "EMAIL")][:3]
            preview = " | ".join(str(rec.get(f, ""))[:20] for f in preview_fields)
            tk.Label(rf, text=preview, bg=bg, fg=TK_TEXT,
                     font=FONT_SMALL, anchor="w").pack(
                side="left", fill="x", expand=True, padx=4)

            # VER button opens full detail (ALL permitted fields, not just chosen)
            ttk.Button(rf, text="VER", style="Small.TButton",
                       command=lambda r=rec: self._ver_detalle_completo(r)).pack(
                side="right", padx=4)

        # Action buttons
        btn_f = ttk.Frame(card, style="Card.TFrame")
        btn_f.grid(row=5, column=0, columnspan=2, pady=8)

        ttk.Button(btn_f, text="CONTINUAR A LISTADO FINAL", style="Gold.TButton",
                   command=self._mostrar_tkinter4).pack(side="left", padx=4)
        ttk.Button(btn_f, text="REGRESAR A SELECCIÓN", style="Dim.TButton",
                   command=lambda: self._mostrar_seleccion_campos()).pack(side="left", padx=4)

    # ===========================================================
    # TKINTER 3 — Detalle en lista vertical con TODOS los campos permitidos
    # ===========================================================
    def _ver_detalle_completo(self, partial_record: dict):
        """Fetch full record from DB with all permitted fields, then show detail."""
        email = (partial_record.get("EMAIL") or "").strip().lower()
        if not email:
            self._mostrar_tkinter3(partial_record)
            return
        for db_key in self.selected_dbs:
            cfg = DB_CONFIG.get(db_key)
            if not cfg or not cfg.get("db_file"):
                continue
            conn = get_db_connection(cfg)
            if not conn:
                continue
            try:
                cursor = conn.execute(f"PRAGMA table_info({cfg['table']})")
                all_cols = [r[1] for r in cursor.fetchall()]
                if "email" not in all_cols:
                    conn.close()
                    continue
                col_list = ", ".join(f'"{c}"' for c in all_cols)
                cur = conn.execute(f"SELECT {col_list} FROM {cfg['table']} WHERE LOWER(email)=?",
                                   (email,))
                row = cur.fetchone()
                if row:
                    full_rec = dict(zip(all_cols, row))
                    conn.close()
                    self._mostrar_tkinter3(_descifrar_registro(full_rec))
                    return
            except Exception:
                pass
            conn.close()
        self._mostrar_tkinter3(partial_record)

    def _mostrar_tkinter3(self, record: dict):
        record = _descifrar_registro(dict(record))
        self._clear_root()
        self.root.geometry("650x750")
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - 650) // 2
        y = (sh - 750) // 2
        self.root.geometry(f"650x750+{x}+{y}")

        main = ttk.Frame(self.root, style="TFrame")
        main.pack(fill="both", expand=True, padx=8, pady=8)
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=1)

        card = ttk.Frame(main, style="Card.TFrame")
        card.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        card.grid_rowconfigure(3, weight=1)
        card.grid_columnconfigure(0, weight=1)

        # H1: DATE
        now_dt = datetime.now()
        mes = MESES_ES[now_dt.month - 1]
        date_str = f"{now_dt.day} {mes} {now_dt.year} {now_dt.hour} {now_dt.minute} {now_dt.second}"
        ttk.Label(card, text=f"DATE: {date_str}",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).grid(
            row=0, column=0, pady=(8, 4))

        # H2: Usuario
        role_disp = ROLE_DISPLAY.get(self.selected_role, self.selected_role.upper())
        ttk.Label(card, text=f"Usuario: {self.auth_nombre} {self.auth_apellido} — {role_disp}",
                  style="CardSubtitle.TLabel").grid(row=1, column=0, pady=(0, 2))

        # H2: Registro de email
        email_val = record.get("EMAIL", record.get("email", ""))
        ttk.Label(card, text=f"Registro de: {email_val}",
                  style="CardSubtitle.TLabel",
                  font=("EB Garamond", 11, "bold")).grid(row=2, column=0, pady=(0, 6))

        # Scrollable field list
        can = tk.Canvas(card, bg=TK_CARD, highlightthickness=0)
        vbar = ttk.Scrollbar(card, orient="vertical", command=can.yview)
        det_f = ttk.Frame(can, style="Card.TFrame")

        det_f.bind("<Configure>", lambda e: can.configure(scrollregion=can.bbox("all")))
        can.create_window((0, 0), window=det_f, anchor="nw")
        can.configure(yscrollcommand=vbar.set)

        can.grid(row=3, column=0, sticky="nsew", padx=6, pady=4)
        vbar.grid(row=3, column=1, sticky="ns", pady=4)
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(3, weight=1)

        def _mw(ev):
            can.yview_scroll(int(-1*(ev.delta/120)), "units")
        def _mw_up(ev):
            can.yview_scroll(-3, "units")
        def _mw_dn(ev):
            can.yview_scroll(3, "units")
        can.bind("<Enter>", lambda e: (
            can.bind_all("<MouseWheel>", _mw),
            can.bind_all("<Button-4>", _mw_up),
            can.bind_all("<Button-5>", _mw_dn),
        ))
        can.bind("<Leave>", lambda e: (
            can.unbind_all("<MouseWheel>"),
            can.unbind_all("<Button-4>"),
            can.unbind_all("<Button-5>"),
        ))

        # Show ALL permitted fields (not just selected sub-fields) as vertical list
        for fname, val in record.items():
            if fname.upper() in ("PASSWORD_HASH", "PASSWORD_SALT"):
                continue
            perm = self._field_perms.get(fname, "NONE")
            if perm == "NONE":
                continue
            val_str = str(val) if val is not None else ""
            row_f = tk.Frame(det_f, bg=TK_CARD)
            row_f.pack(fill="x", padx=10, pady=2)
            tk.Label(row_f, text=fname, bg=TK_CARD, fg=TK_GOLD,
                     font=FONT_LABEL, width=18, anchor="w").pack(side="left")
            tk.Label(row_f, text=val_str if val_str else "—",
                     bg=TK_CARD, fg=TK_TEXT,
                     font=FONT_BODY, anchor="w").pack(
                side="left", fill="x", expand=True, padx=(4, 0))

        # Back button
        btn_f = ttk.Frame(card, style="Card.TFrame")
        btn_f.grid(row=4, column=0, columnspan=2, pady=8)
        ttk.Button(btn_f, text="REGRESAR A LISTADO", style="Gold.TButton",
                   command=lambda: self._mostrar_tkinter2(
                       getattr(self, '_last_checked_fields', None))
                   ).pack(side="left", padx=4)

    # ===========================================================
    # Finalizar selección: merge secondary fields + mostrar tabla
    # ===========================================================
    def _tkinter1_finalizar(self):
        checked_recs = [
            rec for var, rec in getattr(self, '_tk2_check_vars', [])
            if var.get()
        ]
        if not checked_recs:
            messagebox.showwarning("Sin registros",
                                    "No hay registros acumulados para mostrar.")
            return
        # Merge secondary DB fields (ventas, promotion, servclient) by email
        self._merge_secondary_fields(checked_recs)
        self._mostrar_tkinter4()

    def _merge_secondary_fields(self, records: list[dict]):
        for db_key in SECONDARY_DBS:
            cfg = DB_CONFIG.get(db_key)
            if not cfg or db_key not in self.selected_dbs:
                continue
            fpath = os.path.join(os.path.dirname(__file__), cfg["db_file"])
            if not os.path.exists(fpath):
                continue
            conn = get_db_connection(cfg)
            if not conn:
                continue
            table = cfg["table"]
            try:
                real_cols = {r[1] for r in conn.execute(
                    f"PRAGMA table_info({table})").fetchall()}
            except Exception:
                conn.close()
                continue
            perm_group = cfg["perm_group"]
            perms = get_permissions().get(perm_group, {})
            role_set = {self.selected_role}
            secondary_cols = []
            for fn, fp in perms.items():
                read_r = fp.get("read", [])
                create_r = fp.get("create", [])
                if fn.upper() in ("PASSWORD_HASH", "PASSWORD_SALT"):
                    continue
                col = perm_field_to_db_col(fn)
                if col not in real_cols:
                    continue
                for r in role_set:
                    if r in read_r or r in create_r or "*" in read_r or "*" in create_r:
                        secondary_cols.append((fn, col))
                        break
            if not secondary_cols:
                conn.close()
                continue
            # Fetch by email for each record
            emails = [(rec.get("EMAIL") or "").strip().lower() for rec in records]
            email_list = [e for e in emails if e]
            if not email_list:
                conn.close()
                continue
            placeholders = ",".join("?" for _ in email_list)
            col_names = ", ".join(col for _, col in secondary_cols)
            # Guardar si la tabla tiene columna email
            if "email" not in real_cols:
                conn.close()
                continue
            try:
                cursor = conn.execute(
                    f"SELECT email, {col_names} FROM {table} "
                    f"WHERE LOWER(email) IN ({placeholders})",
                    email_list
                )
                secondary_rows = cursor.fetchall()
            except Exception:
                conn.close()
                continue
            conn.close()
            # Build lookup by email
            sec_by_email = {}
            for srow in secondary_rows:
                se = (srow[0] or "").strip().lower()
                if se:
                    sec_by_email[se] = srow
            # Merge into records
            for rec in records:
                rec_email = (rec.get("EMAIL") or "").strip().lower()
                if rec_email in sec_by_email:
                    srow = sec_by_email[rec_email]
                    for idx, (fn, col) in enumerate(secondary_cols):
                        val = srow[idx + 1] if idx + 1 < len(srow) else None
                        if val is not None:
                            rec[fn] = val

    # ===========================================================
    # TKINTER 4 — Listado final de registros marcados
    # ===========================================================
    def _mostrar_tkinter4(self):
        # Collect records where checkbox was activated
        checked_recs = [
            rec for var, rec in getattr(self, '_tk2_check_vars', [])
            if var.get()
        ]
        if not checked_recs:
            messagebox.showwarning("Sin selección",
                                    "No seleccionó ningún registro con el casillero.")
            return

        if not messagebox.askyesno("Listado final",
                                    f"¿Desea ver el listado de los {len(checked_recs)} "
                                    "registros marcados?"):
            return

        self._clear_root()
        self.root.geometry("1200x700")
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - 1200) // 2
        y = (sh - 700) // 2
        self.root.geometry(f"1200x700+{x}+{y}")

        main = ttk.Frame(self.root, style="TFrame")
        main.pack(fill="both", expand=True, padx=8, pady=8)
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=1)

        card = ttk.Frame(main, style="Card.TFrame")
        card.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        card.grid_rowconfigure(3, weight=1)
        card.grid_columnconfigure(0, weight=1)

        ttk.Label(card, text="Listado de Registros Marcados",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).grid(
            row=0, column=0, pady=(6, 2))
        role_disp = ROLE_DISPLAY.get(self.selected_role, self.selected_role.upper())
        ttk.Label(card, text=f"Usuario: {self.auth_nombre} {self.auth_apellido} — {role_disp}",
                  style="CardSubtitle.TLabel").grid(row=1, column=0, pady=(0, 2))
        now_dt = datetime.now()
        mes = MESES_ES[now_dt.month - 1]
        date_str = f"{now_dt.day} {mes} {now_dt.year} {now_dt.hour} {now_dt.minute} {now_dt.second}"
        ttk.Label(card, text=f"DATE: {date_str}",
                  style="CardSubtitle.TLabel").grid(row=2, column=0, pady=(0, 2))

        # --- Scrollable table ---
        can = tk.Canvas(card, bg=TK_CARD, highlightthickness=0)
        vbar = ttk.Scrollbar(card, orient="vertical", command=can.yview)
        hbar = ttk.Scrollbar(card, orient="horizontal", command=can.xview)
        list_f = ttk.Frame(can, style="Card.TFrame")

        list_f.bind("<Configure>", lambda e: can.configure(scrollregion=can.bbox("all")))
        can.create_window((0, 0), window=list_f, anchor="nw")
        can.configure(yscrollcommand=vbar.set, xscrollcommand=hbar.set)

        can.grid(row=3, column=0, sticky="nsew", padx=6, pady=4)
        vbar.grid(row=3, column=1, sticky="ns", pady=4)
        hbar.grid(row=4, column=0, sticky="ew", padx=6)

        def _mw(ev):
            can.yview_scroll(int(-1*(ev.delta/120)), "units")
        def _mw_up(ev):
            can.yview_scroll(-3, "units")
        def _mw_dn(ev):
            can.yview_scroll(3, "units")
        can.bind("<Enter>", lambda e: (
            can.bind_all("<MouseWheel>", _mw),
            can.bind_all("<Button-4>", _mw_up),
            can.bind_all("<Button-5>", _mw_dn),
        ))
        can.bind("<Leave>", lambda e: (
            can.unbind_all("<MouseWheel>"),
            can.unbind_all("<Button-4>"),
            can.unbind_all("<Button-5>"),
        ))

        # --- Set view fields from filter checkboxes ---
        checked_filter_fields = [fn for fn, (var, _) in self._filter_widgets.items() if var.get()]
        self._tk4_view_fields = checked_filter_fields[:]

        # --- Separator ---
        tk.Frame(list_f, bg=TK_GOLD, height=1).pack(fill="x", padx=4, pady=2)

        # --- Table ---
        q_f = tk.Frame(list_f, bg=TK_CARD)
        q_f.pack(fill="x", padx=6, pady=(4, 6))
        def _on_s():
            self._mostrar_config_campos()
        def _on_n():
            q_f.pack_forget()
        tk.Label(q_f, text="¿Marca y ordena los checkboxes de los campos que desea ver para cada registro? ",
                 bg=TK_CARD, fg=TK_GOLD, font=FONT_LABEL, anchor="w").pack(side="left")
        btn_s = tk.Button(q_f, text="S", bg=TK_GOLD, fg=TK_BLACK,
                          font=FONT_BODY, width=3, relief="flat", cursor="hand2",
                          command=_on_s)
        btn_s.pack(side="left")
        btn_n = tk.Button(q_f, text="N", bg=TK_INPUT, fg=TK_TEXT_DIM,
                          font=FONT_BODY, width=3, relief="flat", cursor="hand2",
                          command=_on_n)
        btn_n.pack(side="left")
        checked_filter_fields = [fn for fn, (var, _) in self._filter_widgets.items() if var.get()]
        all_fields = checked_filter_fields[:]
        if checked_recs:
            for tf in self.TRACKING_FIELDS:
                if tf in checked_recs[0] and tf not in all_fields:
                    all_fields.append(tf)
        all_fields = [f for f in all_fields if f != "ORIGEN_DB"]
        all_fields = _sort_display_fields(all_fields)

        col_widths = _calc_col_widths(all_fields, checked_recs, min_width=12)
        if "DATE" in all_fields:
            date_lens = []
            for r in checked_recs:
                raw = r.get("DATE", "")
                if raw:
                    try:
                        dt = datetime.strptime(str(raw)[:10], "%Y-%m-%d")
                        date_lens.append(len(fecha_espanol(dt)))
                    except (ValueError, TypeError):
                        date_lens.append(len(str(raw)))
            max_date = max(date_lens) if date_lens else 14
            col_widths["DATE"] = max(12, min(40, max_date + 2))

        num_w = max(2, len(str(len(checked_recs))) + 1)

        def _make_vsep(parent, bg_color):
            return tk.Frame(parent, bg=TK_TEXT_DIM, width=1)

        hdr = ttk.Frame(list_f, style="Card.TFrame")
        hdr.pack(fill="x")
        ttk.Button(hdr, text="VER", style="Small.TButton",
                   state="disabled").pack(side="left", padx=1)
        _make_vsep(hdr, TK_INPUT).pack(side="left", fill="y", padx=0)
        num_lbl = tk.Label(hdr, text="#", bg=TK_INPUT, fg=TK_GOLD,
                           font=FONT_MONO, width=num_w, anchor="center")
        num_lbl.pack(side="left", padx=1, ipady=3)
        _make_vsep(hdr, TK_INPUT).pack(side="left", fill="y", padx=0)
        for fname in all_fields:
            w = col_widths.get(fname, 22)
            lbl = tk.Label(hdr, text=fname[:w], bg=TK_INPUT, fg=TK_GOLD,
                           font=FONT_MONO, width=w, anchor="w")
            lbl.pack(side="left", padx=1, ipady=3)
            _make_vsep(hdr, TK_INPUT).pack(side="left", fill="y", padx=0)

        sep = tk.Frame(list_f, bg=TK_GOLD, height=1)
        sep.pack(fill="x", padx=4, pady=2)

        for idx, rec in enumerate(checked_recs):
            bg = TK_ROW_EVEN if idx % 2 == 0 else TK_ROW_ODD
            rf = tk.Frame(list_f, bg=bg)
            rf.pack(fill="x", padx=6, pady=1)

            ttk.Button(rf, text="VER", style="Small.TButton",
                       command=lambda r=rec: self._tkinter4_ver_lista(
                           r, list(self._tk4_view_fields or []))).pack(
                side="left", padx=1)
            _make_vsep(rf, bg).pack(side="left", fill="y", padx=0)
            tk.Label(rf, text=str(idx + 1), bg=bg, fg=TK_TEXT,
                     font=FONT_MONO, width=num_w, anchor="center").pack(side="left", padx=1)
            _make_vsep(rf, bg).pack(side="left", fill="y", padx=0)
            for fname in all_fields:
                val = rec.get(fname, "")
                w = col_widths.get(fname, 22)
                if fname == "DATE":
                    try:
                        val_str = fecha_espanol(datetime.strptime(str(val)[:10], "%Y-%m-%d"))
                    except (ValueError, TypeError):
                        val_str = str(val)[:w] if val else ""
                else:
                    val_str = str(val)[:w] if val else ""
                tk.Label(rf, text=val_str, bg=bg, fg=TK_TEXT,
                         font=FONT_MONO, width=w, anchor="w").pack(side="left", padx=1)
                _make_vsep(rf, bg).pack(side="left", fill="y", padx=0)

        # Download buttons
        btn_f = ttk.Frame(card, style="Card.TFrame")
        btn_f.grid(row=5, column=0, columnspan=2, pady=8)

        ttk.Button(btn_f, text="DESCARGAR XLSX", style="Gold.TButton",
                   command=lambda: self._descargar("xlsx", checked_recs)).pack(side="left", padx=4)
        ttk.Button(btn_f, text="DESCARGAR PDF", style="Gold.TButton",
                   command=lambda: self._descargar("pdf", checked_recs)).pack(side="left", padx=4)
        ttk.Button(btn_f, text="DESCARGAR DOCX", style="Gold.TButton",
                   command=lambda: self._descargar("docx", checked_recs)).pack(side="left", padx=4)
        ttk.Button(btn_f, text="DESCARGAR TXT", style="Gold.TButton",
                   command=lambda: self._descargar("txt", checked_recs)).pack(side="left", padx=4)
        ttk.Button(btn_f, text="ENVIAR POR EMAIL", style="Gold.TButton",
                   command=lambda: self._enviar_reporte_email(checked_recs)).pack(side="left", padx=4)
        if self.selected_role in ("admin", "promotor", "delivery"):
            ttk.Button(btn_f, text="RECORRIDO", style="Gold.TButton",
                       command=self._recorrido).pack(side="left", padx=4)
        ttk.Button(btn_f, text="REGRESAR A INGRESO", style="Dim.TButton",
                   command=self._build_main_window).pack(side="left", padx=4)

    def _mostrar_config_campos(self):
        win = tk.Toplevel(self.root)
        win.title("Configurar campos")
        win.geometry("700x600")
        win.configure(bg=TK_CARD)
        win.transient(self.root)
        win.grab_set()

        permitted = sorted(
            fn for fn, perm in self._field_perms.items()
            if perm in ("READ", "CREATE")
            and fn not in ("PASSWORD_HASH", "PASSWORD_SALT", "FECHA", "ORIGEN_DB")
        )
        if self._tk4_view_fields is None:
            self._tk4_view_fields = list(permitted)

        ttk.Label(win, text="Puedes seleccionar campos y ordenarlos",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).pack(pady=(10, 4))

        main_f = ttk.Frame(win, style="Card.TFrame")
        main_f.pack(fill="both", expand=True, padx=8, pady=4)

        can = tk.Canvas(main_f, bg=TK_CARD, highlightthickness=0)
        vbar = ttk.Scrollbar(main_f, orient="vertical", command=can.yview)
        inner = ttk.Frame(can, style="Card.TFrame")
        inner.bind("<Configure>", lambda e: can.configure(scrollregion=can.bbox("all")))
        can.create_window((0, 0), window=inner, anchor="nw")
        can.configure(yscrollcommand=vbar.set)
        can.pack(side="left", fill="both", expand=True)
        vbar.pack(side="right", fill="y")

        cf_select_all = tk.BooleanVar(value=False)
        cf_top = tk.Frame(inner, bg=TK_CARD)
        cf_top.pack(fill="x", padx=4, pady=(2, 6))
        tk.Checkbutton(cf_top, variable=cf_select_all, bg=TK_CARD, fg=TK_BLACK,
                       selectcolor=TK_GOLD, font=CHECK_FONT).pack(side="left")
        tk.Label(cf_top, text="TODOS", bg=TK_CARD, fg=TK_GOLD,
                 font=FONT_LABEL, anchor="w").pack(side="left", padx=4)

        cf_rows: list[dict] = []
        prev_order = self._tk4_view_fields or permitted
        prev_set = set(prev_order)
        ordered = [f for f in prev_order if f in prev_set] + [f for f in permitted if f not in prev_set]
        for fname in ordered:
            var = tk.BooleanVar(value=fname in prev_set)
            rd = {"name": fname, "var": var}
            rf = tk.Frame(inner, bg=TK_CARD)
            rf.pack(fill="x", padx=4, pady=1)

            tk.Checkbutton(rf, variable=var, bg=TK_CARD, fg=TK_BLACK,
                           selectcolor=TK_GOLD, font=CHECK_FONT).pack(side="left")
            tk.Label(rf, text=fname, bg=TK_CARD, fg=TK_GOLD,
                     font=FONT_LABEL, anchor="w").pack(side="left", padx=4, fill="x", expand=True)

            b_up = tk.Button(rf, text="▲", bg=TK_CARD, fg=TK_GOLD,
                             relief="flat", bd=0, font=("", 10),
                             activebackground=TK_GOLD, activeforeground=TK_BLACK, cursor="hand2")
            b_up.pack(side="right", padx=(0, 2))
            b_dn = tk.Button(rf, text="▼", bg=TK_CARD, fg=TK_GOLD,
                             relief="flat", bd=0, font=("", 10),
                             activebackground=TK_GOLD, activeforeground=TK_BLACK, cursor="hand2")
            b_dn.pack(side="right", padx=2)

            rd["btn_up"] = b_up
            rd["btn_dn"] = b_dn
            rd["frame"] = rf
            cf_rows.append(rd)

        def _cf_swap(i, j):
            if j < 0 or j >= len(cf_rows):
                return
            cf_rows[i], cf_rows[j] = cf_rows[j], cf_rows[i]
            for r in cf_rows:
                r["frame"].pack_forget()
            for r in cf_rows:
                r["frame"].pack(fill="x", padx=4, pady=1)
            _cf_refresh_buttons()
            _cf_update_storage()

        def _cf_refresh_buttons():
            for idx, r in enumerate(cf_rows):
                r["btn_up"].configure(command=lambda i=idx: _cf_swap(i, i - 1))
                r["btn_dn"].configure(command=lambda i=idx: _cf_swap(i, i + 1))

        _cf_refresh_buttons()

        def _cf_toggle_all():
            val = cf_select_all.get()
            for r in cf_rows:
                r["var"].set(val)
            _cf_update_storage()

        cf_select_all.trace_add("write", lambda *_: _cf_toggle_all())

        def _cf_update_storage():
            self._tk4_view_fields = [r["name"] for r in cf_rows if r["var"].get()]

        for r in cf_rows:
            r["var"].trace_add("write", lambda *_, rd=r: _cf_update_storage())

        _cf_update_storage()

        btn_f = ttk.Frame(win, style="Card.TFrame")
        btn_f.pack(pady=8)
        ttk.Button(btn_f, text="REGRESAR", style="Gold.TButton",
                   command=win.destroy).pack(padx=4)

    def _tkinter4_ver_lista(self, record: dict, fields: list[str]):
        win = tk.Toplevel(self.root)
        win.title("Detalle del registro")
        win.geometry("650x700")
        win.configure(bg=TK_CARD)
        win.transient(self.root)
        win.grab_set()

        now_dt = datetime.now()
        mes = MESES_ES[now_dt.month - 1]
        date_str = f"{now_dt.day} {mes} {now_dt.year} {now_dt.hour} {now_dt.minute} {now_dt.second}"
        ttk.Label(win, text=f"DATE: {date_str}",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).pack(pady=(8, 2))
        role_disp = ROLE_DISPLAY.get(self.selected_role, self.selected_role.upper())
        ttk.Label(win, text=f"Usuario: {self.auth_nombre} {self.auth_apellido} — {role_disp}",
                  style="CardSubtitle.TLabel").pack(pady=(0, 2))
        email_val = record.get("EMAIL", record.get("email", ""))
        ttk.Label(win, text=f"Registro de: {email_val}",
                  style="CardSubtitle.TLabel",
                  font=("EB Garamond", 11, "bold")).pack(pady=(0, 6))

        can = tk.Canvas(win, bg=TK_CARD, highlightthickness=0)
        vbar = ttk.Scrollbar(win, orient="vertical", command=can.yview)
        det_f = ttk.Frame(can, style="Card.TFrame")

        det_f.bind("<Configure>", lambda e: can.configure(scrollregion=can.bbox("all")))
        can.create_window((0, 0), window=det_f, anchor="nw")
        can.configure(yscrollcommand=vbar.set)

        can.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=4)
        vbar.pack(side="right", fill="y", pady=4)

        for fname in fields:
            val = record.get(fname, "")
            val_str = str(val) if val is not None else ""
            perm = self._field_perms.get(fname, "NONE")
            row_f = tk.Frame(det_f, bg=TK_CARD)
            row_f.pack(fill="x", padx=10, pady=2)
            name_f = tk.Frame(row_f, bg=TK_CARD)
            name_f.pack(side="left")
            tk.Label(name_f, text=fname, bg=TK_CARD, fg=TK_GOLD,
                     font=FONT_LABEL, anchor="w").pack(side="left")
            if perm == "READ":
                tk.Label(name_f, text=" (solo lectura)", bg=TK_CARD, fg=TK_TEXT_DIM,
                         font=("EB Garamond", 9, "italic")).pack(side="left", padx=(2, 0))
            tk.Label(row_f, text=val_str if val_str else "—",
                     bg=TK_CARD, fg=TK_TEXT if perm == "CREATE" else TK_TEXT_DIM,
                     font=FONT_BODY, anchor="w").pack(
                                 side="left", fill="x", expand=True, padx=(4, 0))

        ttk.Button(det_f, text="DESCARGAR XLSX", style="Dim.TButton",
                   command=lambda: self._descargar("xlsx", [record])).pack(pady=(8, 2), padx=10)
        ttk.Button(det_f, text="DESCARGAR PDF", style="Dim.TButton",
                   command=lambda: self._descargar("pdf", [record])).pack(pady=2, padx=10)
        def _enviar_vertical():
            if not self.auth_email:
                messagebox.showwarning("Sin email", "No hay email de usuario autenticado.")
                return
            host = os.getenv("SMTP_HOST") or os.getenv("AUTH_SMTP_HOST", "smtp.gmail.com")
            port = int(os.getenv("SMTP_PORT") or os.getenv("AUTH_SMTP_PORT", "587"))
            user = os.getenv("SMTP_USER") or os.getenv("AUTH_GMAIL_USER")
            pwd = os.getenv("SMTP_PASSWORD") or os.getenv("AUTH_GMAIL_PASSWORD")
            from_addr = os.getenv("EMAIL_FROM", user)
            if not user or not pwd:
                messagebox.showerror("Error", "SMTP no configurado.\nRevise SMTP_USER y SMTP_PASSWORD en .env")
                return
            items = "".join(
                f"<tr><td style='padding:4px 8px;font-weight:bold'>{fn}</td>"
                f"<td style='padding:4px 8px'>{record.get(fn, '')}</td></tr>"
                for fn in fields
            )
            cuerpo = f"""<html><body style="font-family:Arial;padding:20px;">
<h2>Detalle del Registro</h2>
<p>Usuario: {self.auth_nombre} {self.auth_apellido} ({self.auth_email})</p>
<p>Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M')}</p>
<table border="1" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">
{items}
</table></body></html>"""
            try:
                msg = MIMEText(cuerpo, "html")
                msg["Subject"] = f"Detalle de registro - Salud Natura"
                msg["From"] = from_addr
                msg["To"] = self.auth_email
                with smtplib.SMTP(host, port, timeout=10) as server:
                    server.starttls()
                    server.login(user, pwd)
                    server.send_message(msg)
                messagebox.showinfo("Email enviado", f"Detalle enviado a {self.auth_email}")
            except Exception:
                try:
                    msg = MIMEText(cuerpo, "html")
                    msg["Subject"] = f"Detalle de registro - Salud Natura"
                    msg["From"] = from_addr
                    msg["To"] = self.auth_email
                    with smtplib.SMTP_SSL(host, port, timeout=10) as server:
                        server.login(user, pwd)
                        server.send_message(msg)
                    messagebox.showinfo("Email enviado", f"Detalle enviado a {self.auth_email}")
                except Exception as e:
                    messagebox.showerror("Error", f"No se pudo enviar el email:\n{e}")
        if self.selected_role != ROLE_ADMIN:
            ttk.Button(det_f, text="MODIFICAR", style="Gold.TButton",
                       command=lambda: self._modificar_registro_promotor(record, fields)).pack(
                           pady=2, padx=10)
        ttk.Button(det_f, text="ADJUNTAR EN EMAIL A USUARIO", style="Dim.TButton",
                   command=_enviar_vertical).pack(pady=2, padx=10)
        ttk.Button(det_f, text="REGRESAR", style="Gold.TButton",
                   command=win.destroy).pack(pady=(8, 4), padx=10)

    def _modificar_registro_promotor(self, record: dict, fields: list[str]):
        dialog = tk.Toplevel(self.root)
        dialog.title("Modificar Registro")
        dialog.configure(bg=TK_CARD)
        dialog.transient(self.root)
        dialog.grab_set()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        dw, dh = 700, 600
        x, y = (sw - dw) // 2, (sh - dh) // 2
        dialog.geometry(f"{dw}x{dh}+{x}+{y}")

        main = ttk.Frame(dialog, style="Card.TFrame")
        main.pack(fill="both", expand=True, padx=8, pady=8)

        role_disp = ROLE_DISPLAY.get(self.selected_role, self.selected_role.upper())
        ttk.Label(main, text=f"MODIFICAR REGISTRO — {role_disp}",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).pack(pady=(4, 2))
        email_val = record.get("EMAIL", record.get("email", ""))
        ttk.Label(main, text=f"Registro: {email_val}",
                  style="CardSubtitle.TLabel").pack(pady=(0, 4))

        can = tk.Canvas(main, bg=TK_CARD, highlightthickness=0, height=420)
        vbar = ttk.Scrollbar(main, orient="vertical", command=can.yview)
        form_f = ttk.Frame(can, style="Card.TFrame")
        def _upd_scr():
            can.configure(scrollregion=can.bbox("all"))
        form_f.bind("<Configure>", lambda e: _upd_scr())
        can.create_window((0, 0), window=form_f, anchor="nw")
        can.configure(yscrollcommand=vbar.set)

        entries: dict[str, tk.Entry] = {}
        for fname in fields:
            perm = self._field_perms.get(fname, "NONE")
            val = str(record.get(fname, "") or "")
            row_f = tk.Frame(form_f, bg=TK_CARD)
            row_f.pack(fill="x", padx=10, pady=2)
            tk.Label(row_f, text=fname, bg=TK_CARD, fg=TK_GOLD,
                     font=FONT_LABEL, width=18, anchor="w").pack(side="left")
            if fname in ("CLIENTE_ID", "FUENTE"):
                tk.Label(row_f, text=val if val else "—",
                         bg=TK_INPUT if fname == "CLIENTE_ID" else TK_CARD,
                         fg=TK_TEXT_DIM,
                         font=FONT_BODY, relief="flat", bd=4, padx=4).pack(
                             side="left", padx=2, ipady=1)
            elif perm in ("READ", "NONE"):
                tk.Label(row_f, text=val if val else "—",
                         bg=TK_CARD, fg=TK_TEXT_DIM,
                         font=FONT_BODY, anchor="w").pack(
                             side="left", fill="x", expand=True, padx=(4, 0))
            else:
                ent = tk.Entry(row_f, bg=TK_INPUT, fg=TK_TEXT,
                               insertbackground=TK_GOLD,
                               font=FONT_BODY, relief="flat", bd=4)
                ent.pack(side="left", fill="x", expand=True, ipady=1)
                ent.insert(0, val)
                entries[fname] = ent

        can.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=4)
        vbar.pack(side="right", fill="y", pady=4)

        def _guardar_mod():
            if not entries:
                messagebox.showinfo("Sin cambios", "No hay campos editables.")
                return
            cfg = DB_CONFIG.get(self.selected_db)
            if not cfg or not cfg.get("db_file"):
                return
            db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), cfg["db_file"])
            table = cfg["table"]
            cid = record.get("CLIENTE_ID", record.get("cliente_id"))
            if not cid:
                messagebox.showerror("Error", "Registro sin CLIENTE_ID, no se puede modificar.")
                return
            updates = {}
            for fname, ent in entries.items():
                col = perm_field_to_db_col(fname)
                val = ent.get().strip()
                if not val:
                    val = record.get(fname, "")
                if val:
                    updates[col] = val
            if not updates:
                messagebox.showinfo("Sin cambios", "No ingresó ningún valor nuevo.")
                return
            try:
                conn = sqlite3.connect(db_path)
                real_cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
                filtered = _cifrar_cols({k: v for k, v in updates.items() if k in real_cols})
                if not filtered:
                    conn.close()
                    messagebox.showerror("Error", "No hay columnas válidas.")
                    return
                record_usuario = str(record.get("USUARIO", record.get("usuario", "")))
                record_fuente = str(record.get("FUENTE", record.get("fuente", "")))
                sc = ", ".join(f"{c}=?" for c in filtered)
                conn.execute(
                    f"UPDATE {table} SET {sc} WHERE cliente_id=? AND usuario=? AND fuente=?",
                    list(filtered.values()) + [int(cid), record_usuario, record_fuente])
                conn.commit()
                conn.close()
                messagebox.showinfo("Actualizado",
                                    f"Registro CLIENTE_ID={cid} actualizado.")
                dialog.destroy()
                self._consultar_db(self.selected_db, {})
            except Exception as e:
                try:
                    conn.close()
                except Exception:
                    pass
                messagebox.showerror("Error", f"No se pudo actualizar:\n{e}")

        btn_f = ttk.Frame(main, style="Card.TFrame")
        btn_f.pack(pady=8)
        ttk.Button(btn_f, text="GUARDAR CAMBIOS", style="Gold.TButton",
                   command=_guardar_mod).pack(side="left", padx=6)
        ttk.Button(btn_f, text="CANCELAR", style="Dim.TButton",
                   command=dialog.destroy).pack(side="left", padx=6)

    def _enviar_reporte_email(self, records: list[dict]):
        if not records:
            messagebox.showwarning("Sin datos", "No hay registros para enviar.")
            return
        if not self.auth_email:
            messagebox.showwarning("Sin email", "No hay email de usuario autenticado.")
            return
        host = os.getenv("SMTP_HOST") or os.getenv("AUTH_SMTP_HOST", "smtp.gmail.com")
        port = int(os.getenv("SMTP_PORT") or os.getenv("AUTH_SMTP_PORT", "587"))
        user = os.getenv("SMTP_USER") or os.getenv("AUTH_GMAIL_USER")
        pwd = os.getenv("SMTP_PASSWORD") or os.getenv("AUTH_GMAIL_PASSWORD")
        from_addr = os.getenv("EMAIL_FROM", user)
        if not user or not pwd:
            messagebox.showerror("Error", "SMTP no configurado.\nRevise SMTP_USER y SMTP_PASSWORD en .env")
            return
        checked_filter_fields = [fn for fn, (var, _) in self._filter_widgets.items() if var.get()]
        fields = checked_filter_fields or (list(records[0].keys()) if records else [])
        html_rows = ""
        for i, rec in enumerate(records, 1):
            html_rows += f"<tr><td>{i}</td>"
            for fn in fields:
                html_rows += f"<td>{rec.get(fn, '')}</td>"
            html_rows += "</tr>"
        col_headers = "".join(f"<th>{fn}</th>" for fn in fields)
        cuerpo = f"""<html><body style="font-family:Arial;padding:20px;">
<h2>Listado de Registros</h2>
<p>Usuario: {self.auth_nombre} {self.auth_apellido} ({self.auth_email})</p>
<p>Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M')}</p>
<table border="1" cellpadding="6" cellspacing="0" style="border-collapse:collapse;">
<tr><th>#</th>{col_headers}</tr>
{html_rows}
</table></body></html>"""
        try:
            msg = MIMEText(cuerpo, "html")
            msg["Subject"] = f"Consulta Salud Natura - {len(records)} registros"
            msg["From"] = from_addr
            msg["To"] = self.auth_email
            with smtplib.SMTP(host, port, timeout=10) as server:
                server.starttls()
                server.login(user, pwd)
                server.send_message(msg)
            messagebox.showinfo("Email enviado",
                                f"Reporte enviado a {self.auth_email}")
        except Exception:
            try:
                msg = MIMEText(cuerpo, "html")
                msg["Subject"] = f"Consulta Salud Natura - {len(records)} registros"
                msg["From"] = from_addr
                msg["To"] = self.auth_email
                with smtplib.SMTP_SSL(host, port, timeout=10) as server:
                    server.login(user, pwd)
                    server.send_message(msg)
                messagebox.showinfo("Email enviado",
                                    f"Reporte enviado a {self.auth_email}")
            except Exception as e:
                messagebox.showerror("Error", f"No se pudo enviar el email:\n{e}")

    def _descargar(self, fmt: str, records: list[dict] | None = None):
        data = records or getattr(self, 'accumulated_records', [])
        if not data:
            messagebox.showwarning("Sin datos", "No hay registros para descargar.")
            return

        now_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        ext_map = {"txt": ".txt", "xlsx": ".xlsx", "pdf": ".pdf", "docx": ".docx"}
        desc_map = {"txt": "Texto", "xlsx": "Excel", "pdf": "PDF", "docx": "Word"}
        ext = ext_map.get(fmt, f".{fmt}")
        fname = filedialog.asksaveasfilename(
            defaultextension=ext,
            filetypes=[(desc_map.get(fmt, fmt.upper()), f"*{ext}"), ("Todos", "*.*")],
            initialfile=f"consulta_{now_str}{ext}",
        )
        if not fname:
            return

        db_display = " + ".join(
            DB_CONFIG.get(k, {}).get("display", k)
            for k in getattr(self, 'selected_dbs', [self.selected_db])
        )
        fields = list(data[0].keys()) if data else []
        now_ts = datetime.now().strftime('%Y-%m-%d %H:%M')

        try:
            if fmt == "txt":
                with open(fname, "w", encoding="utf-8") as f:
                    f.write(f"Base de datos: {db_display}\n")
                    f.write(f"Fecha: {now_ts}\n")
                    f.write("=" * 60 + "\n\n")
                    for i, rec in enumerate(data, 1):
                        f.write(f"--- Registro {i} ---\n")
                        for fn in fields:
                            f.write(f"  {fn}: {rec.get(fn, '')}\n")
                        f.write("\n")

            elif fmt == "xlsx":
                wb = openpyxl.Workbook()
                ws = wb.active
                ws.title = "Consulta"
                hdr_font = Font(bold=True, color="FFFFFF", size=11)
                hdr_fill = PatternFill(start_color="162618", end_color="162618", fill_type="solid")
                hdr_align = Alignment(horizontal="center", vertical="center")
                thin_border = Border(
                    left=Side(style="thin"), right=Side(style="thin"),
                    top=Side(style="thin"), bottom=Side(style="thin"),
                )
                headers = ["#"] + fields
                for col, h in enumerate(headers, 1):
                    cell = ws.cell(row=1, column=col, value=h)
                    cell.font = hdr_font
                    cell.fill = hdr_fill
                    cell.alignment = hdr_align
                    cell.border = thin_border
                for i, rec in enumerate(data, 1):
                    row_vals = [i] + [rec.get(fn, "") for fn in fields]
                    for col, val in enumerate(row_vals, 1):
                        cell = ws.cell(row=i + 1, column=col, value=str(val))
                        cell.border = thin_border
                ws.column_dimensions["A"].width = 5
                for ci, fn in enumerate(fields, 2):
                    ws.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = max(12, len(str(fn)) + 4)
                wb.save(fname)

            elif fmt == "pdf":
                doc = SimpleDocTemplate(fname, pagesize=landscape(letter))
                styles = getSampleStyleSheet()
                title_style = ParagraphStyle("Title2", parent=styles["Title"], fontSize=14, spaceAfter=6)
                elements = [Paragraph(f"Consulta — {db_display}", title_style)]
                elements.append(Paragraph(f"<i>Fecha: {now_ts}</i>", styles["Normal"]))
                elements.append(Spacer(1, 0.2 * inch))

                header = ["#"] + fields
                body = [[str(i)] + [str(rec.get(fn, "")) for fn in fields] for i, rec in enumerate(data, 1)]
                all_rows = [header] + body

                col_count = len(header)
                page_w = landscape(letter)[0] - 72
                col_w = max(40, page_w / col_count)

                t = RTable(all_rows, colWidths=[col_w] * col_count, repeatRows=1)
                t.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.Color(22 / 255, 38 / 255, 36 / 255)),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 8),
                    ("FONTSIZE", (0, 1), (-1, -1), 7),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.Color(0.9, 0.93, 0.9)]),
                ]))
                elements.append(t)
                doc.build(elements)

            elif fmt == "docx":
                doc = docx.Document()
                doc.add_heading(f"Consulta — {db_display}", level=1)
                doc.add_paragraph(f"Fecha: {now_ts}")
                table = doc.add_table(rows=1 + len(data), cols=1 + len(fields))
                table.style = "Table Grid"
                table.alignment = WD_TABLE_ALIGNMENT.CENTER
                hdr_cells = table.rows[0].cells
                hdr_cells[0].text = "#"
                for ci, fn in enumerate(fields):
                    hdr_cells[ci + 1].text = fn
                    for p in hdr_cells[ci + 1].paragraphs:
                        for r in p.runs:
                            r.font.bold = True
                for i, rec in enumerate(data, 1):
                    row_cells = table.rows[i].cells
                    row_cells[0].text = str(i)
                    for ci, fn in enumerate(fields):
                        row_cells[ci + 1].text = str(rec.get(fn, ""))
                doc.save(fname)

            messagebox.showinfo("Descarga", f"Archivo guardado:\n{fname}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo guardar:\n{e}")


# ===============================================================
def main():
    root = tk.Tk()
    app = ConsultaDB(root)
    root.mainloop()


if __name__ == "__main__":
    main()
