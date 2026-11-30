from fastapi import FastAPI, Form, Request, Depends, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from contextlib import asynccontextmanager
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import init_db, get_db
from app.models import RemedioIn, UsuarioIn
from app.permissions import ROLE_ADMIN, ROLE_DATAENTRY, ROLE_DEVELOPER
from app.security import SecurityAuditor, formato_date, formato_fecha
from app.cifrado import _cifrar_campo, _descifrar_registros
from auth.database import engine as auth_engine
from auth.models import Base as AuthBase, Usuario
from auth.routes import router as auth_router, _usuario_actual


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    async with auth_engine.begin() as conn:
        await conn.run_sync(AuthBase.metadata.create_all)
    yield
    await auth_engine.dispose()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")
app.include_router(auth_router)


@app.get("/login")
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


@app.get("/registro")
async def registro_page(request: Request):
    return templates.TemplateResponse("registro.html", {"request": request})


@app.get("/")
async def home(request: Request):
    return templates.TemplateResponse("index.html", {
        "request": request,
        "settings": settings,
    })


@app.get("/grimorio")
async def grimorio(request: Request):
    return templates.TemplateResponse("grimorio.html", {
        "request": request,
    })


@app.get("/botiquin")
async def botiquin(request: Request):
    return templates.TemplateResponse("botiquin.html", {"request": request})


@app.get("/taller")
async def taller(request: Request):
    return templates.TemplateResponse("taller.html", {
        "request": request,
        "settings": settings,
    })


@app.get("/health")
async def health():
    return {"status": "ok"}


# ── Dependencias de rol ──

async def _requerir_admin(
    current_user: Usuario = Depends(_usuario_actual),
) -> Usuario:
    if current_user.rol not in (ROLE_ADMIN, ROLE_DATAENTRY):
        raise HTTPException(status_code=403, detail="Acceso denegado. Se requiere rol Admin o DataEntry.")
    return current_user


async def _requerir_developer(
    current_user: Usuario = Depends(_usuario_actual),
) -> Usuario:
    if current_user.rol != ROLE_DEVELOPER:
        raise HTTPException(status_code=403, detail="Acceso denegado. Se requiere rol Developer.")
    return current_user


@app.get("/api/remedios")
async def listar_remedios():
    conn = get_db()
    remedios = [dict(r) for r in conn.execute("SELECT * FROM base_conocimiento_salud").fetchall()]
    conn.close()
    return {"ok": True, "data": remedios}


@app.get("/api/botiquin")
async def listar_botiquin():
    conn = get_db()
    # Calcular índice del grimorio (posición 0-based en lista ordenada por id_remedio)
    idx_map = {r[0]: i for i, r in enumerate(
        conn.execute("SELECT id_remedio FROM base_conocimiento_salud ORDER BY id_remedio").fetchall()
    )}
    rows = []
    for r in conn.execute("SELECT * FROM botiquin ORDER BY id").fetchall():
        item = dict(r)
        item["grimorio_idx"] = idx_map.get(item.get("id_remedio"), None)
        rows.append(item)
    conn.close()
    return {"ok": True, "data": rows}


@app.get("/api/plantas")
async def listar_plantas():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM base_conocimiento_salud ORDER BY id_remedio").fetchall()]
    conn.close()
    for r in rows:
        img_url = r.get("imagen_url") or ""
        r["imagen"] = img_url.split("/")[-1] if img_url else ""
    return {"ok": True, "plantas": rows}


@app.get("/api/remedios/{id_remedio}")
async def obtener_remedio(id_remedio: int):
    conn = get_db()
    remedio = conn.execute("SELECT * FROM base_conocimiento_salud WHERE id_remedio = ?", (id_remedio,)).fetchone()
    conn.close()
    if not remedio:
        return {"ok": False, "error": "Remedio no encontrado"}
    return {"ok": True, "data": dict(remedio)}


@app.post("/api/remedios")
async def crear_remedio(remedio: RemedioIn):
    auditor = SecurityAuditor()
    ok, datos_limpios, razon = auditor.audit(
        remedio.model_dump(exclude_none=True),
        {"origen_db": "api"},
    )
    if not ok:
        raise HTTPException(status_code=403, detail=razon)
    conn = get_db()
    cursor = conn.execute(
        "INSERT INTO base_conocimiento_salud (nombre_remedio, planta_base, propiedades, contraindicaciones, dosificacion, link_articulo_web) VALUES (?, ?, ?, ?, ?, ?)",
        (datos_limpios.get("nombre_remedio"), datos_limpios.get("planta_base"), datos_limpios.get("propiedades"), datos_limpios.get("contraindicaciones"), datos_limpios.get("dosificacion"), datos_limpios.get("link_articulo_web")),
    )
    conn.commit()
    id_nuevo = cursor.lastrowid
    conn.close()
    return {"ok": True, "id_remedio": id_nuevo}


@app.post("/api/usuarios")
async def registrar_usuario(usuario: UsuarioIn):
    auditor = SecurityAuditor()
    ok, datos_limpios, razon = auditor.audit(
        usuario.model_dump(exclude_none=True),
        {"origen_db": "api"},
    )
    if not ok:
        raise HTTPException(status_code=403, detail=razon)
    conn = get_db()
    cursor = conn.execute(
        "INSERT INTO usuarios_y_clientes (nombre_completo, celular, email, direccion_completa, ciudad_prov_pais, latitud, longitud) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (datos_limpios.get("nombre_completo"), datos_limpios.get("celular"), datos_limpios.get("email"), _cifrar_campo(datos_limpios.get("direccion_completa")), datos_limpios.get("ciudad_prov_pais"), datos_limpios.get("latitud"), datos_limpios.get("longitud")),
    )
    conn.commit()
    id_nuevo = cursor.lastrowid
    conn.close()
    return {"ok": True, "id_usuario": id_nuevo}


# ── Admin ──

@app.get("/admin")
async def admin_inicio(
    request: Request,
    _: Usuario = Depends(_requerir_admin),
):
    conn = get_db()
    total_remedios = conn.execute("SELECT COUNT(*) FROM base_conocimiento_salud").fetchone()[0]
    total_usuarios = conn.execute("SELECT COUNT(*) FROM usuarios_y_clientes").fetchone()[0]
    conn.close()
    return templates.TemplateResponse("admin_inicio.html", {
        "request": request, "settings": settings, "seccion": "inicio",
        "total_remedios": total_remedios, "total_usuarios": total_usuarios,
    })


@app.get("/admin/remedios")
async def admin_remedios(
    request: Request,
    mensaje: Optional[str] = None,
    _: Usuario = Depends(_requerir_admin),
):
    conn = get_db()
    remedios = conn.execute("SELECT * FROM base_conocimiento_salud ORDER BY id_remedio DESC").fetchall()
    conn.close()
    return templates.TemplateResponse("admin_remedios.html", {
        "request": request, "settings": settings, "seccion": "remedios",
        "remedios": remedios, "mensaje": mensaje,
    })


@app.post("/admin/remedios/guardar")
async def admin_remedios_guardar(
    current_user: Usuario = Depends(_requerir_admin),
    nombre_remedio: str = Form(...),
    planta_base: str = Form(""),
    propiedades: str = Form(""),
    contraindicaciones: str = Form(""),
    dosificacion: str = Form(""),
    link_articulo_web: str = Form(""),
    imagen_url: str = Form(""),
    id_remedio: str = Form(""),
):
    auditor = SecurityAuditor()
    ok, datos_limpios, razon = auditor.audit(
        {"nombre_remedio": nombre_remedio, "planta_base": planta_base,
         "propiedades": propiedades, "contraindicaciones": contraindicaciones,
         "dosificacion": dosificacion, "link_articulo_web": link_articulo_web,
         "imagen_url": imagen_url},
        {"origen_db": "admin_form", "usuario_db": current_user.nombre_completo,
         "rol": current_user.rol},
    )
    if not ok:
        raise HTTPException(status_code=403, detail=razon)
    conn = get_db()
    if id_remedio:
        conn.execute(
            "UPDATE base_conocimiento_salud SET nombre_remedio=?, planta_base=?, propiedades=?, contraindicaciones=?, dosificacion=?, link_articulo_web=?, imagen_url=?, usuario_db=?, rol=?, date=?, fecha=? WHERE id_remedio=?",
            (datos_limpios.get("nombre_remedio"), datos_limpios.get("planta_base") or None, datos_limpios.get("propiedades") or None, datos_limpios.get("contraindicaciones") or None, datos_limpios.get("dosificacion") or None, datos_limpios.get("link_articulo_web") or None, datos_limpios.get("imagen_url") or None, current_user.nombre_completo, current_user.rol, formato_date(), formato_fecha(), int(id_remedio)),
        )
        mensaje = "Remedio actualizado"
    else:
        conn.execute(
            "INSERT INTO base_conocimiento_salud (nombre_remedio, planta_base, propiedades, contraindicaciones, dosificacion, link_articulo_web, imagen_url, usuario_db, rol, date, fecha) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (datos_limpios.get("nombre_remedio"), datos_limpios.get("planta_base") or None, datos_limpios.get("propiedades") or None, datos_limpios.get("contraindicaciones") or None, datos_limpios.get("dosificacion") or None, datos_limpios.get("link_articulo_web") or None, datos_limpios.get("imagen_url") or None, current_user.nombre_completo, current_user.rol, formato_date(), formato_fecha()),
        )
        mensaje = "Remedio creado"
    conn.commit()
    conn.close()
    return RedirectResponse(f"/admin/remedios?mensaje={mensaje}", status_code=303)


@app.post("/admin/remedios/{id_remedio}/eliminar")
async def admin_remedios_eliminar(
    id_remedio: int,
    _: Usuario = Depends(_requerir_admin),
):
    conn = get_db()
    conn.execute("DELETE FROM base_conocimiento_salud WHERE id_remedio=?", (id_remedio,))
    conn.commit()
    conn.close()
    return RedirectResponse("/admin/remedios?mensaje=Remedio eliminado", status_code=303)


@app.get("/admin/botiquin")
async def admin_botiquin(
    request: Request,
    mensaje: Optional[str] = None,
    _: Usuario = Depends(_requerir_admin),
):
    conn = get_db()
    items = conn.execute("SELECT * FROM botiquin ORDER BY id").fetchall()
    conn.close()
    return templates.TemplateResponse("admin_botiquin.html", {
        "request": request, "settings": settings, "items": items, "mensaje": mensaje,
    })


@app.post("/admin/botiquin/guardar")
async def admin_botiquin_guardar(
    current_user: Usuario = Depends(_requerir_admin),
    dolencia: str = Form(...),
    emoji: str = Form(""),
    categoria: str = Form(""),
    planta: str = Form(""),
    nombre_cientifico: str = Form(""),
    preparacion: str = Form(""),
    nota: str = Form(""),
    id: str = Form(""),
):
    auditor = SecurityAuditor()
    ok, datos_limpios, razon = auditor.audit(
        {"dolencia": dolencia, "emoji": emoji, "categoria": categoria,
         "planta": planta, "nombre_cientifico": nombre_cientifico,
         "preparacion": preparacion, "nota": nota},
        {"origen_db": "admin_form", "usuario_db": current_user.nombre_completo,
         "rol": current_user.rol},
    )
    if not ok:
        raise HTTPException(status_code=403, detail=razon)
    conn = get_db()
    if id:
        conn.execute(
            "UPDATE botiquin SET dolencia=?, emoji=?, categoria=?, planta=?, nombre_cientifico=?, preparacion=?, nota=?, usuario_db=?, rol=?, date=?, fecha=? WHERE id=?",
            (datos_limpios.get("dolencia"), datos_limpios.get("emoji"), datos_limpios.get("categoria"), datos_limpios.get("planta"), datos_limpios.get("nombre_cientifico"), datos_limpios.get("preparacion"), datos_limpios.get("nota"), current_user.nombre_completo, current_user.rol, formato_date(), formato_fecha(), int(id)),
        )
        mensaje = "Dolencia actualizada"
    else:
        conn.execute(
            "INSERT INTO botiquin (dolencia, emoji, categoria, planta, nombre_cientifico, preparacion, nota, usuario_db, rol, date, fecha) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (datos_limpios.get("dolencia"), datos_limpios.get("emoji"), datos_limpios.get("categoria"), datos_limpios.get("planta"), datos_limpios.get("nombre_cientifico"), datos_limpios.get("preparacion"), datos_limpios.get("nota"), current_user.nombre_completo, current_user.rol, formato_date(), formato_fecha()),
        )
        mensaje = "Dolencia creada"
    conn.commit()
    conn.close()
    return RedirectResponse(f"/admin/botiquin?mensaje={mensaje}", status_code=303)


@app.post("/admin/botiquin/{id}/eliminar")
async def admin_botiquin_eliminar(
    id: int,
    _: Usuario = Depends(_requerir_admin),
):
    conn = get_db()
    conn.execute("DELETE FROM botiquin WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return RedirectResponse("/admin/botiquin?mensaje=Dolencia eliminada", status_code=303)


@app.get("/admin/usuarios")
async def admin_usuarios(
    request: Request,
    mensaje: Optional[str] = None,
    _: Usuario = Depends(_requerir_admin),
):
    conn = get_db()
    usuarios = conn.execute("SELECT * FROM usuarios_y_clientes ORDER BY id_usuario DESC").fetchall()
    conn.close()
    return templates.TemplateResponse("admin_usuarios.html", {
        "request": request, "settings": settings, "seccion": "usuarios",
        "usuarios": _descifrar_registros(usuarios), "mensaje": mensaje,
    })


@app.post("/admin/usuarios/guardar")
async def admin_usuarios_guardar(
    current_user: Usuario = Depends(_requerir_admin),
    nombre_completo: str = Form(...),
    celular: str = Form(""),
    email: str = Form(""),
    direccion_completa: str = Form(""),
    ciudad_prov_pais: str = Form(""),
    latitud: str = Form(""),
    longitud: str = Form(""),
    id_usuario: str = Form(""),
):
    auditor = SecurityAuditor()
    ok, datos_limpios, razon = auditor.audit(
        {"nombre_completo": nombre_completo, "celular": celular,
         "email": email, "direccion_completa": direccion_completa,
         "ciudad_prov_pais": ciudad_prov_pais},
        {"origen_db": "admin_form", "usuario_db": current_user.nombre_completo,
         "rol": current_user.rol},
    )
    if not ok:
        raise HTTPException(status_code=403, detail=razon)
    lat = float(latitud) if latitud else None
    lon = float(longitud) if longitud else None
    conn = get_db()
    dir_cifrada = _cifrar_campo(datos_limpios.get("direccion_completa"))
    if id_usuario:
        conn.execute(
            "UPDATE usuarios_y_clientes SET nombre_completo=?, celular=?, email=?, direccion_completa=?, ciudad_prov_pais=?, latitud=?, longitud=?, usuario_db=?, rol=?, date=?, fecha=? WHERE id_usuario=?",
            (datos_limpios.get("nombre_completo"), datos_limpios.get("celular") or None, datos_limpios.get("email") or None, dir_cifrada or None, datos_limpios.get("ciudad_prov_pais") or None, lat, lon, current_user.nombre_completo, current_user.rol, formato_date(), formato_fecha(), int(id_usuario)),
        )
        mensaje = "Usuario actualizado"
    else:
        conn.execute(
            "INSERT INTO usuarios_y_clientes (nombre_completo, celular, email, direccion_completa, ciudad_prov_pais, latitud, longitud, usuario_db, rol, date, fecha) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (datos_limpios.get("nombre_completo"), datos_limpios.get("celular") or None, datos_limpios.get("email") or None, dir_cifrada or None, datos_limpios.get("ciudad_prov_pais") or None, lat, lon, current_user.nombre_completo, current_user.rol, formato_date(), formato_fecha()),
        )
        mensaje = "Usuario creado"
    conn.commit()
    conn.close()
    return RedirectResponse(f"/admin/usuarios?mensaje={mensaje}", status_code=303)


@app.post("/admin/usuarios/{id_usuario}/eliminar")
async def admin_usuarios_eliminar(
    id_usuario: int,
    _: Usuario = Depends(_requerir_admin),
):
    conn = get_db()
    conn.execute("DELETE FROM usuarios_y_clientes WHERE id_usuario=?", (id_usuario,))
    conn.commit()
    conn.close()
    return RedirectResponse("/admin/usuarios?mensaje=Usuario eliminado", status_code=303)


@app.get("/admin/dbs")
async def admin_dbs(_: Usuario = Depends(_requerir_developer)):
    import re
    import sqlite3
    base = os.path.dirname(os.path.abspath(__file__))
    db_files = [
        "staging.db", "final.db", "clientes.db",
        "ventas.db", "servclient.db", "promotion.db",
        "empleados.db",
    ]
    info = {}
    for fname in db_files:
        path = os.path.join(base, fname)
        if not os.path.exists(path):
            info[fname] = {"status": "no existe"}
            continue
        conn = sqlite3.connect(path)
        tables = {}
        for t in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
            tn = t[0]
            if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', tn):
                continue
            count = conn.execute(f"SELECT COUNT(*) FROM [{tn}]").fetchone()[0]
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info([{tn}])").fetchall()]
            tables[tn] = {"registros": count, "columnas": cols}
        conn.close()
        info[fname] = {"status": "ok", "tables": tables}
    # Also the app DB
    from app.database import DB_PATH
    conn = sqlite3.connect(DB_PATH)
    tables = {}
    for t in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
        tn = t[0]
        if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', tn):
            continue
        count = conn.execute(f"SELECT COUNT(*) FROM [{tn}]").fetchone()[0]
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info([{tn}])").fetchall()]
        tables[tn] = {"registros": count, "columnas": cols}
    conn.close()
    info["salud_natura.db"] = {"status": "ok", "tables": tables}
    return info


@app.get("/admin/logs")
async def admin_logs(_: Usuario = Depends(_requerir_developer)):
    import sqlite3
    base = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(base, "maliciosos.db")
    if not os.path.exists(path):
        return {"logs": []}
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM intentos_maliciosos ORDER BY fecha_intento DESC LIMIT 100"
    ).fetchall()]
    conn.close()
    return {"logs": _descifrar_registros(rows)}
