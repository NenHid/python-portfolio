from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import asyncio
from datetime import datetime, timedelta, timezone

from auth.config import auth_settings
from auth.database import get_db
from auth.models import Usuario
from auth.schemas import (
    RegistroRequest, LoginRequest, UsuarioResponse,
    TokenResponse, ActualizarCamposRequest,
)
from auth.email_utils import enviar_email_verificacion
from app.permissions import (
    puede_leer_campo, puede_crear_campo, filtrar_campos_lectura,
    es_fecha_pasada, fecha_actual_iso,
    ROLE_CLIENTE, ROLE_ADMIN, ROLE_DATAENTRY,
)
from app.security import SecurityAuditor, validar_password, formato_date, formato_fecha

router = APIRouter(prefix="/auth", tags=["auth"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()


# ── Utils ──


def _crear_token(data: dict, minutos: int | None = None) -> str:
    payload = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=minutos or auth_settings.jwt_expire_minutes
    )
    payload["exp"] = expire
    return jwt.encode(payload, auth_settings.secret_key, algorithm=auth_settings.jwt_algorithm)


async def _usuario_actual(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> Usuario:
    token = credentials.credentials
    try:
        payload = jwt.decode(
            token, auth_settings.secret_key, algorithms=[auth_settings.jwt_algorithm]
        )
        usuario_id: int = payload.get("sub")
        if usuario_id is None:
            raise HTTPException(status_code=401, detail="Token inválido")
    except JWTError:
        raise HTTPException(status_code=401, detail="Token inválido o expirado")

    result = await db.execute(select(Usuario).where(Usuario.id == usuario_id))
    usuario = result.scalar_one_or_none()
    if usuario is None or not usuario.activo:
        raise HTTPException(status_code=401, detail="Usuario no encontrado o desactivado")
    return usuario


def _responder_con_permisos(usuario: Usuario, datos: dict) -> dict:
    rol = usuario.rol
    filtrado = filtrar_campos_lectura(rol, datos)
    # Always include id and email
    filtrado["id"] = datos.get("id")
    filtrado["email"] = datos.get("email")
    return filtrado


# ── Endpoints ──


@router.post("/registro", status_code=201)
async def registro(body: RegistroRequest, db: AsyncSession = Depends(get_db)):
    existente = await db.execute(select(Usuario).where(Usuario.email == body.email))
    if existente.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="El email ya está registrado")

    ok_pwd, razon_pwd = validar_password(body.password)
    if not ok_pwd:
        raise HTTPException(status_code=400, detail=razon_pwd)

    usuario = Usuario(
        nombre_completo=body.nombre_completo,
        email=body.email,
        password_hash=pwd_context.hash(body.password),
        whatsapp=body.whatsapp,
        ubicacion=body.ubicacion,
        rol=ROLE_CLIENTE,
        date=formato_date(),
        usuario_db=body.nombre_completo,
        fecha=formato_fecha(),
    )
    db.add(usuario)
    await db.commit()
    await db.refresh(usuario)

    token_verif = _crear_token({"sub": usuario.id, "tipo": "verificacion"}, minutos=1440)
    try:
        asyncio.get_running_loop().run_in_executor(
            None, enviar_email_verificacion, usuario.email, token_verif
        )
    except Exception:
        pass

    return _responder_con_permisos(
        usuario, {c.name: getattr(usuario, c.name) for c in usuario.__table__.columns}
    )


@router.get("/verificar/{token}")
async def verificar_email(token: str, db: AsyncSession = Depends(get_db)):
    try:
        payload = jwt.decode(
            token, auth_settings.secret_key, algorithms=[auth_settings.jwt_algorithm]
        )
        usuario_id: int = payload.get("sub")
        if payload.get("tipo") != "verificacion":
            raise HTTPException(status_code=400, detail="Token inválido")
    except JWTError:
        raise HTTPException(status_code=400, detail="Token inválido o expirado")

    result = await db.execute(select(Usuario).where(Usuario.id == usuario_id))
    usuario = result.scalar_one_or_none()
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    usuario.email_verificado = True
    await db.commit()
    return {"mensaje": "Email verificado correctamente"}


@router.post("/login")
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    auditor = SecurityAuditor()
    ok, _, razon = auditor.audit(
        {"email": body.email, "password": body.password},
        {"origen_db": "auth_login"},
    )
    if not ok:
        raise HTTPException(status_code=403, detail=razon)

    result = await db.execute(select(Usuario).where(Usuario.email == body.email))
    usuario = result.scalar_one_or_none()
    if not usuario or not pwd_context.verify(body.password, usuario.password_hash):
        raise HTTPException(status_code=401, detail="Email o contraseña incorrectos")
    if not usuario.activo:
        raise HTTPException(status_code=401, detail="Cuenta desactivada")

    token = _crear_token({"sub": usuario.id, "rol": usuario.rol})
    datos = {c.name: getattr(usuario, c.name) for c in usuario.__table__.columns}
    return {
        "access_token": token,
        "token_type": "bearer",
        "usuario": _responder_con_permisos(usuario, datos),
    }


@router.post("/logout", status_code=200)
async def logout(usuario: Usuario = Depends(_usuario_actual)):
    return {"mensaje": "Sesión cerrada. Descarta el token del lado del cliente."}


@router.get("/perfil")
async def perfil(usuario: Usuario = Depends(_usuario_actual)):
    datos = {c.name: getattr(usuario, c.name) for c in usuario.__table__.columns}
    return _responder_con_permisos(usuario, datos)


@router.post("/usuarios/{usuario_id}/baja", status_code=200)
async def baja_usuario(
    usuario_id: int,
    usuario: Usuario = Depends(_usuario_actual),
    db: AsyncSession = Depends(get_db),
):
    if usuario.id != usuario_id:
        raise HTTPException(status_code=403, detail="No puedes dar de baja a otro usuario")

    usuario.activo = False
    usuario.fecha_baja = datetime.now(timezone.utc)
    await db.commit()
    return {"mensaje": "Cuenta dada de baja correctamente"}


# ── Endpoints protegidos por rol ──

@router.put("/usuarios/{usuario_id}/campos", status_code=200)
async def actualizar_campos_usuario(
    usuario_id: int,
    body: ActualizarCamposRequest,
    current_user: Usuario = Depends(_usuario_actual),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Usuario).where(Usuario.id == usuario_id))
    target = result.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    if current_user.rol not in (ROLE_ADMIN, ROLE_DATAENTRY):
        raise HTTPException(status_code=403, detail="No tienes permisos para modificar usuarios")

    if es_fecha_pasada(target.date):
        raise HTTPException(
            status_code=400,
            detail="El registro tiene una DATE pasada y no puede modificarse. "
                   "Crea un nuevo registro con DATE actual.",
        )

    updates = {}
    for campo, valor in body.model_dump(exclude_none=True).items():
        if puede_crear_campo(current_user.rol, campo):
            updates[campo] = valor

    if not updates:
        raise HTTPException(status_code=400, detail="No hay campos válidos para actualizar")

    updates["date"] = formato_date()
    for campo, valor in updates.items():
        setattr(target, campo, valor)
    await db.commit()
    await db.refresh(target)

    datos = {c.name: getattr(target, c.name) for c in target.__table__.columns}
    return _responder_con_permisos(current_user, datos)


@router.get("/usuarios/{usuario_id}/admincoment", status_code=200)
async def obtener_admincoment(
    usuario_id: int,
    current_user: Usuario = Depends(_usuario_actual),
    db: AsyncSession = Depends(get_db),
):
    if current_user.rol not in (ROLE_ADMIN, ROLE_DATAENTRY):
        raise HTTPException(status_code=403, detail="Solo Admin o DataEntry pueden leer ADMINCOMENT")

    result = await db.execute(select(Usuario).where(Usuario.id == usuario_id))
    target = result.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    return {"admincoment": target.admincoment}


# ── Admin endpoints protegidos ──

@router.get("/admin/usuarios", status_code=200)
async def listar_usuarios_admin(
    current_user: Usuario = Depends(_usuario_actual),
    db: AsyncSession = Depends(get_db),
):
    if current_user.rol not in (ROLE_ADMIN, ROLE_DATAENTRY):
        raise HTTPException(status_code=403, detail="Acceso denegado")
    result = await db.execute(select(Usuario).order_by(Usuario.id.desc()))
    usuarios = result.scalars().all()
    return [
        _responder_con_permisos(
            current_user,
            {c.name: getattr(u, c.name) for c in u.__table__.columns},
        )
        for u in usuarios
    ]


@router.put("/admin/usuarios/{usuario_id}/rol", status_code=200)
async def cambiar_rol(
    usuario_id: int,
    nuevo_rol: str,
    current_user: Usuario = Depends(_usuario_actual),
    db: AsyncSession = Depends(get_db),
):
    if current_user.rol != ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="Solo Admin puede cambiar roles")

    valid_roles = ("socio", "delivery", "mailer", "whatsappseller", "dataentry",
                   "admin", "promotor", "analista", "developer", "cajero")
    if nuevo_rol not in valid_roles:
        raise HTTPException(status_code=400, detail=f"Rol inválido. Válidos: {', '.join(valid_roles)}")

    result = await db.execute(select(Usuario).where(Usuario.id == usuario_id))
    target = result.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    target.rol = nuevo_rol
    target.date = formato_date()
    await db.commit()
    return {"mensaje": f"Rol cambiado a {nuevo_rol}"}
