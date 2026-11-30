"""
reemplazo_test.py — Busca los datos personales reales del proyecto en los
archivos y los reemplaza por placeholders genéricos, o (modo interactivo)
completa esos placeholders con los datos de la persona que va a probar.

Este script permite usar el repositorio con otros datos distintos a los del
dueño original, de modo que quien lo descargue pueda:
  - probar la app con TODOS los roles de empleados, y
  - recibir los mails de testeo en SU PROPIO email.

Placeholders usados (idempotentes, coinciden con borrar.py / configurar_test):
    Nenia Hidalgo      ->  Rolnombre Rolapellido
    neniahidalgo@gmail.com -> rol@gmail.com
    1128544622         ->  5491100000000
    Av. Los Andes 456, ... -> Av. Placeholder 123, ...

Uso:
    python scripts/reemplazo_test.py            # modo interactivo (aplica)
    python scripts/reemplazo_test.py --check    # solo informa qué reemplazaría

Funcionamiento:
    1) Encuentra los valores REALES y los reemplaza por placeholders
       (así el repo queda limpio si es que contenían datos personales).
    2) Si la web se corre en interactivo pide nombre+apellido y email de la
       persona que va a testear y reemplaza los placeholders por esos datos,
       para que esos mails de prueba lleguen a su casilla.
"""
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECK = "--check" in sys.argv

# (valor real, placeholder) — se aplican en orden (primero las largas)
REEMPLAZOS = [
    ("Av. Los Andes 456, Posadas, Misiones, Argentina, Misiones, Argentina",
     "Av. Placeholder 123, Jardín América, Misiones, Argentina"),
    ("Av. Los Andes 456, Posadas, Misiones, Argentina",
     "Av. Placeholder 123, Jardín América, Misiones, Argentina"),
    ("Av. Los Andes 456, Posadas, Misiones",
     "Av. Placeholder 123, Jardín América, Misiones"),
    ("Nenia Hidalgo", "Rolnombre Rolapellido"),
    ("neniahidalgo@gmail.com", "rol@gmail.com"),
    ("1128544622", "5491100000000"),
]

# Archivos contra los que se buscará (solo texto; los .db los maneja borrar.py)
EXTENSIONES = {".py", ".md", ".html", ".json", ".txt", ".yaml", ".yml",
               ".ini", ".example", ".env", ".toml"}
NOMBRES_ESPECIALES = {".env.example", "Dockerfile", ".gitignore"}

DIRS_EXCLUIDAS = {".git", ".venv", "venv", "__pycache__", "node_modules",
                  "reportes", ".agents"}


def _archivos():
    resultado = []
    self_rel = os.path.join("scripts", os.path.basename(__file__))
    for raiz, dirs, archivos in os.walk(BASE):
        dirs[:] = [d for d in dirs if d not in DIRS_EXCLUIDAS]
        for nombre in archivos:
            absp = os.path.join(raiz, nombre)
            if nombre.endswith((".pyc", ".db", ".bak", ".sqlite", ".sqlite3",
                                ".whl", ".jar")):
                continue
            rel = os.path.relpath(absp, BASE)
            if rel == self_rel:
                continue
            ext = os.path.splitext(nombre)[1].lower()
            if ext in EXTENSIONES or nombre in NOMBRES_ESPECIALES:
                resultado.append(absp)
    return resultado


def _leer(ruta):
    try:
        with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception:
        return ""


def _escribir(ruta, contenido):
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(contenido)


def _reemplazar_en(ruta, pares, reporta=True):
    contenido = _leer(ruta)
    n_antes = 0
    for viejo, nuevo in pares:
        n_antes += contenido.count(viejo)
        contenido = contenido.replace(viejo, nuevo)
    if n_antes:
        _escribir(ruta, contenido)
        if reporta:
            print(f"  {os.path.relpath(ruta, BASE)}: {n_antes} reemplazo(s)")
    return n_antes


def main():
    print("=" * 60)
    print("  REEMPLAZO DE DATOS PERSONALES (placeholders ↔ persona)")
    print("=" * 60)

    if CHECK:
        print("Modo check: muestro coincidencias reales presentes.")
        for ruta in _archivos():
            contenido = _leer(ruta)
            for real, _ph in REEMPLAZOS:
                n = contenido.count(real)
                if n:
                    print(f"  {os.path.relpath(ruta, BASE)}: {n} × '{real[:40]}'")
        return

    # 1) Limpiar datos reales (placeholder)
    print("\n[1/2] Buscando y reemplazando valores reales por placeholders...")
    total = 0
    for ruta in _archivos():
        total += _reemplazar_en(ruta, REEMPLAZOS)
    print(f"  → {total} reemplazo(s) del paso 1.")

    # 2) Datos de la persona que testea
    print("\n[2/2] Datos de la persona que va a probar la app:")
    nombre = input("  Nombre y apellido: ").strip()
    while True:
        email = input("  Email (recibirá los correos de prueba): ").strip()
        if re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
            break
        print("   Email no válido, reintente.")
    if not nombre:
        nombre = "Rolnombre Rolapellido"

    personales = [
        ("Rolnombre Rolapellido", nombre),
        ("rol@gmail.com", email), ]
    print("\nReemplazando placeholders por sus datos...")
    for ruta in _archivos():
        _reemplazar_en(ruta, personales)

    print("\nListo.")
    print("Luego ejecute:  python seed_test_data.py  y  python borrar.py")
    print("para poblar las bases con estos datos (roles y fechas).")


if __name__ == "__main__":
    main()