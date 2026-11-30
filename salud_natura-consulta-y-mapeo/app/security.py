import re
import html
import sqlite3
import os
from typing import Any
from datetime import datetime

from app.cifrado import _cifrar_campo


def formato_date(dt: datetime | None = None) -> str:
    return (dt or datetime.now()).strftime("%d-%m-%Y")


def formato_fecha(dt: datetime | None = None) -> str:
    return (dt or datetime.now()).strftime("%d-%m-%Y %H:%M:%S")


DB_NAME_MALICIOSOS = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "maliciosos.db",
)

PATRONES_SOSPECHOSOS: list[tuple[str, str]] = [
    (r"(?i)\bDROP\s+(TABLE|DATABASE|INDEX)\b", "Intento de DROP TABLE/DATABASE"),
    (r"(?i)\bOR\s+1=1\b", "Intento de SQLi con OR 1=1"),
    (r"(?i)\bUNION\s+SELECT\b", "Intento de SQLi con UNION SELECT"),
    (r"(?i)<script[^>]*>", "Intento de XSS con <script>"),
    (r"(?i)javascript:", "Intento de XSS con javascript:"),
    (r"(?i)onerror\s*=", "Intento de XSS con onerror"),
    (r"(?i)onload\s*=", "Intento de XSS con onload"),
    (r"(?i);\s*(SELECT|DROP|INSERT|UPDATE|DELETE)", "Intento de SQLi con comando múltiple"),
    (r"(?i)--", "Intento de SQLi con comentario"),
    (r"(?i)exec\s*\(", "Intento de exec()"),
    (r"(?i)\bxp_cmdshell\b", "Intento de xp_cmdshell"),
    (r"(?i)\bpg_sleep\b", "Intento de pg_sleep"),
    (r"(?i)\bWAITFOR\s+DELAY\b", "Intento de WAITFOR DELAY"),
    (r"(?i)\bLOAD_FILE\b", "Intento de LOAD_FILE"),
    (r"(?i)/\*", "Intento de SQLi con comentario bloque"),
    (r"(?i)'(?:OR|AND)\s*'", "Intento de SQLi con tautología"),
    (r"(?i)\bALTER\s+TABLE\b", "Intento de ALTER TABLE"),
    (r"(?i)\bCREATE\s+TABLE\b", "Intento de CREATE TABLE"),
    (r"(?i)\bINTO\s+OUTFILE\b", "Intento de INTO OUTFILE"),
    (r"(?i)\bINTO\s+DUMPFILE\b", "Intento de INTO DUMPFILE"),
    (r"(?i)\bINFORMATION_SCHEMA\b", "Intento de INFORMATION_SCHEMA"),
    (r"(?i)\bSLEEP\s*\(", "Intento de SLEEP()"),
    (r"(?i)\bBENCHMARK\s*\(", "Intento de BENCHMARK()"),
]


class SecurityAuditor:
    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or DB_NAME_MALICIOSOS
        self._init_db()

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
        CREATE TABLE IF NOT EXISTS intentos_maliciosos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email_sospechoso TEXT,
            nombre TEXT,
            apellido TEXT,
            email TEXT,
            whatsapp TEXT,
            provincia_pais TEXT,
            tipo TEXT,
            comentarios_auditoria TEXT,
            explicacion TEXT,
            input_sospechoso TEXT,
            campo_sospechoso TEXT,
            modulo_deteccion TEXT,
            consultusuario TEXT,
            fechaconsulta TEXT,
            date TIMESTAMP,
            usuario_db TEXT,
            rol TEXT,
            worker_mail TEXT,
            workerwhapp TEXT,
            origen_db TEXT,
            fecha TEXT,
            fuente TEXT
        )
        """)
        for col in ("date", "usuario_db", "rol", "worker_mail", "workerwhapp", "origen_db", "fecha", "fuente", "input_sospechoso", "campo_sospechoso", "modulo_deteccion", "consultusuario", "fechaconsulta"):
            try:
                conn.execute(f"ALTER TABLE intentos_maliciosos ADD COLUMN {col} TEXT")
            except sqlite3.OperationalError:
                pass
        conn.commit()
        conn.close()

    def audit(
        self, datos: dict[str, Any], metadata: dict[str, Any] | None = None
    ) -> tuple[bool, dict[str, Any], str]:
        metadata = metadata or {}
        for campo, valor in datos.items():
            if isinstance(valor, str):
                for patron, razon in PATRONES_SOSPECHOSOS:
                    if re.search(patron, valor):
                        self._guardar_intento(
                            date=formato_date(),
                            fecha=formato_fecha(),
                            email_sospechoso=valor,
                            input_sospechoso=valor,
                            campo_sospechoso=campo,
                            modulo_deteccion=metadata.get("modulo_deteccion", "SecurityAuditor"),
                            consultusuario=metadata.get("usuario_db", ""),
                            fechaconsulta=formato_fecha(),
                            origen_db=metadata.get("origen_db", ""),
                            usuario_db=metadata.get("usuario_db", ""),
                            rol=metadata.get("rol", ""),
                            fuente=metadata.get("fuente", "web"),
                            nombre=datos.get("nombre", ""),
                            apellido=datos.get("apellido", ""),
                            email=datos.get("email", ""),
                            whatsapp=datos.get("whatsapp", ""),
                            provincia_pais=datos.get("provincia_pais", ""),
                            tipo=metadata.get("tipo_intento", "desconocido"),
                            comentarios=f"Detectado por SecurityAuditor: {razon}",
                            explicacion=razon,
                        )
                        return False, {}, f"Actividad sospechosa detectada: {razon}"
        datos_limpios = {k: self._sanitizar(v) for k, v in datos.items()}
        return True, datos_limpios, ""

    @staticmethod
    def _sanitizar(valor: Any) -> Any:
        if isinstance(valor, str):
            return html.escape(valor.strip())
        return valor

    def _guardar_intento(self, **kwargs):
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            """
            INSERT INTO intentos_maliciosos
                (email_sospechoso, nombre, apellido, email, whatsapp, provincia_pais,
                 tipo, comentarios_auditoria, explicacion,
                 input_sospechoso, campo_sospechoso, modulo_deteccion, consultusuario, fechaconsulta,
                 date, usuario_db, rol, worker_mail, workerwhapp, origen_db, fecha, fuente)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                kwargs.get("email_sospechoso", ""),
                kwargs.get("nombre", ""),
                _cifrar_campo(kwargs.get("apellido", "")),
                kwargs.get("email", ""),
                kwargs.get("whatsapp", ""),
                kwargs.get("provincia_pais", ""),
                kwargs.get("tipo", ""),
                kwargs.get("comentarios", ""),
                kwargs.get("explicacion", ""),
                kwargs.get("input_sospechoso", ""),
                kwargs.get("campo_sospechoso", ""),
                kwargs.get("modulo_deteccion", ""),
                kwargs.get("consultusuario", ""),
                kwargs.get("fechaconsulta", ""),
                kwargs.get("date", formato_date()),
                kwargs.get("usuario_db", ""),
                kwargs.get("rol", ""),
                kwargs.get("worker_mail", ""),
                kwargs.get("workerwhapp", ""),
                kwargs.get("origen_db", ""),
                kwargs.get("fecha", formato_fecha()),
                kwargs.get("fuente", "web"),
            ),
        )
        conn.commit()
        conn.close()


def validar_password(password: str) -> tuple[bool, str]:
    if len(password) < 12:
        return False, "La contraseña debe tener al menos 12 caracteres"
    if not re.search(r"[A-Z]", password):
        return False, "Debe contener al menos una mayúscula"
    if not re.search(r"[a-z]", password):
        return False, "Debe contener al menos una minúscula"
    if not re.search(r"[0-9]", password):
        return False, "Debe contener al menos un número"
    if not re.search(r"[@$!%*?&]", password):
        return False, "Debe contener al menos un símbolo especial (@$!%*?&)"
    return True, ""
