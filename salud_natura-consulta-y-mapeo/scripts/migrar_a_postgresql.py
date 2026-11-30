"""
Migración de SQLite a PostgreSQL para la base de datos de usuarios (auth).

Uso:
  1. Configurar AUTH_DATABASE_URL en .env con la URL de PostgreSQL
  2. python scripts/migrar_a_postgresql.py

Ejemplo .env para PostgreSQL:
  AUTH_DATABASE_URL=postgresql+asyncpg://usuario:password@localhost:5432/salud_natura_usuarios
"""

import sqlite3
import psycopg2
from psycopg2.extras import execute_values

# ── Configuración ──
SQLITE_PATH = "data/sn_usuarios.db"
PG_CONN = "host=localhost port=5432 dbname=salud_natura_usuarios user=usuario password=password"

# ── Migrar usuarios ──
def migrar():
    sl = sqlite3.connect(SQLITE_PATH)
    sl.row_factory = sqlite3.Row
    usuarios = sl.execute("SELECT * FROM usuarios").fetchall()
    sl.close()

    pg = psycopg2.connect(PG_CONN)
    cur = pg.cursor()

    # Crear tabla si no existe
    cur.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id SERIAL PRIMARY KEY,
            nombre_completo VARCHAR(200) NOT NULL,
            email VARCHAR(255) NOT NULL UNIQUE,
            password_hash VARCHAR(255) NOT NULL,
            whatsapp VARCHAR(50),
            ubicacion VARCHAR(255),
            email_verificado BOOLEAN DEFAULT FALSE,
            activo BOOLEAN DEFAULT TRUE,
            fecha_alta TIMESTAMPTZ DEFAULT NOW(),
            fecha_baja TIMESTAMPTZ
        );
    """)

    # Insertar datos
    rows = [(
        u["nombre_completo"], u["email"], u["password_hash"],
        u["whatsapp"], u["ubicacion"], bool(u["email_verificado"]),
        bool(u["activo"]), u["fecha_alta"], u["fecha_baja"]
    ) for u in usuarios]

    execute_values(cur, """
        INSERT INTO usuarios (nombre_completo, email, password_hash, whatsapp,
            ubicacion, email_verificado, activo, fecha_alta, fecha_baja)
        VALUES %s
        ON CONFLICT (email) DO NOTHING
    """, rows)

    pg.commit()
    cur.close()
    pg.close()
    print(f"Migrados {len(rows)} usuarios de SQLite a PostgreSQL")

if __name__ == "__main__":
    migrar()
