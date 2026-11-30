"""
borrar.py — Asigna los datos de quien prueba la app a TODOS los roles y
reemplaza los placeholders en las bases de datos y archivos del proyecto.

Uso:
    python borrar.py            # interactivo: pide datos y aplica
    python borrar.py --check    # solo informa qué se reemplazaría

Pide 4 datos (Enter = omitir ese reemplazo):
    - Nombre y apellido  → rolnombre rolapellido / rolnombre / rolapellido
                           y usuario_db de TODOS los roles de empleados.db
    - Dirección          → direworker (cifrado) y direcciones de ejemplo
    - Email              → rol@gmail.com (worker_mail, login web, clientes)
    - Celular (WhatsApp) → workerwhapp, tel_empresa y numero_policia

Reemplaza además los marcadores de teléfono de prueba:
    - 1111111111, 5491100000000 y 5491122334455 → el celular ingresado

NO se tocan (pipeline de placeholders / secretos):
    - .env, .env.example
    - seed_test_data.py, scripts/reemplazo_test.py, tests/configurar_test.py
    - Documentación (*.md, *.txt), backups (*.bak) y binarios

Los campos sensibles cifrados (direworker, apellido, direcenvio, etc.) se
actualizan descifrando, reemplazando y volviendo a cifrar con DB_ENC_KEY.
Las contraseñas no cambian: siguen siendo 123456 en todos los roles.
"""
import os
import re
import sqlite3
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE = os.path.dirname(os.path.abspath(__file__))
CHECK = "--check" in sys.argv

try:
    from app.cifrado import SENSIBLES_COLS, _cifrar_campo, _descifrar_campo
except Exception:
    SENSIBLES_COLS = ()

    def _cifrar_campo(v):
        return v

    def _descifrar_campo(v):
        return v

EXCLUIR_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache"}
OMITIR_ARCHIVOS = (".env", ".env.example", "borrar.py", "seed_test_data.py",
                   "reemplazo_test.py", "configurar_test.py")
OMITIR_SUFIJO = (".pyc", ".bak", ".md", ".txt")

DIRECCIONES_EJEMPLO = [
    "Av. Los Andes 456, Posadas, Misiones, Argentina",
    "Belgrano 150, Jardín América, Misiones, Argentina",
    "San Martín 300, San Martín, Jardín América",
]

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def pedir_datos():
    if CHECK:
        return {
            "nombre_completo": "rolnombre rolapellido",
            "nombre_parte": "rolnombre",
            "apellido_parte": "rolapellido",
            "direccion": "dirección de prueba",
            "email": "rol@gmail.com",
            "celular": "5491100000000",
        }
    datos = {}
    nombre = input("Nombre y apellido (Enter = omitir): ").strip()
    if nombre:
        partes = nombre.split()
        datos["nombre_completo"] = nombre
        datos["nombre_parte"] = partes[0]
        datos["apellido_parte"] = " ".join(partes[1:]) or partes[0]
    direccion = input("Dirección (Enter = omitir): ").strip()
    if direccion:
        datos["direccion"] = direccion
    email = input("Email (Enter = omitir): ").strip()
    if email:
        while not EMAIL_RE.match(email):
            email = input("  Email inválido, reintente (Enter = omitir): ").strip()
            if not email:
                break
        if email:
            datos["email"] = email
    celular = input("Celular con código de país, ej. 5491122334455 (Enter = omitir): ").strip()
    if celular:
        celular = re.sub(r"\D", "", celular)
        while len(celular) < 8:
            celular = input("  Celular inválido, reintente (Enter = omitir): ").strip()
            if not celular:
                break
            celular = re.sub(r"\D", "", celular)
        if celular:
            datos["celular"] = celular
    if not datos:
        print("No ingresó ningún dato. Nada para hacer.")
        raise SystemExit
    return datos


def armar_reemplazos(datos):
    """Lista ordenada (primero los patrones largos) de (viejo, nuevo)."""
    reemplazos = []
    if "nombre_completo" in datos:
        reemplazos.append(("rolnombre rolapellido", datos["nombre_completo"]))
    if "nombre_parte" in datos:
        reemplazos.append(("rolnombre", datos["nombre_parte"]))
    if "apellido_parte" in datos:
        reemplazos.append(("rolapellido", datos["apellido_parte"]))
    if "email" in datos:
        reemplazos.append(("rol@gmail.com", datos["email"]))
    if "celular" in datos:
        reemplazos.append(("5491100000000", datos["celular"]))
        reemplazos.append(("5491122334455", datos["celular"]))
        reemplazos.append(("1111111111", datos["celular"]))
    if "direccion" in datos:
        for direccion_ejemplo in DIRECCIONES_EJEMPLO:
            reemplazos.append((direccion_ejemplo, datos["direccion"]))
    return reemplazos


def aplicar_patrones(texto, reemplazos):
    for viejo, nuevo in reemplazos:
        texto = texto.replace(viejo, nuevo)
    return texto


def actualizar_web_login(ruta, datos, cambios):
    """data/sn_usuarios.db: solo reemplaza el email del login web (rol@gmail.com).

    No se cargan nombre, celular ni dirección en el usuario web.
    """
    conn = sqlite3.connect(ruta)
    cur = conn.cursor()
    if "email" in datos:
        cur.execute("UPDATE usuarios SET email=? WHERE email LIKE '%rol@gmail%'",
                    (datos["email"],))
        if CHECK:
            conn.rollback()
        else:
            conn.commit()
    conn.close()
    cambios["data/sn_usuarios.db (login web)"] = "email actualizado"


def es_sqlite(ruta):
    try:
        with open(ruta, "rb") as f:
            return f.read(16) == b"SQLite format 3\x00"
    except Exception:
        return False


def actualizar_empleados(ruta, datos, cambios):
    """empleados.db: asigna nombre, dirección, email y celular a TODOS los roles."""
    conn = sqlite3.connect(ruta)
    cur = conn.cursor()
    sets, args = [], []
    if "nombre_completo" in datos:
        sets.append("usuario_db=?")
        args.append(datos["nombre_completo"])
    if "email" in datos:
        sets.append("worker_mail=?")
        args.append(datos["email"])
    if "celular" in datos:
        sets.append("workerwhapp=?")
        sets.append("tel_empresa=?")
        sets.append("numero_policia=?")
        args.extend([datos["celular"]] * 3)
    if "direccion" in datos:
        sets.append("direworker=?")
        args.append(_cifrar_campo(datos["direccion"]))
    if not sets:
        conn.close()
        return
    cur.execute(f"UPDATE empleados SET {', '.join(sets)}", args)
    total_filas = cur.rowcount
    cur.execute("UPDATE empleados SET drive_mail=? WHERE drive_mail LIKE '%rol@gmail%'",
                (datos.get("email", ""),))
    if CHECK:
        conn.rollback()
    else:
        conn.commit()
    conn.close()
    cambios["empleados.db (todos los roles)"] = f"{total_filas} filas actualizadas"


def procesar_sqlite(ruta, reemplazos, cambios):
    """Reemplazo genérico en todas las tablas/columnas (respeta cifrado)."""
    try:
        conn = sqlite3.connect(ruta)
        cur = conn.cursor()
        tablas = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")]
    except Exception as e:
        print(f"{ruta}: base inválida ({e})")
        return
    total = 0
    try:
        for tabla in tablas:
            if tabla == "sqlite_sequence":
                continue
            cols = [r[1] for r in cur.execute(
                f"PRAGMA table_info({tabla!r})").fetchall()]
            for col in cols:
                if col.upper() in SENSIBLES_COLS:
                    for rid, val in cur.execute(
                            f'SELECT rowid, "{col}" FROM "{tabla}"'):
                        if val is None:
                            continue
                        claro = _descifrar_campo(val)
                        nuevo = aplicar_patrones(claro, reemplazos)
                        if nuevo != claro:
                            cur.execute(
                                f'UPDATE "{tabla}" SET "{col}"=? WHERE rowid=?',
                                (_cifrar_campo(nuevo), rid))
                            total += 1
                else:
                    for viejo, nuevo in reemplazos:
                        cur.execute(
                            f'UPDATE "{tabla}" SET "{col}" = REPLACE("{col}", ?, ?) '
                            f'WHERE "{col}" LIKE ?',
                            (viejo, nuevo, f"%{viejo}%"))
                        total += cur.rowcount
        if CHECK:
            conn.rollback()
        else:
            conn.commit()
    finally:
        conn.close()
    if total:
        cambios[os.path.relpath(ruta, BASE)] = f"{total} reemplazos"


def procesar_archivo(ruta, reemplazos, cambios):
    try:
        with open(ruta, "rb") as f:
            datos = f.read()
    except Exception:
        return
    encontrados = {}
    nuevos = datos
    for viejo, nuevo in reemplazos:
        p, v = viejo.encode("utf-8"), nuevo.encode("utf-8")
        n = datos.count(p)
        if n:
            encontrados[viejo] = n
        nuevos = nuevos.replace(p, v)
    if not encontrados:
        return
    if not CHECK:
        with open(ruta, "wb") as f:
            f.write(nuevos)
    resumen = ", ".join(f"{viejo} x{n}" for viejo, n in encontrados.items())
    cambios[os.path.relpath(ruta, BASE)] = resumen


def main():
    if not CHECK:
        print("Configuración para probar Salud Natura")
        print("-" * 45)
    datos = pedir_datos()
    reemplazos = armar_reemplazos(datos)
    cambios = {}
    for raiz, dirs, archivos in os.walk(BASE):
        dirs[:] = [d for d in dirs if d not in EXCLUIR_DIRS]
        for nombre in sorted(archivos):
            if nombre.startswith(OMITIR_ARCHIVOS) or nombre.endswith(OMITIR_SUFIJO):
                continue
            ruta = os.path.join(raiz, nombre)
            if nombre == "empleados.db" and es_sqlite(ruta):
                actualizar_empleados(ruta, datos, cambios)
            elif nombre == "sn_usuarios.db" and es_sqlite(ruta):
                actualizar_web_login(ruta, datos, cambios)
            elif es_sqlite(ruta):
                procesar_sqlite(ruta, reemplazos, cambios)
            else:
                procesar_archivo(ruta, reemplazos, cambios)

    print("\n" + "=" * 50)
    print("ESTADO (--check)" if CHECK else "REEMPLAZOS APLICADOS")
    if not cambios:
        print("No se encontró ningún placeholder: todo ya está configurado.")
    for rel, resumen in sorted(cambios.items()):
        print(f"  {rel}: {resumen}")
    if CHECK:
        print("Ejecute sin --check para aplicar.")
    else:
        print("\nProbar la app con cualquier rol:")
        print("  - Escritorio:  python consulta_db.py")
        print("  - Web:         python -m uvicorn app.main:app --port 8000")
        print("  - Móvil:       python consulta_movil.py")
        print("  Login: rol (ej. promotor), su nombre, su email, contraseña 123456")
        print("  (Nota: si corre seed_test_data.py después, la verificación de")
        print("   'rol@gmail.com' ya no aplica: fue reemplazado por su email.)")


if __name__ == "__main__":
    main()