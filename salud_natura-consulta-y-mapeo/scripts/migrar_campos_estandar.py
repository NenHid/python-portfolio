import sqlite3
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DB_TABLES = [
    ("clientes.db",         "clientes",             ["usuario_db", "origen_db"]),
    ("staging.db",          "clientes",             ["usuario_db", "origen_db"]),
    ("staging.db",          "clientes_staging",     ["usuario_db", "origen_db", "rol", "fecha"]),
    ("final.db",            "clientes",             ["usuario_db", "origen_db"]),
    ("final.db",            "clientes_final",       ["usuario_db", "origen_db", "rol", "fecha"]),
    ("maliciosos.db",       "intentos_maliciosos",  ["date", "usuario_db", "rol", "worker_mail", "workerwhapp", "origen_db", "fecha", "fuente"]),
    ("promotion.db",        "promotion",            []),
    ("ventas.db",           "ventas",               []),
    ("data/salud_natura.db","base_conocimiento_salud", ["date", "usuario_db", "rol", "worker_mail", "workerwhapp", "origen_db", "fecha", "fuente"]),
    ("data/salud_natura.db","usuarios_y_clientes",  ["date", "usuario_db", "rol", "worker_mail", "workerwhapp", "origen_db", "fecha", "fuente"]),
    ("data/salud_natura.db","botiquin",             ["date", "usuario_db", "rol", "worker_mail", "workerwhapp", "origen_db", "fecha", "fuente"]),
    ("data/sn_usuarios.db", "usuarios",             ["usuario_db", "rol", "worker_mail", "workerwhapp", "origen_db", "fecha", "fuente"]),
]

FIELD_TYPES = {
    "date": "TEXT",
    "usuario_db": "TEXT",
    "rol": "TEXT",
    "worker_mail": "TEXT",
    "workerwhapp": "TEXT",
    "origen_db": "TEXT",
    "fecha": "TEXT",
    "fuente": "TEXT",
}


def migrar():
    for rel_path, tabla, nuevos_campos in DB_TABLES:
        db_path = os.path.join(BASE, rel_path)
        if not os.path.exists(db_path):
            print(f"[SKIP] {rel_path} — no existe")
            continue
        conn = sqlite3.connect(db_path)
        existing = {r[1] for r in conn.execute(f"PRAGMA table_info('{tabla}')").fetchall()}
        agregados = []
        for campo in nuevos_campos:
            if campo not in existing:
                tipo = FIELD_TYPES.get(campo, "TEXT")
                try:
                    conn.execute(f"ALTER TABLE '{tabla}' ADD COLUMN {campo} {tipo}")
                    agregados.append(campo)
                except sqlite3.OperationalError as e:
                    print(f"[ERROR] {rel_path}/{tabla}: {e}")
        conn.commit()
        conn.close()
        if agregados:
            print(f"[OK] {rel_path}/{tabla}: +{', '.join(agregados)}")
        else:
            print(f"[OK] {rel_path}/{tabla}: sin cambios")


if __name__ == "__main__":
    migrar()
