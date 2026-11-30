"""
migrar_cifrado.py — Cifra en reposo los campos sensibles existentes
(apellido y direcciones) en las bases SQLite del proyecto.

Uso:
    python scripts/migrar_cifrado.py            # migración real (con backup .bak)
    python scripts/migrar_cifrado.py --dry-run  # solo reporta qué se cifraría

Regla de detección: si un valor se puede descifrar con DB_ENC_KEY ya está
cifrado (se saltea, nunca se cifra dos veces). Si no, está en claro y se cifra.

IMPORTANTE: respalde su archivo .env antes de ejecutar la migración.
Si se pierde DB_ENC_KEY, los datos cifrados quedan ilegibles.
"""
import os
import shutil
import sqlite3
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.cifrado import SENSIBLES_COLS, _cifrar_campo, _descifrar_campo  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_FILES = ["staging.db", "final.db", "clientes.db", "empleados.db",
            "maliciosos.db", "salud_natura.db"]
SENS_MAP = {c: c for c in SENSIBLES_COLS}
DRY_RUN = "--dry-run" in sys.argv


def es_plano(valor: str) -> bool:
    """Un valor está en claro si el descifrado falla (devuelve lo mismo)."""
    return _descifrar_campo(valor) == valor


def migrar(db_path: str, dry: bool) -> dict:
    resumen = {"tablas": 0, "filas_en_claro": 0, "filas_ya_cifradas": 0}
    conn = sqlite3.connect(db_path)
    tablas = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    for tabla in tablas:
        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({tabla})").fetchall()}
        sensibles = [c for c in cols if c.upper() in SENS_MAP]
        if not sensibles:
            continue
        resumen["tablas"] += 1
        for col in sensibles:
            filas = conn.execute(
                f"SELECT rowid, {col} FROM {tabla} "
                f"WHERE {col} IS NOT NULL AND {col} != ''").fetchall()
            planas, cifradas = [], []
            for rowid, val in filas:
                (cifradas if not es_plano(val) else planas).append((rowid, val))
            resumen["filas_en_claro"] += len(planas)
            resumen["filas_ya_cifradas"] += len(cifradas)
            estado = "CIFRADO" if cifradas else "en claro"
            print(f"  {tabla}.{col}: {len(planas)} en claro, {len(cifradas)} {estado}")
            if dry:
                for _, val in planas[:3]:
                    print(f"      ej: {val[:60]}")
            else:
                for rowid, val in planas:
                    conn.execute(
                        f"UPDATE {tabla} SET {col}=? WHERE rowid=?",
                        (_cifrar_campo(val), rowid))
    conn.commit()
    conn.close()
    return resumen


def main():
    total_plano = 0
    total_cifrado = 0
    for db in DB_FILES:
        path = os.path.join(BASE, db)
        if not os.path.exists(path):
            continue
        print(f"\n=== {db} {'(DRY-RUN, no se modifica nada)' if DRY_RUN else ''} ===")
        if not DRY_RUN:
            bak = path + ".bak"
            if not os.path.exists(bak):
                shutil.copy2(path, bak)
                print(f"  Backup: {os.path.basename(bak)}")
            else:
                print(f"  Backup ya existente: {os.path.basename(bak)}")
        r = migrar(path, DRY_RUN)
        total_plano += r["filas_en_claro"]
        total_cifrado += r["filas_ya_cifradas"]

    print("\n" + "=" * 50)
    print(f"TOTAL: {total_plano} valores en claro, {total_cifrado} ya cifrados")
    if DRY_RUN:
        print("Ejecute sin --dry-run para aplicar la migración real.")
    else:
        print("Migración aplicada.")
    print("Recuerde: respalde .env (contiene DB_ENC_KEY) y pruebe la app.")


if __name__ == "__main__":
    main()
