from __future__ import annotations
import json
import os
from typing import Any
from datetime import datetime, timezone


# ===============================================================
# Roles del sistema
# ===============================================================
ROLE_CLIENTE = "socio"
ROLE_ADMIN = "admin"
ROLE_DELIVERY = "delivery"
ROLE_FINANCEOFFICER = "financeofficer"
ROLE_METRICSANALYSER = "metricsanalyser"
ROLE_WEBCOPYWRITER = "webcopywriter"
ROLE_SMEDIASELLER = "smediaseller"
ROLE_YOUTUBER = "youtuber"
ROLE_MAILER = "mailer"
ROLE_CAMPAIGNER = "campaigner"
ROLE_WHATSAPPSLLR = "whatsappseller"
ROLE_SALESMANAGER = "salesmanager"
ROLE_SUPPORTAGENT = "supportagent"
ROLE_PRODUCTMANAGER = "productmanager"
ROLE_EVENTCOORDINATOR = "eventcoordinator"
ROLE_DATAENTRY = "dataentry"
ROLE_PROMOTOR = "promotor"
ROLE_ANALISTA = "analista"
ROLE_DEVELOPER = "developer"
ROLE_CAJERO = "cajero"

ALL_ROLES = [
    ROLE_CLIENTE, ROLE_ADMIN, ROLE_DELIVERY, ROLE_FINANCEOFFICER,
    ROLE_METRICSANALYSER, ROLE_WEBCOPYWRITER, ROLE_SMEDIASELLER,
    ROLE_YOUTUBER, ROLE_MAILER, ROLE_CAMPAIGNER, ROLE_WHATSAPPSLLR,
    ROLE_SALESMANAGER, ROLE_SUPPORTAGENT, ROLE_PRODUCTMANAGER,
    ROLE_EVENTCOORDINATOR, ROLE_DATAENTRY, ROLE_PROMOTOR,
    ROLE_ANALISTA, ROLE_DEVELOPER, ROLE_CAJERO,
]

ROLES_JERARQUIA = {
    ROLE_CLIENTE: 0,
    ROLE_DELIVERY: 1,
    ROLE_MAILER: 1,
    ROLE_WHATSAPPSLLR: 1,
    ROLE_FINANCEOFFICER: 2,
    ROLE_METRICSANALYSER: 2,
    ROLE_WEBCOPYWRITER: 2,
    ROLE_SMEDIASELLER: 2,
    ROLE_YOUTUBER: 2,
    ROLE_CAMPAIGNER: 2,
    ROLE_SALESMANAGER: 2,
    ROLE_SUPPORTAGENT: 2,
    ROLE_PRODUCTMANAGER: 2,
    ROLE_EVENTCOORDINATOR: 2,
    ROLE_DATAENTRY: 2,
    ROLE_PROMOTOR: 1,
    ROLE_ANALISTA: 2,
    ROLE_CAJERO: 1,
    ROLE_DEVELOPER: 3,
    ROLE_ADMIN: 3,
}

ROLE_DISPLAY = {
    "socio": "SOCIO",
    "admin": "ADMIN",
    "delivery": "DELIVERY",
    "financeofficer": "FINANCEOFFICER",
    "metricsanalyser": "METRICSANALYSER",
    "webcopywriter": "WEBCOPYWRITER",
    "smediaseller": "SMEDIASELLER",
    "youtuber": "YOUTUBER",
    "mailer": "MAILER",
    "campaigner": "CAMPAIGNER",
    "whatsappseller": "WHATSAPPSELLER",
    "salesmanager": "SALESMANAGER",
    "supportagent": "SUPPORTAGENT",
    "productmanager": "PRODUCTMANAGER",
    "eventcoordinator": "EVENTCOORDINATOR",
    "dataentry": "DATAENTRY",
    "promotor": "PROMOTOR",
    "analista": "ANALISTA",
    "developer": "DEVELOPER",
    "cajero": "CAJERO",
}


# ===============================================================
# Nombres de bases de datos
# ===============================================================
DB_PRIMARIAS = "primarias"
DB_VENTAS = "ventas"
DB_PROMOTION = "promotion"
DB_SERVCLIENT = "servclient"
DB_EMPLEADOS = "empleados"

ALL_DBS = [DB_PRIMARIAS, DB_VENTAS, DB_PROMOTION, DB_SERVCLIENT, DB_EMPLEADOS]

DB_DISPLAY = {
    DB_PRIMARIAS: "STAGING.DB, FINAL.DB, CLIENTES.DB",
    DB_VENTAS: "VENTAS.DB",
    DB_PROMOTION: "PROMOTION.DB",
    DB_SERVCLIENT: "SERVCLIENT.DB",
    DB_EMPLEADOS: "EMPLEADOS.DB",
}

DB_FILE_MAP = {
    DB_PRIMARIAS: ("staging.db", "final.db", "clientes (PG)"),
    DB_VENTAS: ("ventas.db",),
    DB_PROMOTION: ("promotion.db",),
    DB_SERVCLIENT: ("servclient.db",),
    DB_EMPLEADOS: ("empleados.db",),
}

# Campos ordenados con su número
DB_FIELDS_ORDERED = {
    DB_PRIMARIAS: [
        (1, "DATE"), (2, "CLIENTE_ID"), (3, "ACTIVO"), (4, "FUENTE"),
        (5, "NOMBRE"), (6, "APELLIDO"), (7, "EMAIL"), (8, "EMAIL_VERIFICADO"),
        (9, "WHATSAPP"), (10, "DIRECENVIO"), (11, "PROVINCIA_PAIS"),
        (12, "CP"), (13, "LATITUD"), (14, "LONGITUD"), (15, "ZONA"),
        (16, "DNI"), (17, "USUARIO_DB"), (18, "ROL"), (19, "ORIGEN_DB"),
        (20, "ADMINCOMENT"), (21, "FECHA"), (22, "FECHA_ALTA"),
        (23, "FECHA_BAJA"), (24, "PASSWORD_HASH"), (25, "PASSWORD_SALT"),
    ],
    DB_VENTAS: [
        (1, "JOBSTATUS"), (2, "DELIVSTATUS"), (3, "DELIVDATESENT"),
        (4, "DELIVDATERECEIVED"), (5, "DELIVERYCOMENT"), (6, "PAYMENTDATE"),
        (7, "STATUSFACT"), (8, "FINANCEOFFCOMENT"), (9, "ORGANICKPI"),
        (10, "PAIDKPI"), (11, "SOCIALKPI"), (12, "REFERRALKPI"),
        (13, "DIRECTKPI"), (14, "LCP"), (15, "FID"), (16, "CLS"),
        (17, "CTR"), (18, "KWRANKING"), (19, "PRIMARYKW"),
        (20, "SECONDARYKW"), (21, "BACKLINKS"), (22, "NPS"),
        (23, "ENGAGEMENT RATE"), (24, "METRICSACOMENT"), (25, "USUARIO_DB"),
        (26, "ROL"), (27, "ORIGEN_DB"), (28, "FECHA"),
    ],
    DB_PROMOTION: [
        (1, "WEBARTDATE"), (2, "WEBARTICLE"), (3, "WEBTOPICS"),
        (4, "BACKLINKS"), (5, "WEBCWCOMENT"), (6, "FACEBOOKDOPDATE"),
        (7, "INSTAGRAMDOPDATE"), (8, "LINKEDINDOPDATE"),
        (9, "TIKTOKDOPDATE"), (10, "SOCMEDSCOMENT"), (11, "YOUTVIDEODATE"),
        (12, "YOUTCHANNEL"), (13, "YOUTPCOMENT"), (14, "MAILDATE"),
        (15, "MAILERCOMENT"), (16, "NEWSLETTERDATE"), (17, "NEWSLWCOMENT"),
        (18, "STATUSCAMPAÑA"), (19, "CONTENTCAMPAÑA"), (20, "CPÑASCOMENT"),
        (21, "WHAPDATE"), (22, "WHAPPSALES"), (23, "WHAPCOMMENT"),
        (24, "SALESMANAGCOMENTS"), (25, "USUARIO_DB"), (26, "ROL"),
        (27, "ORIGEN_DB"), (28, "FECHA"),
    ],
    DB_SERVCLIENT: [
        (1, "DATE"), (2, "CLIENTPREFER"), (3, "CLIENTCOMENT"),
        (4, "HISTCOMPRAS"), (5, "STATUSPRODUCTO"),
        (6, "FEEDBACK_PRODUCTO"), (7, "PRODUCTSMERCOMENTS"),
        (8, "STATUSEVENTO"), (9, "EVENTDATE"), (10, "EVENTNAME"),
        (11, "EVENTSCOMENTS"), (12, "STATUSTICKET"), (13, "HISTTICKETS"),
        (14, "MOTIVOSBAJA"), (15, "SUPPAGENTCOMENT"), (16, "USUARIO_DB"),
        (17, "ROL"), (18, "ORIGEN_DB"), (19, "FECHA"),
    ],
    DB_EMPLEADOS: [
        (1, "DATE"), (2, "EMPLE_ID"), (3, "ACTIVO"), (4, "USUARIO_DB"),
        (5, "ROL"), (6, "LABORAL"), (7, "WORKER_MAIL"),
        (8, "WORKER_MAIL_VERIFICADO"), (9, "WORKERWHAPP"), (10, "DIREWORKER"),
        (11, "PROVINCIA_PAIS"), (12, "CP"), (13, "LATITUD"), (14, "LONGITUD"),
        (15, "ZONA"), (16, "DNI"), (17, "SALUD"), (18, "PERFIL_FISICO"),
        (19, "FOTOWORKER"), (20, "AUDIOWORKER"), (21, "MOVILIDAD"),
        (22, "CONTACTO_SEGURIDAD"), (23, "FECHA_ALTA"), (24, "FECHA_BAJA"),
        (25, "TEL_EMPRESA"), (26, "ADMINCOMENT"), (27, "PASSWORD_HASH"),
        (28, "PASSWORD_SALT"),
    ],
}

_NONE = set()


# ===============================================================
# Permisos por defecto (fábrica)
# ===============================================================
def _perm(code: str = "r") -> dict[str, set[str]]:
    roles_map = {
        "admin": {ROLE_ADMIN},
        "delivery": {ROLE_DELIVERY},
        "mailer": {ROLE_MAILER},
        "whatsappseller": {ROLE_WHATSAPPSLLR},
        "financeofficer": {ROLE_FINANCEOFFICER},
        "metricsanalyser": {ROLE_METRICSANALYSER},
        "webcopywriter": {ROLE_WEBCOPYWRITER},
        "smediaseller": {ROLE_SMEDIASELLER},
        "youtuber": {ROLE_YOUTUBER},
        "campaigner": {ROLE_CAMPAIGNER},
        "salesmanager": {ROLE_SALESMANAGER},
        "supportagent": {ROLE_SUPPORTAGENT},
        "productmanager": {ROLE_PRODUCTMANAGER},
        "eventcoordinator": {ROLE_EVENTCOORDINATOR},
        "dataentry": {ROLE_DATAENTRY},
        "promotor": {ROLE_PROMOTOR},
        "socio": {ROLE_CLIENTE},
        "analista": {ROLE_ANALISTA},
        "developer": {ROLE_DEVELOPER},
        "cajero": {ROLE_CAJERO},
        "admin+dataentry": {ROLE_ADMIN, ROLE_DATAENTRY},
        "delivery+admin+dentry": {ROLE_DELIVERY, ROLE_ADMIN, ROLE_DATAENTRY},
    }
    parts = code.split("/")
    read_roles = {"*"} if parts[0] == "all" else (roles_map.get(parts[0], _NONE))
    create_roles = {"*"} if parts[1] == "all" else (roles_map.get(parts[1], _NONE)) if len(parts) > 1 else _NONE
    return {"read": set(read_roles), "create": set(create_roles)}


def _build_default_perms() -> dict[str, dict[str, dict[str, list[str]]]]:
    P = {}
    # Admin tiene READ + CREATE en todos los campos.
    # Los demás roles inician con NONE (el Admin los asigna
    # desde el panel TkinterAdmin).
    for db_name in ALL_DBS:
        db = P[db_name] = {}
        for _num, field_name in DB_FIELDS_ORDERED.get(db_name, []):
            db[field_name] = {"read": ["admin"], "create": ["admin"]}
    return P


# ===============================================================
# Persistencia JSON
# ===============================================================
PERMISSIONS_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "permissions.json",
)

_permissions_cache: dict | None = None


def _load_permissions() -> dict:
    global _permissions_cache
    if _permissions_cache is not None:
        return _permissions_cache
    if os.path.exists(PERMISSIONS_FILE):
        with open(PERMISSIONS_FILE, "r") as f:
            raw = json.load(f)
    else:
        raw = _build_default_perms()
        _save_permissions(raw)
    _permissions_cache = raw
    return raw


def _save_permissions(perms: dict) -> None:
    os.makedirs(os.path.dirname(PERMISSIONS_FILE), exist_ok=True)
    with open(PERMISSIONS_FILE, "w") as f:
        json.dump(perms, f, indent=2, ensure_ascii=False)


def reload_permissions() -> dict:
    global _permissions_cache
    _permissions_cache = None
    return _load_permissions()


def get_permissions() -> dict:
    return _load_permissions()


def save_permissions(perms: dict) -> None:
    global _permissions_cache
    _permissions_cache = perms
    _save_permissions(perms)


def reset_permissions() -> dict:
    perms = _build_default_perms()
    save_permissions(perms)
    return perms


# ===============================================================
# Normalización campo ↔ nombre DB interno
# ===============================================================
_FIELD_TO_LOWER = {}

for _db_name, _fields in DB_FIELDS_ORDERED.items():
    for _num, _fn in _fields:
        _FIELD_TO_LOWER[_fn.lower()] = (db_name, _fn) if False else (
            _db_name, _fn
        )


def resolve_field(field_name: str) -> tuple[str, str] | None:
    fn_lower = field_name.lower().replace(" ", "_")
    for db_name, fields in DB_FIELDS_ORDERED.items():
        for num, fn in fields:
            if fn.lower() == fn_lower or fn.lower().replace(" ", "_") == fn_lower:
                return db_name, fn
    return None


# ===============================================================
# Funciones de consulta
# ===============================================================

def _resolve_role(rol: str | None) -> str:
    return rol if rol in ALL_ROLES else ROLE_CLIENTE


def puede_leer_campo_en_db(
    db_name: str, rol: str | None, campo: str
) -> bool:
    perms = _load_permissions().get(db_name, {}).get(campo)
    if not perms:
        return False
    return "*" in perms["read"] or _resolve_role(rol) in perms["read"]


def puede_crear_campo_en_db(
    db_name: str, rol: str | None, campo: str
) -> bool:
    perms = _load_permissions().get(db_name, {}).get(campo)
    if not perms:
        return False
    return "*" in perms["create"] or _resolve_role(rol) in perms["create"]


def puede_leer_campo(rol: str | None, campo: str) -> bool:
    for db_name in ALL_DBS:
        perms = _load_permissions().get(db_name, {}).get(campo)
        if perms is not None:
            return "*" in perms["read"] or _resolve_role(rol) in perms["read"]
    return False


def puede_crear_campo(rol: str | None, campo: str) -> bool:
    for db_name in ALL_DBS:
        perms = _load_permissions().get(db_name, {}).get(campo)
        if perms is not None:
            return "*" in perms["create"] or _resolve_role(rol) in perms["create"]
    return False


def filtrar_campos_lectura(
    rol: str | None, datos: dict[str, Any], db_name: str | None = None
) -> dict[str, Any]:
    filtrado = {}
    dbs = [db_name] if db_name else ALL_DBS
    for campo, valor in datos.items():
        found = False
        for dn in dbs:
            perms = _load_permissions().get(dn, {}).get(campo)
            if perms is not None:
                if "*" in perms["read"] or _resolve_role(rol) in perms["read"]:
                    filtrado[campo] = valor
                found = True
                break
        if not found:
            filtrado[campo] = valor
    return filtrado


def get_fields_for_roles(roles: set[str]) -> dict[str, list[tuple[int, str, str]]]:
    """Returns {db_name: [(num, field_name, permiso), ...]} for given roles."""
    result = {}
    perms = _load_permissions()
    for db_name in ALL_DBS:
        entries = []
        db_perms = perms.get(db_name, {})
        for num, fn in DB_FIELDS_ORDERED.get(db_name, []):
            fp = db_perms.get(fn, {"read": [], "create": []})
            read_set = set(fp["read"])
            create_set = set(fp["create"])
            read_matches = "*" in fp["read"] or bool(read_set & roles)
            create_matches = "*" in fp["create"] or bool(create_set & roles)
            if read_matches or create_matches:
                perm_type = "READ" if read_matches else "CREATE"
                if read_matches and create_matches:
                    perm_type = "CREATE"
                elif not read_matches and create_matches:
                    perm_type = "CREATE"
                elif read_matches and not create_matches:
                    perm_type = "READ"
                entries.append((num, fn, perm_type))
        if entries:
            result[db_name] = entries
    return result


def get_roles_for_field(db_name: str, field: str) -> dict[str, list[str]]:
    """Returns {read: [roles], create: [roles]} for a field in a DB."""
    perms = _load_permissions().get(db_name, {}).get(field, {"read": [], "create": []})
    return {
        "read": list(perms.get("read", [])),
        "create": list(perms.get("create", [])),
    }


def set_field_permission(
    db_name: str, field: str, perm_type: str, roles: list[str]
) -> None:
    perms = _load_permissions()
    if db_name not in perms:
        perms[db_name] = {}
    if field not in perms[db_name]:
        perms[db_name][field] = {"read": [], "create": []}
    perms[db_name][field][perm_type] = sorted(set(roles))
    save_permissions(perms)


# ===============================================================
# DATE immutability
# ===============================================================
def es_fecha_pasada(fecha: datetime | str | None) -> bool:
    if fecha is None:
        return False
    if isinstance(fecha, str):
        for fmt in ("%d-%m-%Y", "%d-%m-%Y %H:%M:%S", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
            try:
                fecha = datetime.strptime(fecha, fmt)
                break
            except (ValueError, TypeError):
                continue
        else:
            return False
    ahora = datetime.now(timezone.utc)
    return fecha < ahora


def fecha_actual_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
