"""
configurar_test.py — Reemplaza los placeholders del código por los datos
de la persona que va a probar la aplicación.

Uso:
    python tests/configurar_test.py            # interactivo: reemplaza y reporta
    python tests/configurar_test.py --check    # solo informa qué se reemplazaría

Placeholders que reemplaza (idempotente: si ya no aparecen, no hace nada):
    - 5491100000000  →  su WhatsApp (consulta_db.py: teléfonos de prueba)
    - promotor.prueba@gmail.com  →  su email (seed_test_data.py)
    - contacto@saludnatura.example  →  su email (app/config.py,
      app/templates/index.html, .env.example, .agents/agent.md, .env)
    - Titular en .agents/agent.md  →  su nombre y apellido (opcional)

Después de configurar, ejecute borrar.py y seed_test_data.py para poblar
las bases con sus datos de prueba.
"""
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECK = "--check" in sys.argv

PLACEHOLDER_WHAPP = "5491100000000"
PLACEHOLDER_EMAIL_SEED = "promotor.prueba@gmail.com"
PLACEHOLDER_EMAIL = "contacto@saludnatura.example"

ARCHIVOS_WHAPP = ["consulta_db.py"]
ARCHIVOS_EMAIL_SEED = ["seed_test_data.py"]
ARCHIVOS_EMAIL = ["app/config.py", "app/templates/index.html",
                  ".env.example", ".agents/agent.md"]

TITULAR_RE = re.compile(r"^(-\s*)?\*\*Titular:\*\*.*$", re.MULTILINE)


def _leer(rel: str) -> str:
    with open(os.path.join(BASE, rel), "r", encoding="utf-8") as f:
        return f.read()


def _escribir(rel: str, contenido: str) -> None:
    with open(os.path.join(BASE, rel), "w", encoding="utf-8") as f:
        f.write(contenido)


def _reemplazar_en(rel: str, viejo: str, nuevo: str, reportes: list) -> int:
    ruta = os.path.join(BASE, rel)
    if not os.path.exists(ruta):
        return 0
    contenido = _leer(rel)
    cantidad = contenido.count(viejo)
    if cantidad:
        contenido = contenido.replace(viejo, nuevo)
        if not CHECK:
            _escribir(rel, contenido)
        reportes.append((rel, viejo, cantidad))
    return cantidad


def main():
    if not CHECK:
        print("Configuración para probar Salud Natura")
        print("-" * 45)
        email = input("Email de contacto (recibirá los mails de prueba): ").strip()
        while not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
            email = input("  Email inválido, reintente: ").strip()
        whatsapp = input("WhatsApp con código de país (ej. 5491122334455): ").strip()
        while not re.match(r"^\+?\d{8,15}$", whatsapp):
            whatsapp = input("  WhatsApp inválido, reintente: ").strip()
        nombre = input("Nombre y apellido del titular (opcional, Enter para omitir): ").strip()
    else:
        email, whatsapp, nombre = "", "", ""

    reportes: list[tuple[str, str, int]] = []
    for rel in ARCHIVOS_WHAPP:
        _reemplazar_en(rel, PLACEHOLDER_WHAPP, whatsapp, reportes)
    for rel in ARCHIVOS_EMAIL_SEED:
        _reemplazar_en(rel, PLACEHOLDER_EMAIL_SEED, email, reportes)
    for rel in ARCHIVOS_EMAIL:
        _reemplazar_en(rel, PLACEHOLDER_EMAIL, email, reportes)

    env_path = os.path.join(BASE, ".env")
    if os.path.exists(env_path):
        contenido = _leer(".env")
        linea_vieja = f"CONTACT_EMAIL={PLACEHOLDER_EMAIL}"
        if linea_vieja in contenido:
            contenido = contenido.replace(linea_vieja, f"CONTACT_EMAIL={email}")
            if not CHECK:
                _escribir(".env", contenido)
            reportes.append((".env", linea_vieja, 1))

    if nombre and not CHECK:
        contenido = _leer(".agents/agent.md")
        nuevo_c = TITULAR_RE.sub(lambda m: (m.group(1) or "") + "**Titular:** " + nombre, contenido)
        if nuevo_c != contenido:
            _escribir(".agents/agent.md", nuevo_c)
            reportes.append((".agents/agent.md", "- **Titular:** ...", 1))

    print("\n" + "=" * 50)
    if CHECK:
        print("ESTADO ACTUAL (--check)")
    else:
        print("REEMPLAZOS APLICADOS")
    if not reportes:
        print("No se encontró ningún placeholder: todo ya está configurado.")
    for rel, viejo, cantidad in reportes:
        print(f"  {rel}: {cantidad} × {viejo[:45]}")
    if CHECK:
        print("Ejecute sin --check para aplicar.")
    else:
        print("\nSiguiente paso: corra  python seed_test_data.py  y  python borrar.py")
        print("para poblar las bases con sus datos de prueba.")


if __name__ == "__main__":
    main()
