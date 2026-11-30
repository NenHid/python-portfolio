"""
app/cifrado.py — Cifrado en reposo de campos sensibles (apellido y
direcciones) en las bases de datos de Salud Natura.

Usa su propia clave DB_ENC_KEY (distinta de la DRIVE_ENC_KEY del token
de Google Drive) almacenada en el archivo .env del proyecto.

Los textos que no se pueden descifrar (datos legacy en claro o escritos
por otra herramienta) se devuelven tal cual, para no romper lecturas.
"""
import os
from dotenv import load_dotenv

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

SENSIBLES_COLS = ("APELLIDO", "apellido", "DIRECENVIO", "direcenvio",
                  "DIREWORKER", "direworker", "DIRECCION1", "direccion1",
                  "DIRECCION2", "direccion2",
                  "DIRECCION_COMPLETA", "direccion_completa")


def _guardar_env(clave: str, valor: str):
    env_path = os.path.join(PROJECT_ROOT, ".env")
    try:
        lineas = []
        existe = False
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                lineas = f.readlines()
            for i, linea in enumerate(lineas):
                if linea.strip().startswith(clave + "="):
                    lineas[i] = f"{clave}={valor}\n"
                    existe = True
                    break
        if not existe:
            lineas.append(f"\n{clave}={valor}\n")
        with open(env_path, "w", encoding="utf-8") as f:
            f.writelines(lineas)
    except Exception:
        pass


def _clave_datos():
    try:
        from cryptography.fernet import Fernet
    except BaseException:
        return None
    clave = os.getenv("DB_ENC_KEY", "")
    if not clave:
        clave = Fernet.generate_key().decode()
        _guardar_env("DB_ENC_KEY", clave)
        os.environ["DB_ENC_KEY"] = clave
    try:
        return Fernet(clave.encode())
    except Exception:
        return None


def _clave_drive():
    """Clave Fernet dedicada al token OAuth de Google Drive (DRIVE_ENC_KEY)."""
    try:
        from cryptography.fernet import Fernet
    except BaseException:
        return None
    clave = os.getenv("DRIVE_ENC_KEY", "")
    if not clave:
        clave = Fernet.generate_key().decode()
        _guardar_env("DRIVE_ENC_KEY", clave)
        os.environ["DRIVE_ENC_KEY"] = clave
    try:
        return Fernet(clave.encode())
    except Exception:
        return None


def _cifrar_drive_token(token: str) -> str:
    if not token:
        return token
    f = _clave_drive()
    if not f:
        return token
    try:
        return f.encrypt(token.encode()).decode()
    except Exception:
        return token


def _descifrar_drive_token(cifrado: str) -> str:
    if not cifrado:
        return cifrado
    f = _clave_drive()
    if not f:
        return cifrado
    try:
        return f.decrypt(cifrado.encode()).decode()
    except Exception:
        return cifrado


def _cifrar_campo(valor):
    if valor is None or valor == "" or not isinstance(valor, str):
        return valor
    f = _clave_datos()
    if not f:
        return valor
    try:
        return f.encrypt(valor.encode()).decode()
    except Exception:
        return valor


def _descifrar_campo(valor):
    if valor is None or valor == "":
        return valor
    f = _clave_datos()
    if not f:
        return valor
    try:
        return f.decrypt(valor.encode()).decode()
    except Exception:
        return valor


def _descifrar_registro(rec: dict) -> dict:
    if not isinstance(rec, dict):
        return rec
    for k, v in list(rec.items()):
        if v is not None and k.upper() in SENSIBLES_COLS:
            rec[k] = _descifrar_campo(v)
    return rec


def _descifrar_registros(rows) -> list[dict]:
    return [_descifrar_registro(r) for r in rows]


def _cifrar_registro(rec: dict) -> dict:
    if not isinstance(rec, dict):
        return rec
    for k, v in list(rec.items()):
        if v is not None and k.upper() in SENSIBLES_COLS:
            rec[k] = _cifrar_campo(v)
    return rec
