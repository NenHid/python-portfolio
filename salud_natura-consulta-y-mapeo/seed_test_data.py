"""
Seed unique test records into staging.db, final.db, and clientes.db.
- Duplicate emails across databases are removed.
- rol@gmail.com stays ONLY in staging.db.
- Each database gets its own distinct set of test records.
"""

import sqlite3
import hashlib
import random
import shutil
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).parent

DB_FILES = ["staging.db", "final.db", "clientes.db"]

def make_hash(password: str) -> tuple:
    salt = hashlib.md5(str(random.getrandbits(128)).encode()).hexdigest()
    h = hashlib.sha256((password + salt).encode()).hexdigest()
    return h, salt

def backup_db(path: Path):
    bak = path.with_suffix(".db.bak")
    shutil.copy2(path, bak)
    print(f"  Backup created: {bak.name}")

def get_all_emails(db_path: Path) -> set:
    conn = sqlite3.connect(str(db_path))
    c = conn.cursor()
    c.execute("SELECT email FROM clientes")
    emails = {row[0] for row in c.fetchall()}
    conn.close()
    return emails

def delete_email(db_path: Path, email: str):
    conn = sqlite3.connect(str(db_path))
    c = conn.cursor()
    c.execute("DELETE FROM clientes WHERE email = ?", (email,))
    conn.commit()
    conn.close()

def insert_cliente(db_path: Path, data: dict):
    conn = sqlite3.connect(str(db_path))
    c = conn.cursor()
    c.execute(
        """INSERT OR REPLACE INTO clientes
           (cliente_id, email, nombre, apellido, password_hash, password_salt, whatsapp,
            provincia_pais, email_verificado, activo, fecha_alta, admincoment,
            direcenvio, dni, cp, clientprefer, clientcoment, date, rol, usuario,
            rol_ingreso, origen_db)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            data.get("cliente_id"),
            data["email"],
            data["nombre"],
            data["apellido"],
            data["password_hash"],
            data["password_salt"],
            data.get("whatsapp"),
            data.get("provincia_pais"),
            data.get("email_verificado", 1),
            data.get("activo", 1),
            data.get("fecha_alta"),
            data.get("admincoment"),
            data.get("direcenvio"),
            data.get("dni"),
            data.get("cp"),
            data.get("clientprefer"),
            data.get("clientcoment"),
            data.get("date", datetime.now().strftime("%d-%m-%Y")),
            data.get("rol", "socio"),
            data.get("usuario"),
            data.get("rol_ingreso"),
            data.get("origen_db"),
        ),
    )
    conn.commit()
    conn.close()


def main():
    print("=" * 60)
    print("SEEDING UNIQUE TEST DATA ACROSS DATABASES")
    print("=" * 60)

    # ---- Step 1: Backups ----
    print("\n[1] Creating backups...")
    for fname in DB_FILES:
        dbp = BASE / fname
        backup_db(dbp)

    # ---- Step 2: Identify duplicates across databases ----
    print("\n[2] Analysing duplicate emails across databases...")
    db_emails = {}
    for fname in DB_FILES:
        dbp = BASE / fname
        db_emails[fname] = get_all_emails(dbp)

    all_emails = set()
    for emails in db_emails.values():
        all_emails |= emails

    # Find emails that appear in more than one database
    email_db_count = {}
    for email in all_emails:
        count = sum(1 for emails in db_emails.values() if email in emails)
        email_db_count[email] = count

    duplicates = {e for e, c in email_db_count.items() if c > 1}
    print(f"  Duplicate emails found: {sorted(duplicates)}")

    # ---- Step 3: Remove duplicates ----
    print("\n[3] Removing duplicates (keeping rol@gmail.com only in staging.db)...")
    for email in sorted(duplicates):
        for fname in DB_FILES:
            if email in db_emails[fname]:
                if email == "rol@gmail.com" and fname == "staging.db":
                    print(f"  Keeping {email} in {fname}")
                    continue
                if email == "rol@gmail.com":
                    print(f"  Removing {email} from {fname}")
                else:
                    print(f"  Removing duplicate {email} from {fname}")
                dbp = BASE / fname
                delete_email(dbp, email)

    # Also remove duplicate test users that are in multiple DBs but just for clean state
    # Remove the common test accounts that might still exist
    print("\n[4] Cleaning up remaining common test emails...")
    common_test = ["test@example.com", "maria@example.com", "cliente.test@gmail.com"]
    for fname in DB_FILES:
        dbp = BASE / fname
        for email in common_test:
            delete_email(dbp, email)
            print(f"  Removed {email} from {fname}")

    # ---- Step 5: Insert unique test records ----
    now = datetime.now().strftime("%d-%m-%Y")

    # Staging records (unique to staging)
    staging_records = [
        {
            "email": "laura.martinez@test.sn",
            "nombre": "Laura",
            "apellido": "Martínez",
            "whatsapp": "+541112223344",
            "provincia_pais": "Buenos Aires",
            "direcenvio": "Av. Corrientes 1234",
            "dni": "30123456",
            "cp": "1043",
            "clientprefer": "Fitoterapia",
            "usuario": "lauramartinez",
            "origen_db": "STAGING.DB",
        },
        {
            "email": "carlos.rodriguez@test.sn",
            "nombre": "Carlos",
            "apellido": "Rodríguez",
            "whatsapp": "+541155667788",
            "provincia_pais": "Córdoba",
            "direcenvio": "Colón 567",
            "dni": "31234567",
            "cp": "5000",
            "clientprefer": "Aceites esenciales",
            "usuario": "carlosrodriguez",
            "origen_db": "STAGING.DB",
        },
        {
            "email": "valentina.di@test.sn",
            "nombre": "Valentina",
            "apellido": "Di Stefano",
            "whatsapp": "+54223445566",
            "provincia_pais": "Santa Fe",
            "direcenvio": "San Martín 890",
            "dni": "32345678",
            "cp": "2000",
            "clientprefer": "Medicina herbal",
            "usuario": "valentinad",
            "origen_db": "STAGING.DB",
        },
    ]

    # Final records (unique to final)
    final_records = [
        {
            "email": "ana.lopez@test.sn",
            "nombre": "Ana",
            "apellido": "López",
            "whatsapp": "+54333222111",
            "provincia_pais": "Mendoza",
            "direcenvio": "Las Heras 432",
            "dni": "33456789",
            "cp": "5500",
            "clientprefer": "Nutrición",
            "usuario": "analopez",
            "origen_db": "FINAL.DB",
        },
        {
            "email": "pedro.sanchez@test.sn",
            "nombre": "Pedro",
            "apellido": "Sánchez",
            "whatsapp": "+54333444555",
            "provincia_pais": "Salta",
            "direcenvio": "Balcarce 876",
            "dni": "34567890",
            "cp": "4400",
            "clientprefer": "Cosmética natural",
            "usuario": "pedrosanchez",
            "origen_db": "FINAL.DB",
        },
        {
            "email": "lucia.ferreyra@test.sn",
            "nombre": "Lucía",
            "apellido": "Ferreyra",
            "whatsapp": "+54355666777",
            "provincia_pais": "Tucumán",
            "direcenvio": "25 de Mayo 321",
            "dni": "35678901",
            "cp": "4000",
            "clientprefer": "Suplementos",
            "usuario": "luciaferreyra",
            "origen_db": "FINAL.DB",
        },
    ]

    # Clientes records (unique to clientes)
    clientes_records = [
        {
            "email": "sofia.ramirez@test.sn",
            "nombre": "Sofía",
            "apellido": "Ramírez",
            "whatsapp": "+54666111222",
            "provincia_pais": "Neuquén",
            "direcenvio": "Roca 654",
            "dni": "36789012",
            "cp": "8300",
            "clientprefer": "Aromaterapia",
            "usuario": "sofiaramirez",
            "origen_db": "CLIENTES.DB",
        },
        {
            "email": "diego.fernandez@test.sn",
            "nombre": "Diego",
            "apellido": "Fernández",
            "whatsapp": "+54666333444",
            "provincia_pais": "Chubut",
            "direcenvio": "Mitre 987",
            "dni": "37890123",
            "cp": "9100",
            "clientprefer": "Homeopatía",
            "usuario": "diegofernandez",
            "origen_db": "CLIENTES.DB",
        },
        {
            "email": "camila.torres@test.sn",
            "nombre": "Camila",
            "apellido": "Torres",
            "whatsapp": "+54666555666",
            "provincia_pais": "Río Negro",
            "direcenvio": "Belgrano 543",
            "dni": "38901234",
            "cp": "8500",
            "clientprefer": "Flores de Bach",
            "usuario": "camilatorres",
            "origen_db": "CLIENTES.DB",
        },
    ]

    # Also preserve the existing unique records
    # staging.db: staging.only@test.com, otro.staging@test.com + rolnombrerolapellido
    # final.db: final.only@test.com
    # clientes.db: clientes.only@test.com, otro.clientes@test.com

    print("\n[5] Inserting new unique test records...")
    for fname, records in [
        ("staging.db", staging_records),
        ("final.db", final_records),
        ("clientes.db", clientes_records),
    ]:
        dbp = BASE / fname
        for rec in records:
            h, salt = make_hash("test1234")
            rec["password_hash"] = h
            rec["password_salt"] = salt
            rec["date"] = now
            insert_cliente(dbp, rec)
            print(f"  {fname}: {rec['email']} ({rec['nombre']} {rec['apellido']})")

    # ---- Step 6: Final check ----
    print("\n[6] Final cross-database verification...")
    final_emails = {}
    for fname in DB_FILES:
        dbp = BASE / fname
        final_emails[fname] = get_all_emails(dbp)
        print(f"  {fname}: {len(final_emails[fname])} records -> {sorted(final_emails[fname])}")

    # Check no email appears in more than one DB
    all_final = set()
    for emails in final_emails.values():
        all_final |= emails

    conflicts = set()
    for email in all_final:
        dbs = [f for f in DB_FILES if email in final_emails[f]]
        if len(dbs) > 1:
            conflicts.add((email, dbs))

    if not conflicts:
        print("\n  ✓ SUCCESS: No overlapping emails across databases!")
    else:
        print(f"\n  ✗ WARNING: Conflicts found: {conflicts}")

    # Verify rolnombrerolapellido is only in staging
    if "rol@gmail.com" in final_emails["staging.db"]:
        print("\n  ✓ rol@gmail.com is present in staging.db")
    else:
        print("\n  ✗ rol@gmail.com is MISSING from staging.db!")

    for db_name in ["final.db", "clientes.db"]:
        if "rol@gmail.com" in final_emails[db_name]:
            print(f"  ✗ rol@gmail.com still present in {db_name}!")

    print("\nDone.")


if __name__ == "__main__":
    main()
