.\venv\Scripts\activate
The default branch has been renamed!
main is now named salud-natura-login-consulta-base-datos-y-mapeo

If you have a local clone, you can update it by running the following commands.

git branch -m main salud-natura-login-consulta-base-datos-y-mapeo
git fetch origin
git branch -u origin/salud-natura-login-consulta-base-datos-y-mapeo salud-natura-login-consulta-base-datos-y-mapeo
git remote set-head origin -a

# Salud Natura — Sistema de Gestión

## Índice

1. [Visión General](#1-visión-general)
2. [Arquitectura](#2-arquitectura)
3. [Flujo de la Aplicación Paso a Paso](#3-flujo-de-la-aplicación-paso-a-paso)
4. [Sistema de Seguridad del Login](#4-sistema-de-seguridad-del-login)
5. [Formato de Fechas](#5-formato-de-fechas)
6. [Roles y Permisos](#6-roles-y-permisos)
7. [Bases de Datos](#7-bases-de-datos)
8. [Archivos del Proyecto](#8-archivos-del-proyecto)
9. [Ejecución](#9-ejecución)
10. [Guía Práctica](#10-guía-práctica)
11. [Anexo: Manual de uso de consultas tkinter](#11-anexo-manual-de-uso-de-consultas-tkinter)
12. [Anexo: Dependencias externas y cuentas](#12-anexo-dependencias-externas-y-cuentas)
13. [Anexo: Probar la app como tester (borrar.py)](#13-anexo-probar-la-app-como-tester-borrarpy)

---

## 1. Visión General

Sistema web con FastAPI para registro y autenticación de clientes, más backend tkinter para gestión, más app móvil web para recorridos. Desarrollado en etapas:

1. **Login** — Sistema de logueo sin recuperación de contraseña.
2. **Recuperación** — Se añadió recuperación de contraseña vía email SMTP con tokens de un solo uso.
3. **Permisos + Tkinter** — Se crearon las tablas de permisos y las ventanas tkinter como frontend del backend, para que el usuario registrado use las bases de datos con los campos habilitados según su rol.
4. **Consultas** — Se completó el frontend del backend con un sistema de consultas de bases de datos que cubre múltiples posibilidades de búsqueda.
5. **Visualización** — Ventana tkinter responsive que muestra para cualquier registro que elija el usuario los campos de bases de datos que elija, en una sola ventana con vista de datos en formato vertical, con descarga y envío por email. Recorridos de visita, mapa con destinos, foto, audio, llamadas y envío de evidencias por Gmail.
6. **App móvil** — Recorridos de visita desde el celular: mapa con destinos, foto, audio, llamadas y envío de evidencias por Gmail.

Tres bases de datos escalonadas para clientes según antigüedad (staging → final → clientes), con migración a PostgreSQL preparada.

Todas las tablas comparten campos de tracking estandarizados:
- `usuario_db` — quien creó/modificó el registro (debe existir en `empleados.db`)
- `rol` — rol del usuario
- `date` — DD-MM-YYYY (día laboral)
- `fecha` — DD-MM-YYYY HH:MM:SS (timestamp completo)
- `fuente` — web / promotor / socio
- `origen_db` — base de datos de origen

---

## 2. Arquitectura

```
                    ┌───────────────────────────────────────┐
                    │         USUARIO CLIENTE WEB           │
                    │  (registro / login / datos personales)│
                    └─────────────────┬─────────────────────┘
                                      │
                                      ▼
                    ┌───────────────────────────────────────┐
                    │       registrohtml.py (FastAPI)       │
                    │  Login JWT + Recuperación contraseña  │
                    │  SecurityAuditor.audit() → maliciosos │
                    └─────────────────┬─────────────────────┘
                                      │
                                      ▼
                    ┌───────────────────────────────────────┐
                    │   staging.db → final.db → clientes.db │
                    │   data/salud_natura.db                │
                    └───────────────────────────────────────┘

    ┌───────────────────────────────────────────────────────────┐
    │              ADMIN TKINTER (tkinter_admin.py)             │
    │  Otorga permisos a cada rol sobre cada campo y cada DB    │
    │  Controla logueo de usuarios                              │
    │  Consulta empleados.db                                    │
    └─────────────────────┬─────────────────────────────────────┘
                          │
                          ▼
    ┌───────────────────────────────────────────────────────────┐
    │              USUARIO TKINTER (consulta_db.py)             │
    │  Se loguea → el sistema chequea permisos (app/permissions)│
    │  → accede a lectura/escritura según lo que el admin fijó  │
    └─────────────────────┬─────────────────────────────────────┘
                          │
                          ▼
    ┌───────────────────────────────────────────────────────────┐
    │   staging.db  final.db  clientes.db                       │
    │   promotion.db  servclient.db  ventas.db                  │
    │  Elección de campos de bases combinadas para la consulta  │
    └──────────────────────────┬────────────────────────────────┘
                               │
                               ▼
    ┌──────────────────────────────────────────────────────────┐
    │       CONSULTA PERSONALIZADA POR USUARIO EMPLEADO        │
    │                      (BACKEND)                           │
    │  Ventana tkinter responsive que combina campos de las    │
    │  bases de datos que el usuario empleado elige. Vista     │
    │  vertical de campos para el cliente escogido.            │
    │  Descarga CSV/MD y envío por email. APP DEL RECORRIDO    │
    │ Mapa Leaflet + OSRM, foto, audio, Gmail                  │
    └──────────────────────────────────────────────────────────┘

    ┌───────────────────────────────────────────────────────────┐
    │              APP MÓVIL DEL RECORRIDO (celular)           │
    │  consulta_movil.py :8300  ↔ reconstruye recorrido.html   │
    │  URL pública fija vía ngrok (relanzar_ngrok.bat)         │
    │  Mapa Leaflet + OSRM, foto, audio, Gmail                 │
    └──────────────────────────────────────────────────────────┘
```

---

## 3. Flujo de la Aplicación Paso a Paso

### Registro de Cliente (Web)

```
1. Formulario registro.html
       ↓ POST
2. registrohtml.py:registrar()
       ├─ Validar email formato
       ├─ Validar contraseña: ≥12 chars, 1 mayúscula, 1 minúscula, 1 número, 1 símbolo
       ├─ SecurityAuditor.audit(datos)              ← app/security.py
       │    ├─ Itera campo por campo
       │    ├─ Por cada valor string, prueba 24 patrones regex (SQLi + XSS)
       │    ├─ ¿Match? → INSERT en maliciosos.db → HTTP 400
       │    │    Con: campo_sospechoso (nombre del campo),
       │    │         input_sospechoso (valor conflictivo),
       │    │         modulo_deteccion (módulo que lo detectó),
       │    │         origen_db, usuario_db, rol, date, fecha, ...
       │    └─ OK → html.escape() cada campo
       ├─ PBKDF2 hash (100.000 iteraciones, SHA256)
       ├─ INSERT en staging.db/clientes con:
       │    date=DD-MM-YYYY, fecha=DD-MM-YYYY HH:MM:SS,
       │    fecha_alta=DD-MM-YYYY, usuario_db=nombre completo
       └─ Enviar email verificación (SMTP Gmail)
```

### Login

```
1. Formulario login.html
       ↓ POST
2. registrohtml.py:login()
       ├─ Buscar email en staging.db → final.db
       ├─ Verificar password (PBKDF2)
       ├─ Generar JWT (jose.jwt.encode)
       │    Payload: email, rol, usuario_db, exp
       └─ Devolver {token, nombre, email}
```

El frontend guarda el token en `localStorage` y muestra el navbar con el nombre del usuario.

### Recuperación de Contraseña (Web)

```
1. POST /solicitar-recuperacion
       ├─ Generar token aleatorio
       ├─ Guardar en reset_tokens (expira 1 hora)
       └─ Enviar email con enlace ?token=xxx
2. GET /?token=xxx → formulario de nueva contraseña
3. POST nueva contraseña → PBKDF2 hash → actualizar en BD
```

En el celular existe además el cambio directo: `POST /api/cambiar_password` valida rol + nombre + email y actualiza sin email previo.

### Migración de Clientes

```
staging.db (mes 1) ──>30 días──> final.db (mes 2) ──>60 días──> clientes.db
```

- La función `migrar_clientes()` (`registrohtml.py`) migra staging → final en SQLite.
- Cada migración asigna `date` = DD-MM-YYYY y `fecha` = DD-MM-YYYY HH:MM:SS.
- PostgreSQL: conexión preparada (psycopg2 + variables `PG_*`) y script de migración `scripts/migrar_a_postgresql.py`.

### Seguridad en CRUDs Web (app/main.py)

Cada endpoint POST/PUT/PATCH ejecuta:

```
SecurityAuditor.audit(datos entrantes)
  ├─ ¿Match SQLi/XSS? → INSERT en maliciosos.db + HTTP 400
  └─ OK → html.escape() cada campo

INSERT/UPDATE con:
  usuario_db = current_user.nombre_completo
  rol = current_user.rol
  date = formato_date()
  fecha = formato_fecha()
```

---

## 4. Sistema de Seguridad del Login

### app/security.py — SecurityAuditor

Clase que intercepta todos los datos entrantes antes de cualquier operación en BD.

```
SecurityAuditor
├── _init_db()
│   └─ CREATE TABLE IF NOT EXISTS intentos_maliciosos (23 columnas)
│   └─ ALTER TABLE para columnas legacy
│
├── audit(datos, metadata) → (bool, dict, str)
│   ├─ for campo, valor in datos.items()
│   │   └─ if isinstance(valor, str)
│   │       └─ for patron, razon in PATRONES_SOSPECHOSOS
│   │           ├─ if re.search(patron, valor)
│   │           │   └─ _guardar_intento(
│   │           │        input_sospechoso=valor,
│   │           │        campo_sospechoso=campo,
│   │           │        modulo_deteccion=metadata["modulo_deteccion"],
│   │           │        origen_db=metadata["origen_db"],
│   │           │        usuario_db=metadata["usuario_db"],
│   │           │        date=formato_date(),
│   │           │        fecha=formato_fecha(),
│   │           │        ...)
│   │           └─ return (False, {}, "Actividad sospechosa detectada")
│   └─ return (True, {k: html.escape(v)}, "")
│
├── _sanitizar(valor) → html.escape(valor.strip())
│
└── _guardar_intento(**kwargs) → INSERT INTO intentos_maliciosos
```

### 24 patrones de detección

**SQLi**: `DROP TABLE/DATABASE`, `OR 1=1`, `UNION SELECT`, `; SELECT/DROP/INSERT/UPDATE/DELETE`, comentarios (`--`, `/*`), `exec(`, `xp_cmdshell`, `pg_sleep`, `WAITFOR DELAY`, `LOAD_FILE`, `ALTER TABLE`, `CREATE TABLE`, `INTO OUTFILE`, `INTO DUMPFILE`, `INFORMATION_SCHEMA`, `SLEEP(`, `BENCHMARK(`, tautologías `'OR'`, `'AND'`

**XSS**: `<script>`, `javascript:`, `onerror=`, `onload=`

### maliciosos.db — Caja negra

```
intentos_maliciosos (23 columnas):

date               TEXT  → DD-MM-YYYY
fecha              TEXT  → DD-MM-YYYY HH:MM:SS (timestamp del intento)
id                 INTEGER PK
fuente             TEXT  → web / promotor / socio / formulario_registro / login_api
tipo               TEXT  → xss / sqli / otro
comentarios_auditoria TEXT
explicacion        TEXT  → descripción del patrón detectado
email_sospechoso   TEXT  → valor conflictivo
nombre             TEXT
apellido           TEXT
email              TEXT
whatsapp           TEXT
provincia_pais     TEXT
input_sospechoso   TEXT  → mismo valor que email_sospechoso
rol                TEXT
usuario_db         TEXT  → debe existir en empleados.db
worker_mail        TEXT
workerwhapp        TEXT
origen_db          TEXT  → BD donde se encontró el campo
consultusuario     TEXT
fechaconsulta      TEXT  → DD-MM-YYYY HH:MM:SS
campo_sospechoso   TEXT  → nombre del campo donde se insertó el string conflictivo
modulo_deteccion   TEXT  → módulo/sistema que detectó el intento
```

Reglas:
- Solo `SecurityAuditor` hace INSERT
- Nadie hace UPDATE o DELETE
- Solo Admin+Developer pueden leer

### Ejemplo real: detección de SQLi

**Escenario**: Un atacante intenta registrarse con `' OR 1=1 --` en el campo email.

```
1. Envío del formulario
   POST /registrar
   { "email": "' OR 1=1 --",
     "nombre": "Hacker",
     "password": "MiPassword123!",
     ... }

2. registrohtml.py:registrar() recibe los datos
   Llama a SecurityAuditor.audit({"email": "' OR 1=1 --", "nombre": "Hacker", ...})

3. audit() itera campo por campo:
   ├─ campo="nombre", valor="Hacker"
   │    └─ prueba 24 patrones → ninguno coincide → sigue
   └─ campo="email", valor="' OR 1=1 --"
        └─ prueba patrones:
             ├─ "OR 1=1" → ¡COINCIDE!
             │    └─ razon = "Intento de SQLi con OR 1=1"
             │    └─ _guardar_intento(
             │         input_sospechoso="' OR 1=1 --",
             │         campo_sospechoso="email",
             │         modulo_deteccion="SecurityAuditor",
             │         origen_db="staging.db",
             │         usuario_db="",
             │         date="25-07-2026",
             │         fecha="25-07-2026 14:30:00",
             │         tipo="sqli",
             │         comentarios="Detectado por SecurityAuditor: Intento de SQLi con OR 1=1",
             │         explicacion="Intento de SQLi con OR 1=1",
             │         ...
             │       )
             │    └─ INSERT en maliciosos.db/intentos_maliciosos

4. Se devuelve HTTP 400:
   { "error": "Actividad sospechosa detectada: Intento de SQLi con OR 1=1" }

5. El atacante NO se registra. Queda registrado en maliciosos.db.
```

**Registro resultante en maliciosos.db:**

```
date=25-07-2026
fecha=25-07-2026 14:30:00
tipo=sqli
email_sospechoso=' OR 1=1 --
input_sospechoso=' OR 1=1 --
campo_sospechoso=email
modulo_deteccion=SecurityAuditor
origen_db=staging.db
explicacion=Intento de SQLi con OR 1=1
```

---

## 5. Formato de Fechas

| Campo | Formato | Ejemplo | Dónde se usa |
|-------|---------|---------|-------------|
| `date` | DD-MM-YYYY | `25-07-2026` | Todas las tablas (día laboral) |
| `fecha` | DD-MM-YYYY HH:MM:SS | `25-07-2026 14:30:00` | Todas las tablas (timestamp) |
| `fecha_alta` | DD-MM-YYYY | `25-07-2026` | clientes.db, final.db, staging.db |
| `fecha_baja` | DD-MM-YYYY | `25-07-2026` | clientes.db, final.db, staging.db |
| `fechaconsulta` | DD-MM-YYYY HH:MM:SS | `25-07-2026 14:30:00` | maliciosos.db |

Funciones en `app/security.py`:
- `formato_date()` → `datetime.now().strftime("%d-%m-%Y")`
- `formato_fecha()` → `datetime.now().strftime("%d-%m-%Y %H:%M:%S")`

---

## 6. Roles y Permisos

20 roles definidos en `app/permissions.py`, organizados en jerarquía de 4 niveles:

| Nivel | Roles | Alcance |
|-------|-------|---------|
| **3** | `admin`, `developer` | Acceso total a todas las tablas y campos. Admin escribe `admincoment`. |
| **2** | `analista`, `dataentry`, `financeofficer`, `metricsanalyser`, `webcopywriter`, `smediaseller`, `youtuber`, `campaigner`, `salesmanager`, `supportagent`, `productmanager`, `eventcoordinator` | Lectura/escritura en tablas de su área. No modifican tracking fields. |
| **1** | `delivery`, `mailer`, `whatsappseller`, `promotor`, `cajero` | Lectura/escritura limitada a registros propios. No eliminan. |
| **0** | `socio` | Solo lectura de datos públicos. Sin escritura. |

Reglas de acceso:

- **Admin/Developer**: leen y escriben todo. Admin solo escribe `admincoment`; si corrige otros campos, sobrescribe `usuario_db`/`rol`/`date`/`fecha`.
- **Usuario normal**: modifica solo si `date == hoy` (el registro es del día). No elimina registros.
- **Todos los INSERT/UPDATE** incluyen automáticamente: `usuario_db`, `rol`, `date` (DD-MM-YYYY), `fecha` (DD-MM-YYYY HH:MM:SS).

---

## 7. Bases de Datos

### Frontend Web (con seguridad)

| Base | Tablas | Propósito |
|------|--------|-----------|
| `staging.db` | clientes, clientes_staging, compras, reset_tokens, id_sequence | Clientes del primer mes |
| `final.db` | clientes, clientes_final | Clientes del segundo mes |
| `clientes.db` | clientes | Clientes después del segundo mes |
| `data/salud_natura.db` | base_conocimiento_salud, botiquin, usuarios_y_clientes | Remedios, botiquín, usuarios web |
| `data/sn_usuarios.db` | usuarios | Usuarios del login web (FastAPI, bcrypt) |
| `maliciosos.db` | intentos_maliciosos | Auditoría de seguridad (caja negra) |

### Backend Tkinter (sin seguridad)

| Base | Tablas | Propósito |
|------|--------|-----------|
| `empleados.db` | empleados | Empleados y credenciales (`worker_mail`, `password_hash/salt`, rol) |
| `promotion.db` | promotion | Campañas de marketing |
| `servclient.db` | servclient | Servicio al cliente |
| `ventas.db` | ventas | Ventas y KPIs |

> Los archivos `.db` están en `.gitignore`: no se versionan. Se generan/siembran en cada entorno con los scripts de seed.

### Plantilla del mapa móvil

| Archivo | Contenido |
|---|---|
| `recorrido.html` | Plantilla del mapa móvil: el servidor reemplaza origen, destinos y datos de la visita al armarlo (las ediciones manuales persisten). |

---

## 8. Archivos del Proyecto

Leyenda:
- **(preexistente)** — archivo que estaba antes de tener sistema de logueo
- **(creado)** — archivo creado después, como parte del sistema de logueo o etapas posteriores
- Si un preexistente fue modificado, se indica como **(preexistente modificado)**

### Frontend Web (FastAPI)

| Archivo | Propósito |
|---------|-----------|
| `registrohtml.py` | (creado) App FastAPI: registro, login, JWT, migración de bases. Inicialmente sin recuperación de contraseña; luego se añadió recuperación con token por email. |
| `app/__init__.py` | (preexistente) Paquete app |
| `app/main.py` | (preexistente) Rutas: home, grimorio, botiquin, taller, health, admin, API remedios/botiquin/usuarios |
| `app/security.py` | (creado) `SecurityAuditor`, `formato_date()`, `formato_fecha()` |
| `app/permissions.py` | (creado) Permisos por rol, `ADMINCOMENT`, `es_fecha_pasada()` |
| `app/database.py` | (preexistente) Conexión SQLite, schemas, seed data |
| `app/config.py` | (preexistente) Configuración Pydantic (Settings) |
| `app/models.py` | (preexistente) Modelos Pydantic (RemedioIn/Out, UsuarioIn/Out) |
| `app/cifrado.py` | (creado) Cifrado de columnas sensibles y token OAuth de Google Drive (Fernet) |
| `app/templates/` | (preexistente) Templates HTML |
| `app/static/css/` | (preexistente) Estilos (tema verde/dorado, admin, taller) |
| `app/static/js/` | (preexistente) Animaciones, menú móvil, form handlers |
| `app/static/img/` | (preexistente) Imágenes de hierbas + logo |
| `auth/__init__.py` | (creado) Paquete auth |
| `auth/routes.py` | (creado) Router: registro, login, verificación email, perfil, baja |
| `auth/models.py` | (preexistente) Modelo SQLAlchemy Usuario |
| `auth/schemas.py` | (preexistente) Schemas Pydantic |
| `auth/config.py` | (creado) Configuración (DB URL, JWT, SMTP) |
| `auth/database.py` | (preexistente) Engine SQLAlchemy async |
| `auth/email_utils.py` | (creado) Envío de emails SMTP |

### Backend Tkinter

| Archivo | Propósito |
|---------|-----------|
| `consulta_db.py` | (creado) GUI consultas multi-BD con permisos por rol (6241 líneas); también sirve la lógica compartida del servidor móvil |
| `tkinter_admin.py` | (creado) GUI administración empleados y roles (877 líneas) |
| `registroempleados.py` | (creado) GUI registro empleados con verificación email (558 líneas) |
| `borrar.py` | (creado) Script de limpieza de datos de prueba |

### App Móvil del Recorrido

| Archivo | Propósito |
|---------|-----------|
| `consulta_movil.py` | (creado) Servidor de la app móvil (puerto 8300): `/api/identificar`, `/api/registros`, `/api/armar_recorrido`, `/api/cambiar_password`; sirve `movil.html` y regenera `recorrido.html` |
| `movil.html` | (creado) Identificación, selección de registros y diagramación del recorrido |
| `recorrido.html` | (generado/gitignored) Mapa Leaflet + OSRM; plantilla regenerada por el servidor al armar el recorrido |
| `vigilar_tunel.py` | (creado) Vigía de auto-recuperación: relanza ngrok y el servidor 8300 si caen |
| `relanzar_ngrok.bat` | (creado) Levanta servidor móvil + túnel ngrok de dominio fijo (7 pasos) |
| `arrancar_movil.bat` | (creado) Levanta solo el servidor móvil (8300), sin túnel |

### Scripts y utilidades

| Archivo | Propósito |
|---------|-----------|
| `seed_data.py` | (preexistente) Seed de 22 hierbas en `base_conocimiento_salud` |
| `seed_test_data.py` | (preexistente) Seed de registros de prueba en staging/final/clientes |
| `scripts/migrar_campos_estandar.py` | (creado) Migración de columnas estándar a todas las DBs |
| `scripts/migrar_a_postgresql.py` | (creado) Migración de SQLite a PostgreSQL |
| `scripts/migrar_cifrado.py` | (creado) Migración a cifrado de columnas sensibles |
| `tests/configurar_test.py` | (creado) Reemplaza placeholders por los datos de quien prueba la app |
| `scripts/reemplazo_test.py` | (creado) Anonimiza datos personales reales y deja el repo con placeholders |

### Datos de prueba

Los valores exactos pueden variar según la siembra; referencia inicial:

| Base | Tabla | Filas aprox. |
|------|-------|-------|
| clientes.db | clientes | 3 |
| empleados.db | empleados | 18 (16 roles + cajero + promotor) |
| final.db | clientes | 3 |
| staging.db | clientes | 3 |
| maliciosos.db | intentos_maliciosos | 2 |
| promotion.db | promotion | 26 |
| servclient.db | servclient | 7 |
| ventas.db | ventas | 28 |
| data/salud_natura.db | base_conocimiento_salud | 15 |
| data/salud_natura.db | botiquin | 29 |
| data/sn_usuarios.db | usuarios | 1 |

---

## 9. Ejecución

```bash
# Frontend web
python registrohtml.py
# → servidor en http://localhost:8010

# Backend tkinter
python tkinter_admin.py
python consulta_db.py
python registroempleados.py

# Seed test data
python seed_test_data.py
python borrar.py   # limpia datos de prueba (interactivo)

# App móvil del recorrido
python consulta_movil.py          # servidor local → http://127.0.0.1:8300/movil.html
relanzar_ngrok.bat                # servidor + túnel ngrok de URL fija (Windows)
python vigilar_tunel.py           # vigía de auto-recuperación del túnel
```

---

## 10. Guía Práctica

### 10.1 Qué hace cada app

| | App escritorio | App móvil |
|---|---|---|
| Dónde corre | En la PC del negocio | En cualquier celular (navegador) |
| Cómo se abre | `registrohtml.py` (web) o `consulta_db.py` (tkinter) | URL fija de ngrok |
| Qué permite | Alta de clientes, consultas, permisos por rol, recuperación de contraseña por email | Identificarse, armar el recorrido del día, ver el mapa, registrar fotos/audio, enviar por email |

### 10.2 App de escritorio

#### Web (registro y login de clientes)

```bat
cd C:\Users\NH\Desktop\Pag web dinámica\s logueo salud_natura.git\salud_natura
.venv\Scripts\python.exe registrohtml.py
```

Abre `http://localhost:8010`. Incluye registro de clientes, login con JWT y recuperación de contraseña por email (tokens de un solo uso).

#### Ventanas tkinter (gestión)

- `consulta_db.py` — la ventana principal del usuario: se loguea con su rol y consulta/edita las bases según los permisos que fijó el admin.
- `tkinter_admin.py` — ventana del administrador: da permisos por rol sobre campos y bases de datos.
- `registroempleados.py` — alta de empleados.

Todas aceptan el mismo login (rol, nombre completo, email, contraseña).

### 10.3 App móvil (celular)

#### URL fija

```
https://provolone-resonate-viewing.ngrok-free.dev/movil.html
```

- Funciona con **datos móviles o cualquier red** (el túnel es HTTPS).
- La primera vez el navegador muestra una pantalla **"Visitar sitio"** → tocar y continuar.
- `http://127.0.0.1:8300` **solo funciona en la PC**: en el celular esa dirección apunta al propio teléfono, no a la PC.

#### Levantar el servicio

Doble clic en **`relanzar_ngrok.bat`** (esperar ~30 segundos hasta que muestre la URL). El script:

1. Cierra procesos viejos (ngrok/python) y libera el puerto 8300.
2. Inicia `consulta_movil.py` (servidor del celular en el puerto 8300).
3. Levanta el túnel ngrok con el dominio fijo (no cambia nunca).
4. Lanza `vigilar_tunel.py` (auto-recuperación si ngrok o el servidor caen).

Logs si algo falla: `%TEMP%\ngrok_err.log`, `%TEMP%\movil_server.log` y `%TEMP%\vigilar_tunel.log`.

#### Uso en el celular

1. Abrir la URL → pantalla **🔐 IDENTIFICACIÓN**.
2. Ingresar rol, nombre completo, email y contraseña → **INGRESAR**.
3. Elegir los clientes a visitar (búsqueda por nombre/email) y dirección de inicio → **ARMAR RECORRIDO**.
4. **VER MAPA ARMADO** abre `recorrido.html` con el mapa de Leaflet.
5. En el mapa: botones de **📸 foto**, **🎤 audio**, **📞 llamada** y **🚨 emergencias** (Policía / Familia / Empresa).
6. Al finalizar: **✅ TERMINAR** envía por email el resumen con fotos y audio.

#### Permisos del navegador en el celular

La app graba la voz y saca fotos para enviarlas **como adjunto del correo**: así la persona no necesita escribir nada cuando está en la oscuridad o en una situación de peligro (la nota de voz es su forma de comunicarse). Para que funcionen, Chrome debe permitir **Micrófono y Cámara**. Es un solo ajuste:

> ⚠️ **En el celular, Chrome NO muestra el candado 🔒 como en la PC.** La barra del navegador del celular no tiene candado visible; el permiso se ajusta con el **ícono ⓘ** (o los tres puntos **⋮**) y entrando a **Configuración**:

1. Al lado de la dirección de la app (barra del navegador del celular) tocar el **ícono ⓘ** (o el menú **⋮**).
2. Tocar **Configuración del sitio** → **Permisos**.
3. Cambiar **Micrófono** a **Permitir** y **Cámara** a **Permitir**.

*(En la PC el camino es el mismo pero con el candado 🔒: Permisos del sitio → Cámara y Micrófono → Permitir.)*

Después de eso, recargar la página y el botón **🔴 GRABAR AUDIO** y **📸 FOTO** funcionan siempre.

> Si el micrófono web está denegado, la app lo avisa en pantalla y ofrece el botón **🎙 GRABADORA DEL TELÉFONO** de respaldo: se graba con la grabadora del celular y el audio se adjunta igual al correo.

**Llamadas**: abren el marcador del teléfono (botón 🚨). **Galería**: el botón **📁 GALERÍA** usa el selector de fotos del teléfono.

#### Cómo se interpreta "Enviar a" y el audio

- El correo por Gmail **siempre lleva foto + audio + mapa** (el audio es obligatorio por seguridad).
- Si al enviar falta el audio, la app muestra el botón **🎤 GRABAR AUDIO AHORA** dentro de la misma pantalla de envío: se toca, se habla, se detiene y el correo se envía solo (2 toques, sin salir de la pantalla).
- **WhatsApp** es complementario (texto/foto/mapa); el audio de seguridad va por correo.
- Si el navegador queda con la pantalla oscura al compartir, esperar unos segundos: la app cierra la ventana sola y abre WhatsApp como respaldo.

###URL FIJA DE LA APP MOVIL (ngrok - ya no cambia):

https://provolone-resonate-viewing.ngrok-free.dev/movil.html

Como levantar el servidor:
- Doble clic en relanzar_ngrok.bat (dentro de la carpeta del proyecto)
  y esperar ~30 segundos hasta que diga "URL FIJA DEL CELULAR".
- Logs: %TEMP%\ngrok_err.log y %TEMP%\movil_server.log

OJO: NO usar mas relanzar_todo.bat (Cloudflare cambiaba la URL cada vez).

Si el audio o la foto no funcionan: en Chrome del celular tocar el icono (i)
(o los tres puntos ...) junto a la direccion -> Configuracion del sitio ->
Permisos -> habilitar Camara y Microfono -> PERMITIR (una sola vez). OJO: en
el celular NO aparece el candado (eso es de la PC).

La primera vez que se abre la URL, ngrok muestra una pantalla "Visitar
sitio": tocarla una vez y entra (es normal en el plan gratis de ngrok).

### 10.4 Roles, credenciales de prueba y seguridad

Roles de uso habitual: `admin`, `promotor`, `socio`, `analista`, `delivery`, `cajero` (hay 20 roles en total, ver [Roles y Permisos](#6-roles-y-permisos)).

- Las contraseñas se guardan hasheadas (PBKDF2-SHA256, 100 000 iteraciones con salt único; el login web de los clientes usa bcrypt).
- El login del celular valida **rol + nombre + email + contraseña**: si el email existe pero el rol no coincide, rechaza.
- Intento malicioso (muchos errores seguidos) se registra en `maliciosos.db`.

| Campo | Valor |
|---|---|
| Email | `rol@gmail.com` |
| Nombre | `rolnombre rolapellido` |
| Rol | `promotor` |
| Contraseña | `123456` |

> Todos los empleados de `empleados.db` y el usuario de la web usan `123456`.

#### Si no te acordás la contraseña (desde el celular)

En la pantalla de identificación: botón **🔑 Olvidé mi contraseña**.

1. Ingresar rol, nombre completo, email y la **nueva contraseña** (mínimo 6 caracteres) + confirmación.
2. Se verifica la identidad con rol + nombre + email (no hace falta la contraseña anterior).
3. El cambio **vale para el celular y para la app de escritorio**.

También existe la recuperación clásica por email (código de un solo uso) en la app de escritorio.

#### Destinos de los emails del recorrido

| Botón | Destino |
|---|---|
| Mí | Email de quien se identificó |
| Empresa / Familia | `rol@gmail.com` |
| Policía | `rolo@gmail.com` |

### 10.5 Utilidades de prueba (API del celular)

Servidor: `consulta_movil.py` en el puerto 8300 (público vía ngrok).

| Endpoint | Uso |
|---|---|
| `POST /api/identificar` | Login: `{"rol","nombre","email","password"}` → `{"ok":true,...}` |
| `POST /api/registros` | Registros visibles para el rol. |
| `POST /api/armar_recorrido` | Genera `recorrido.html` con destinos y origen. |
| `POST /api/cambiar_password` | Cambia la contraseña: `{"rol","nombre","email","nueva"}` → `{"ok":true}` |

Ejemplo:

```bat
curl -X POST https://provolone-resonate-viewing.ngrok-free.dev/api/identificar ^
  -H "Content-Type: application/json" ^rol@gmail.com\",\"password\":\"123456\"}"
```

### 10.5.1 Docker: app móvil + túnel + vigía (alternativa a los `.bat`)

El stack completo (web, servidor móvil 8300, túnel ngrok y vigía) puede
levantarse con Docker sin usar `relanzar_ngrok.bat`:

```bat
docker compose up -d --build
```

Servicios agregados (el `web` existente no cambió):

| Servicio | Contenedor | Rol |
|---|---|---|
| `movil` | `salud_natura_movil` | `consulta_movil.py --quiet` en el puerto 8300, con bind mount del proyecto (comparte las `.db`, `data/referencia.json` y `recorrido.html` con el host) |
| `ngrok` | `salud_natura_ngrok` | Túnel HTTPS de dominio fijo hacia `movil:8300` (imagen oficial, token en `NGROK_AUTHTOKEN` de `.env`) |
| `vigia` | `salud_natura_vigia` | Vigía de auto-recuperación: reinicia los contenedores `movil`/`ngrok` si el servidor local o la URL pública no responden (requiere montar `docker.sock`) |

Pasos:

1. Pegar el token de ngrok en `.env` → `NGROK_AUTHTOKEN` (se obtiene en
   https://dashboard.ngrok.com o se copia del archivo local de ngrok,
   `%LOCALAPPDATA%\ngrok\ngrok.yml`).
2. `docker compose up -d --build` y esperar que `ngrok` quede healthy
   (`docker compose ps`).
3. Abrir en el celular: `https://provolone-resonate-viewing.ngrok-free.dev/movil.html`.

**Importante:** no correr a la vez `relanzar_ngrok.bat` / `arrancar_movil.bat` /
`vigilar_tunel.py` del host y los contenedores: ambos usan el puerto 8300 y
crearían túneles duplicados. Elegir uno de los dos métodos.
Logs: `docker compose logs -f movil ngrok vigia`.

### 10.6 Resolución de problemas

| Problema | Solución |
|---|---|
| La URL no abre en el celular | Doble clic en `relanzar_ngrok.bat` y esperar el mensaje "started tunnel" (o revisar `%TEMP%\ngrok_err.log`). El vigía `vigilar_tunel.py` relanza el túnel solo si cae. |
| Botones del mapa chicos en el celular | La app detecta pantalla táctil (`pointer: coarse`) y usa botones grandes automáticamente. |
| Botones gigantes en la PC | La PC usa los tamaños de escritorio; el modo táctil solo aplica a pantallas táctiles. |
| El audio no se escucha en Gmail | El servidor convierte el audio a MP3 con ffmpeg antes de adjuntarlo (si ffmpeg no está instalado, se envía el archivo original). |
| Fotos enormes en el email | La app reduce las fotos a 2048 px (JPEG) antes de adjuntarlas. |
| Puntos del mapa corridos en el email | El dibujo del recorrido usa la escala correcta del mapa (2×) al generar la imagen. |
| "Credenciales no válidas" | Verificá rol + nombre + email exactos; cualquier email puede usarse con el rol correcto. |
| Olvidaste la contraseña | Pantalla **🔑 Olvidé mi contraseña** en el celular, o recuperación por email en la web. |

---

## 11. Anexo: Manual de uso de consultas tkinter

Al hacer `python consulta_db.py`, se ingresa a la ventana **Consulta DB — Salud Natura**, una base de datos de consulta de empleados con un rol, que se selecciona en el cuadro **Rol**. Seleccionar **Autenticar**, y se abre la ventana **Autenticación**, donde ingresa sus datos (la contraseña debe ser de 6 caracteres), luego **Aceptar**; hay opción de recuperación de contraseña de rol. Al hacer clic en **Aceptar**, en la misma ventana inicial se abren los cuadros **Bases de Datos**: cada base tiene distintos campos excepto `staging.db` (clientes nuevos), `final.db` (clientes de un mes de antigüedad) y `clientes.db` (clientes de más de dos meses), las 3 con iguales campos.

La consulta ofrece la posibilidad de descargar listados de campos seleccionados por el rol de empleado. Puede seleccionar las 6 bases de datos. La ventana se extiende a medida que se agregan las bases de datos, pero solo muestra los campos de `staging.db` (los campos son iguales para las 3 bases de clientes); en ella se pueden buscar clientes por campos, en vez de por listados. Luego cada base de datos tiene distintos campos. Se seleccionan con el casillero de verificación todos los campos que se deseen para que se muestren en formato de tabla; mover el scroll.

**Botón CONSULTAR.**

**Add New** sirve para agregar datos en los CAMPOS seleccionados previamente. Puede cargar un rango de registros para completar campos de la base de datos correspondiente; empieza por `staging.db` si fue seleccionada. **CARGAR REGISTROS** pregunta: *"¿Desea cargar el mismo contenido para los N registros de la base de datos STAGING.DB seleccionada?"* (Sí / No / Cancelar).

- Si ingresa **sí**, carga el mismo registro automáticamente para todos los registros seleccionados en el rango; si no ingresa un rango, muestra los campos para todos los registros al hacer clic en **CARGAR REGISTROS**.
- Si ingresa **no**, ingresa los datos en los campos a mano. Clic en **Guardar**, clic en **VOLVER A REGISTROS**.
- **SIGUIENTE BASE: FINAL.DB (3 registros)** → **ADD NEW** / **REGRESAR**. El proceso se repite para `staging.db`, `final.db` y `clientes.db`.

Solo ingresando con rol **Admin** se tiene acceso a crear **NUEVO REGISTRO** o **MODIFICAR REGISTRO** completos de fechas pasadas. Los usuarios solo pueden trabajar y modificar los campos de los registros del día laboral que le corresponden por habilitación del Admin.

### Administración de registros completos

- **NUEVO REGISTRO**: el `cliente_id` se genera al guardar y se muestran todos los campos de la base de datos que elija (`staging.db`, `final.db` o `clientes.db`). Scroll down y **GUARDAR**.
- **MODIFICAR**: pide el `cliente_id` del registro que se quiere modificar; ingresándolo muestra la base de datos donde se encuentra al hacer clic en **CARGAR**, luego se guarda.

Cuando el usuario no es el admin se muestra la tabla de datos de la base de datos seleccionada, y el botón indica cuál es la siguiente base, de la cual —al igual que con la presente— puede seleccionar registros para visualizar combinando las tablas. El casillero a la izquierda se debe activar en los registros que quiera visualizar.

- **FINALIZAR SELECCIÓN**: lo envía a un listado que puede descargar en formatos `.xlsx`, `.pdf`, `.docx` o `.txt`. También lo puede enviar por mail.
- **REGRESAR A INGRESO**: permite seguir trabajando con una nueva selección sin loguearse nuevamente.

En la ventana **Listado de Registros Marcados** hay dos botones **S/N** y el listado combinado abajo. De este listado puede seleccionar un registro para visualizarlo en formato vertical, con todos los campos que desee y para los cuales esté habilitado por su rol.

Clic en **VER** y verá los datos del registro con los campos que se guardaron para visualizar previamente. Puede descargarlo en `.pdf` o `.xlsx`. Si desea marcar otros campos de los que tiene seleccionados, presiona **S** y se abre una ventana mostrando todos los campos disponibles; con el casillero a la izquierda se seleccionan los que se verán y con las flechitas cambia el orden en que serán listados. Las ventanas son responsive: pueden verse en el celular.

También puede descargar la tabla con todos los registros en `.xlsx`, `.pdf`, `.docx` o `.txt`, o bien enviarla por mail. Puede repetir pasos y visualizar varios registros, o regresar al inicio para autenticarse con otro rol si lo tiene o seguir con el mismo.

### Testeo del programa

Para probar la app con otra identidad (otro email, nombre y whatsapp en lugar de los del dueño original) se usa `borrar.py`, que reemplaza esos datos en todos los archivos y bases de datos del proyecto. Ver la guía completa en [Anexo 13: Probar la app como tester (borrar.py)](#13-anexo-probar-la-app-como-tester-borrarpy).

---

## 12. Anexo: Dependencias externas y cuentas

Lo que se tuvo que **instalar fuera de `requirements.txt`** (programas y cuentas gratuitas), con sus lugares de descarga oficiales.

### Programas instalados a mano

| Herramienta | Para qué se usa | Descarga oficial | Cuenta necesaria |
|---|---|---|---|
| Python 3.11+ | Entorno virtual `.venv` del proyecto | https://www.python.org/downloads/ | No |
| Git | Clonar y versionar el proyecto | https://git-scm.com/downloads | No |
| ffmpeg | Convertir el audio del recorrido (webm/ogg) a MP3 para los emails | https://ffmpeg.org/download.html — builds para Windows: https://www.gyan.dev/ffmpeg/builds/ | No (opcional: sin él el audio se envía en su formato original) |
| ngrok | Túnel HTTPS de URL fija para abrir la app en el celular (binario en `C:\Users\NH\ngrok\ngrok.exe`) | https://ngrok.com/download | **Sí** — cuenta gratuita en https://dashboard.ngrok.com (permite reservar el dominio fijo `provolone-resonate-viewing.ngrok-free.dev`) |
| Docker Desktop | Levantar el entorno idéntico a producción con `docker compose up` | https://www.docker.com/products/docker-desktop/ | Opcional (Docker Hub, solo para imágenes propias) |
| Gmail / Google | Envío de emails (SMTP): verificación, recuperación de contraseña y evidencias del recorrido | Contraseña de aplicación: https://myaccount.google.com/apppasswords — se configura en `.env` (`AUTH_GMAIL_USER` / `AUTH_GMAIL_PASSWORD`) | **Sí** — cuenta de Google con verificación en dos pasos activada |
| GitHub | Repositorio del proyecto (`NENIA34/salud_natura`) | https://github.com | **Sí** |

### Instalación automática (sin cuentas)

- **Paquetes de Python**: `pip install -r requirements.txt` los descarga de PyPI; para desarrollo, además `pip install -r requirements-dev.txt` (pytest, httpx, ruff).
- **Tests**: `python -m pytest tests/` (toda la suite está en la carpeta `tests/`) y linter: `ruff check tests/`.

### Servicios web que funcionan sin instalación ni cuentas

- **Mapas del recorrido**: Leaflet (CDN), OpenStreetMap (tiles) y OSRM (rutas) — públicos y gratuitos.
- **Capturas e imágenes**: html2canvas y librerías del frontend se cargan por CDN.

### Cuentas que NO son del tester

- **VPS / Coolify del dueño** (producción): las credenciales viven solo en el `.env` local del dueño (gitignored) y en su servidor. Clonar el repo no las trae.

---

## 13. Anexo: Probar la app como tester (borrar.py)

`borrar.py` reemplaza los datos del dueño original por los del tester **en todos los archivos y bases de datos** del proyecto, de modo que se pueda usar la app con otra identidad: un solo email (compartido por todos los roles) y un solo nombre y whatsapp.

### Requisitos

- Las bases de datos deben estar **pobladas** (`empleados.db`, `staging.db`, etc.): `borrar.py` cambia datos existentes, **no los crea**. Si el proyecto vino sin `.db`, registrar primero los empleados con `registroempleados.py` (o pedirlos al dueño ya poblados).
- Venv activado (`.venv\Scripts\activate`).

### Pasos

1. Ejecutar desde la raíz del proyecto:

```bat
python borrar.py
```

2. Responder las 4 preguntas (Enter = omitir ese dato):

| Pregunta | Cómo responder |
|---|---|
| Nombre y apellido | **Su nombre y apellido** — se asigna a `usuario_db` de **todos los roles** (los 18 empleados) y reemplaza `rolnombre rolapellido` / `rolnombre` / `rolapellido` |
| Dirección | **Su dirección** — se asigna a `direworker` de todos los roles (guardada cifrada) y reemplaza las direcciones de ejemplo |
| Email | **Su email** — reemplaza `rol@gmail.com` en todas las bases (login web, `worker_mail`, clientes) |
| Celular | **Su WhatsApp** — reemplaza `workerwhapp`, `tel_empresa`, `numero_policia` y los marcadores `1111111111`, `5491100000000`, `5491122334455` |

3. El script recorre el proyecto y reemplaza los placeholders en **todas las bases de datos y archivos** automáticamente, respetando el cifrado de campos sensibles (`direworker`, `apellido`, `direcenvio`). Con `python borrar.py --check` solo informa qué reemplazaría, sin modificar nada.

4. Al final muestra el resumen: qué se modificó y dónde.

5. Probar la app con **cualquier rol**:

```bat
python consulta_db.py
```

Login con: **rol** (ej. `promotor`), **su nombre**, **su email** y contraseña `123456` (la misma para todos los empleados). El mismo login funciona en el celular (`movil.html`) y en la app web.

### Alternativa: configurar_test.py (pipeline de placeholders)

Si se quiere además personalizar los demás placeholders del repo (whatsapp de prueba `5491100000000`, email de contacto, nombre del titular) se puede correr antes:

```bat
python tests/configurar_test.py
```

y luego `python borrar.py` + `python seed_test_data.py` para poblar los clientes de prueba. Nota: `borrar.py` no toca `.env`, `seed_test_data.py`, `scripts/reemplazo_test.py` ni `tests/configurar_test.py` (el pipeline de placeholders) — si corre `seed_test_data.py` después de `borrar.py`, su verificación de que `rol@gmail.com` sigue en `staging.db` ya no aplica (fue reemplazado por su email).