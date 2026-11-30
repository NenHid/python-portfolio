# ESPECIFICACIONES EXHAUSTIVAS — App Móvil Web Salud Natura

> **PROTOCOLO DE SESIÓN** (obligatorio):
> 1. Al iniciar sesión: leer este archivo completo (es la memoria del proyecto).
> 2. Antes de cada acción: releer rápido la sección relevante.
> 3. Al terminar: actualizar las secciones afectadas (nunca borrar información válida).
> 4. NO leer los archivos grandes con `read` (se distorsionan): usar `grep` con anclas.
> 5. Si este archivo no existe al inicio de una sesión, asumir que estas specs son correctas.
>
> **ESTADO REAL al 13-ago 23:30**: cambiado abajo. Todo lo de hoy está APLICADO y compilado OK.

## 1. Resumen del proyecto

App web móvil para recorridos de visita de salud (promotoras). El celular abre una URL, planifica la secuencia de visitas, las recorre con mapa (Leaflet + OpenStreetMap + rutas OSRM), saca fotos/audios, y envía por Gmail un informe con foto del mapa (mapa + panel derecho completo) y adjuntos.

- **Servidor**: `consulta_movil.py` (Python, `http.server.ThreadingHTTPServer`, puerto **8300**). Comparte lógica con `consulta_db.py` (handler `_RecorridoHTTPHandler`, cifrado, permisos, geocodificación, SMTP). Web servida en `http://127.0.0.1:8300/movil.html`.
- **Túnel público**: ngrok con dominio fijo `https://provolone-resonate-viewing.ngrok-free.dev` → 8300. El celular entra por esa URL.
- **SO**: Windows, rutas `C:\Users\NH\...`. WSL2/MINGW para comandos.
- **Directorio** (workdir):
  `/mnt/c/Users/NH/Desktop/Pag web dinámica/s logueo salud_natura.git/salud_natura`
  (= `C:\Users\NH\Desktop\Pag web dinámica\s logueo salud_natura.git\salud_natura`)

## 2. Inventario de archivos (tamaños aprox.)

| Archivo | Rol |
|---|---|
| `recorrido.html` (~2858 líneas, ~120 KB, script único inline) | TODO el frontend del recorrido. **EN .gitignore (línea 13)** — no se commitea. |
| `consulta_db.py` (~290 KB, 6230 líneas) | Lógica compartida: handler HTTP, permisos, cifrado, `_enviar_email_evidencia` (SMTP), endpoints. |
| `consulta_movil.py` | Servidor app móvil (8300): `/movil.html`, `/api/registros`, `/api/armar_recorrido`; flag `--quiet` (no abre navegador). |
| `movil.html` | Login del celular (identificación rol+nombre+email) → arma recorrido → regenera `recorrido.html`. |
| `vigilar_tunel.py` | Vigía auto-recuperación ngrok + servidor (ver §11). |
| `relanzar_ngrok.bat` | Relanza server 8300 + ngrok dominio fijo + lanza el vigía. Pasos [1/7]..[7/7]. |
| `URL_APP.txt` | Instrucciones URL fija + permisos cámara/mic en el celular. |
| `.env` | Secretos: `AUTH_DATABASE_URL`, `AUTH_SECRET_KEY`, `AUTH_GMAIL_USER`, `AUTH_GMAIL_PASSWORD`, `AUTH_BASE_URL`. |
| `__e2e_nuevo.js` | E2E 2 escenarios (Android nativa / iOS modern) — ver §12. |
| `__e2e_final.js`, `__final_check.js` | E2E/tests viejos (legacy, no borrar sin confirmar). |
| `resguardo_20260812_recorrido/recorrido.html` + `NOTA.txt` | Baseline/resguardo para diff final. |
| `arrancar_movil.bat` | Levanta SOLO el server 8300 (sin ngrok). |
| `envios.log` | (creado en runtime) Registro de cada envío a Gmail — ver §10. |

CDNs usados en `recorrido.html` (head):
- Leaflet `1.9.4` unpkg (css + js).
- `modern-screenshot@4.7.0/dist/index.js` jsdelivr; onerror → unpkg. **¡4.4.41 NO EXISTE (404)!** UMD global: `modernScreenshot`.
- `html2canvas@1.4.1/dist/html2canvas.min.js` jsdelivr; onerror → unpkg. UMD global: `html2canvas`.

## 3. Flujo de la jornada (recorrido.html)

1. Login en `movil.html` → se genera `recorrido.html` con los registros elegidos embebidos (`DESTINOS`).
2. Se arma el plan: tocar destinos en el mapa o lista → `planSeleccion`.
3. `confirmarPlan()` → `iniciarJornada()`:
   - **Limpia los slots de fotos/audios** (8 slots → null).
   - Muestra `#lista`, oculta `#plan-lista`, muestra `#barra-finalizar`, `actualizarNumerosPlan()` y `actualizarResumenVisitas()`.
4. Cada destino: `tocarDestino(d, true)`:
   - `d._visitado=true`, `idxEnVisita=paradas.length`, `ordenVisita++`, `letra=letraDe(ordenVisita)`.
   - `d._letrasVisita.push(letra)` (acumulador — revisita agrega letra).
   - `paradas.push({letra,d,nombre,direccion,lat,lng,estado:'en_curso'})`.
   - **Llama `actualizarResumenVisitas()`** (clave: el resumen muestra la visita activa) y `trazarTramoAzul(si,d,letra)` (ruta OSRM azul `#4080ff` + bloque `#seg-instr-{si}` con pasos y **nombre+dirección** en el encabezado).
5. `finalizarVisita(si)`: estado→`'completada'`, elimina bloque `#seg-instr-{si}`, `actualizarResumenVisitas()`.
6. `FINALIZAR JORNADA` → `finalizarJornada()`: `obtenerPuntoFinal()` = GPS real (`navigator.geolocation`); fallback: último visitado, luego Origen. Marcador magenta `#c050d0`.
7. `mostrarSelectorRegreso()` → `regresoElegido('casa'|'mapa'|'sitio')` → `registrarRegreso(letra,dest)`: parada nueva estado `'regreso'`, marcadores magenta, `trazarRegreso()` (OSRM, `regresoPolyline` magenta), y **`map.fitBounds(...regreso.getBounds())`** para encuadrar la ruta de regreso.
8. `estadoJornada()`: `'JORNADA FINALIZADA' | 'JORNADA INICIADA' | 'PLAN CONFIRMADO' | 'PLANIFICANDO'`.

### Modelo de datos clave
- `DESTINOS[]`: `{nombre, direccion, lat, lng, _visitado, _letrasVisita[], _marker, _sinUbic}`.
- `paradas[]`: `{letra, d, nombre, direccion, lat, lng, estado:'en_curso'|'completada'|'regreso'}`.
- `letraDe(n)`: A–Z, luego `V{n}`. `_letrasVisita` array (revisita → `C·E` en el círculo).
- Reglas de letras: visitados SIEMPRE con letra; "Siguiente" muestra letra solo si el sitio ya la tiene.
- `rutaCache` (clave `lat1,lng1;lat2,lng2`), `planPolylines[]`, `segmentPolylines[]` (azul), `regresoPolyline`, `regresoRuta`.
- `idxEnVisita`, `enVisitaActiva`, `jornadaIniciada`, `jornadaCerrada`, `ordenVisita`, `planSeleccion`.
- `puntoFinal={lat,lng,direccion}`, `regresoDestino`, marcadores. Geocoding reverso: Nominatim (CORS).

## 4. Resumen de visitas (panel derecho)

- `#resumen-visitas` es **primer hijo directo de `#panel`, ANTES de `#lista`** (fuera de la lista scrolleable) → sticky, nunca se scrollea, siempre visible en app y captura.
- `actualizarResumenVisitas()` (se llama en: iniciarJornada, tocarDestino, finalizarVisita, registrarRegreso):
  - Completadas: `✅ A. María González — Belgrano 150, Jardín América` (`.rv-hecho`).
  - Visita activa: `🟡 Visitando A. María González — ...` (`.rv-actual`) + **`🟠 Siguiente: Carlos López — 9 de Julio 250...`** (`.rv-prox`).
  - Entre visitas: `🟠 Siguiente: ...`; si no quedan: `🏁 Recorrido finalizado`.
  - Jornada cerrada: `📍 Punto final: <dirección>` + `🔚 Regreso: <nombre> — <dirección>` (`.rv-regreso`).
- CSS: `#resumen-visitas{flex:none;margin:3px 0;padding:4px 6px;background:#12241a;border:1px solid #2a4a2e;border-radius:4px;font-size:11px}`; ≤820px `13px`; landscape `12px`. Clases: `.rv-titulo` (dorado `#d4af37`), `.rv-item`, `.rv-hecho` (`#a8d8a8`), `.rv-actual` (`#4080ff`), `.rv-prox` (`#e09030`), `.rv-regreso` (`#c070e0`).

## 5. Panel derecho — orden del HTML

`<h2> 📍 "rolnombre rolapellido"` > `#origen-info` > `#status` > `#totales` > `btn-iniciar` (PLANIFICAR) + `btn-iniciar2` (INICIAR) + `btn-replan` > `media-bar`:
  📸 FOTO 1/4 · 📁 GALERÍA · 🔴 GRABAR AUDIO · ⏹ DETENER AUDIO · 🎙 GRABADORA · ▶️ ESCUCHAR AUDIO · **♻ REINICIAR FOTOS/AUDIOS** (`reiniciarMedia()`, gris `#555`)
> `#barra-finalizar` (FINALIZAR JORNADA) > botones Enviar ×4 (`enviarMedia('familia'|'empresa'|'policia'|'mi')`) > `.emergencia-btn` POLICÍA > **`#resumen-visitas`** > `#lista` (`#seg-instr-{si}`) > `#controles-sigilo` / GPS-mic-cerrar.

**Botoneras compactas**: desktop `.media-btn{font-size:13px;padding:7px 6px}`; `.iniciar-btn{13px/7px}`; `.emergencia-btn{18px/9px}`. ≤820px: `media-btn 17px/7px 4px/min-height 44px`; landscape: `20px/10px 4px/56px`; `pointer:coarse`: `18px/7px 4px/44px`.

## 6. Modo captura ("modo foto") — el panel completo sale en la imagen

- CSS: `body.modo-captura` oculta (`display:none !important`) a: `.iniciar-btn`, `.media-bar`, `.emergencia-btn`, `#controles-sigilo`, `#plan-lista`; además `#resumen-visitas{font-size:13px}`, `.rv-item{line-height:1.35}`, `#lista{overflow-y:visible}`.
- JS en `enviarMedia(destino)`: `body.classList.add('modo-captura')` ANTES de `leerArchivos()` (captura) y `classList.remove('modo-captura')` al terminar (en `.then` y `.catch`). Pantalla en la foto: título + status + resumen completo + lista al tope.

## 7. Captura "todo completo" (adjunto mapa_plan.jpg)

**Cadena de captura** (`capturarScreenshot()`):
1. `capturarConDisplayMedia()` — nativa `navigator.mediaDevices.getDisplayMedia({preferCurrentTab:true})`, timeout 20 s (Android Chrome). `ultimoMetodoCaptura='nativa'`.
2. `capturarConModernScreenshot()` — `modernScreenshot.domToBlob(document.body, {scale: dpr||2, backgroundColor:'#0a1a0d'})`; **antes inlinea los tiles** (`inlinearTiles()` → data URLs + `restaurarTiles()` post-captura) porque iOS Safari no carga imágenes externas en foreignObject. `='modern'`.
3. `capturarConHtml2canvas()` — `html2canvas(document.body, {useCORS:true, scale:min(dpr,3), backgroundColor:'#0a1a0d'})`, timeout 45 s. `='html2canvas'`.
4. `capturarCanvas()` — redibujo manual del mapa (último recurso). `='canvas'`.
- **`capturaDefectuosa(blob)`** (valida modern y html2canvas): dibuja en canvas 1/4 — defectuosa si `oscuros(<32,<32,<40) > 98%` O `claros(>210,>200,>180) < 15%` → se descarta y cae al siguiente método.
- **`convertirAJpeg(blob, 0.88)`**: el PNG se convierte a JPEG q88 vía canvas (`mapa_plan.jpg`, `image/jpeg`, ~300-700 KB — 5× más liviano).
- `capturarMapa()`: `#lista.scrollTop=0` → `esperarTilesListos(26)` → `capturarScreenshot()`.
- En headless Edge el foreignObject-SVG con `<img>` no renderiza → `capturaDefectuosa` detecta y cae a html2canvas. En iPhone real modern-screenshot es el camino estándar. **El "negro" que se veía antes era bug del decoder del E2E, no de la app.**

## 8. Envío por Gmail

- `enviarMedia(destino)`: `configDestino()` → `EMAIL_FAMILIAR` / `EMAIL_EMPRESA` / `EMAIL_POLICIA` / `WORKER_MAIL` (constantes del HTML).
- Flujo: `leerArchivos()` (captura + lee fotos/audios) → `detenerAudioPromesa()` + `esperarGuardadoAudio()` (hasta 4 s — el audio recién grabado viaja SIEMPRE) → `enviarPorEmail(cfg, a)`.
- `prepararAdjuntos()`: `capturarMapa()` → `convertirAJpeg(snap, .88)` + `leerFotos()` + `leerAudios()`.
- `enviarPorEmail()`: POST `/enviar_evidencia` con `{to, asunto, cuerpo, adjuntos[{nombre,mime,base64}]}`, `AbortController` **95 s**, `cache:'no-store'`. **Reintento**: 1 a los 3 s si error de red; si falla → `'❌ Sin conexión con la PC — el túnel se estaba reiniciando. Esperá unos segundos y volvé a tocar Enviar.'`; si `AbortError` → `'tiempo agotado'`.
- `armarMensaje(cfg, a)`: `📎 texto - NOMBRE_PROM · 🗺 estado · 📍 Visitas n/N · 🚗 km/min · 📸/🎤/🗺 adjuntos · 🔑 Evidencia: DRIVE_MAIL`.
- Confirmación: `✅ Enviado a X por Gmail (n foto(s) · n audio(s) · mapa).`

## 9. Fotos y audios

- `FOTO_MAX=4`, `AUDIO_MAX=4`. Claves: `fotoKey(n)=FOTO_KEY_'_'n`, `audioKey(n)=AUDIO_KEY_'_'n` (n=1..4). IndexedDB.
- `leerFotos()` / `leerAudios()`: leen los 4 slots (NO borran).
- **`reiniciarMedia()`** (botón ♻): `detenerAudioPromesa()` + borra los 8 slots + `actualizarEstadoMedia()` + `#rec-status` = `'✅ Fotos y audios reiniciados — la próxima etapa va desde cero'`. **Sin diálogos** ("la URL no pregunta, actúa").
- `actualizarEstadoMedia()`: `#rec-status` ← `📸 Fotos: n/4 · 🎤 Audios: n/4` + `actualizarBtnFoto()` (📸 FOTO n/4).
- `iniciarJornada()` limpia los slots. Enviar NO borra nada; el ♻ es la forma de empezar etapa nueva.
- MIME: `audio_1.m4a`/`.webm` (`audioMimeBase`/`audioExt`); foto: `foto_1.jpg`.

## 10. Backend (consulta_db.py / consulta_movil.py)

- `consulta_movil.py` (8300): `_MovilHTTPHandler(_RecorridoHTTPHandler)`; GET → `/`→`/movil.html`; `_cache_no_store`; POST `/api/identificar`, `/api/registros`, `/api/armar_recorrido`. **`--quiet`** para no abrir navegador (lo usa el vigía). Imports: `_identificar_usuario`, `_cambiar_password`, `_listar_registros_por_rol`, `_armar_recorrido_web`, `_enviar_email_evidencia`.
- `_RecorridoHTTPHandler.do_POST` (~1184): `/guardar_reporte`, `/enviar_evidencia`, `/identificar`. `end_headers()` agrega `Cache-Control: no-store` si `_cache_no_store`. `_parsear_body()` lee Content-Length → JSON.
- `_enviar_email_evidencia(to, asunto, cuerpo_html, adjuntos)` (~772): SMTP `smtp.gmail.com:587`, auth del `.env`; `_audio_a_mp3()` convierte adjuntos (webm→mp3 si aplica). **HOY: timeout 15→30 s y reintentos 2→1** (ya aplicado).
- **HOY APLICADO — log de envíos**: en el handler `/enviar_evidencia` se escribe en `envios.log` (junto al proyecto, UTF-8, append): `ISO | to=... | ok=... | adj=N | kb=... | err=...`. Importa `datetime` (ya importado).
- GET `/envio_estado` (~1177): `{ok:true, email:'ok'|'falta'}` — usado por el vigía y la app (`fetch('/envio_estado')`).
- `recorrido.html` **NO se commitea** (`.gitignore:13`). Baseline: `resguardo_20260812_recorrido/`.

## 11. Vigía del túnel (vigilar_tunel.py) — NUEVO HOY

- Bucle **cada 20 s**: `http_ok(LOCAL=http://127.0.0.1:8300/envio_estado, 4 s)`; si falla → relanza `consulta_movil.py --quiet` (stdout → `%TEMP%\movil_server.log`). Si local OK pero `PUBLIC=https://provolone-resonate-viewing.ngrok-free.dev/envio_estado` falla (12 s) → `taskkill /F /IM ngrok.exe` + `ngrok http --url=https://DOMAIN 8300 --log stdout` (→ `%TEMP%\ngrok_err.log`), espera hasta 60 s línea `started tunnel`.
- Constantes: `NGROK = C:\Users\NH\ngrok\ngrok.exe`, `DOMAIN = provolone-resonate-viewing.ngrok-free.dev`, log `%TEMP%\vigilar_tunel.log`, `CREATE_NO_WINDOW` en Windows.
- **Single-instance**: socket centinela `127.0.0.1:4041` — si ya corre, la nueva instancia sale.
- `relanzar_ngrok.bat` (HOY): reenumerado **[1/7]..[7/7]** — [5/7] ngrok (`start "" /b`), **[6/7] lanza el vigía** (`start "vigia-tunel" /min`), [7/7] espera URL. Línea 94 ya anunciaba `Vigilancia: %TEMP%\vigilar_tunel.log`.
- Compilado OK (`py_compile` consulta_db.py, consulta_movil.py, vigilar_tunel.py).
- Causa raíz histórica del "no envía" (diagnosticado): la sesión ngrok se cerró (18:43, `session closed, starting reconnect loop` + `i/o timeout` ~4.5 h) → la URL pública no respondía → el POST del celular nunca llegaba. NO era SMTP. También hubo `ConnectionAbortedError (WinError 10053)`: el celular abortaba por payload grande → mitigado con JPEG + 95 s + reintento.

## 12. E2E — `__e2e_nuevo.js` (ACTUALIZADO HOY)

- Requiere pupeeteer-core: `require('C:/Users/NH/node_modules/puppeteer-core')` (NO `__tmp_pkg`). Edge: `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`. **Requiere el servidor 8300 corriendo** (`arrancar_movil.bat`).
- Ejecutar: `node.exe __e2e_nuevo.js 2>&1 | grep -v "Debugger\|For help\|Waiting for"` (timeout ≥600 s). En la corrida de hoy el usuario ABORTÓ (probó en el celular real).
- `ESCENARIO_ANDROID` args: `--no-sandbox --disable-gpu --auto-select-desktop-capture-source=tab --use-fake-ui-for-media-stream`. `ESCENARIO_IOS`: `Object.defineProperty(navigator.mediaDevices,'getDisplayMedia',{value:undefined})`.
- `nueva()`: `setCacheEnabled(false)`, goto `http://127.0.0.1:8300/recorrido.html?v=<Date.now()>`, viewport 800×600, `networkidle2` + 6 s; intercepta POST `/enviar_evidencia` → `posts[]`.
- Flujo: confirmarPlan + DESTINOS (A María González, B Carlos López, C Sofía Ramírez, D Juan Pérez) → iniciarJornada → 4× (tocarDestino + 4.5 s + finalizarVisita) → **durante visita A verifica resumen: `Visitando A. María González — Belgrano 150` + `Siguiente: (B\\. )?Carlos López — 9 de Julio 250`** → finalizarJornada con GPS stub `(-27.0300,-55.2310)` → `regresoElegido('casa')` → verifica A-D + E revisita Sofía (`C·E`), punto final, regreso.
- **Bloque 5 (NUEVO)**: guardar foto+audio fake → **♻ `reiniciarMedia()` → verificar `leerFotos()/leerAudios()` = 0 y 0** → guardar de nuevo → **hook de `window.capturarScreenshot` que registra `__modoCapturaEnCaptura`** (body tiene `modo-captura` durante la captura) → `enviar(page, posts, 1)` → diag (`metodo`, `modernOk`, `h2cOk`, `gdm`), status, **adjuntos esperados `audio_1.webm, foto_1.jpg, mapa_plan.jpg`** → **check mapa: `base64` empieza con `/9j/` (JPEG) y <800 KB** → `analizarCapturaEnPagina(page, b64)` (análisis en el NAVEGADOR con canvas: w/h, oscurosPct, clarosPct, magentaPx).
- **Bloque 6 (NUEVO)**: **2º envío a Empresa** → espera `posts.length >= 2` (60 s) → verifica adjuntos del post2 + mapa. (Validación de "varias veces sin salir de la URL".)
- Ya NO se usa decoder PNG en Node — `decodificarPNG`/`analizarCaptura` fueron reemplazados por `analizarCapturaEnPagina` (el viejo tenía el bug de `prev` corrupto que mostraba todo negro).
- Valores de referencia (con decoder viejo): iOS modern claros ~40%, oscuros ~20%, magenta ≥10-20k px. Android nativa: 800×450 (crop del fake-tab, no de la app).

## 13. Diagnósticos y verdades aprendidas (no perder)

- **modern-screenshot @4.7.0 es la versión correcta** (4.4.41 = 404).
- En headless Edge el SVG + foreignObject + `<img>` NO decodifica → captura DOM negra; html2canvas sí funciona. El iPhone real soporta modern-screenshot. Captura nativa con fake-UI en Edge funciona.
- Tiles OSM y Nominatim con CORS `*`.
- Layout: desktop #map flex1 / #divider 14px / #panel 320px; vertical móvil mapa 40dvh arriba; landscape 52vw/48vw.
- Comandos: sintaxis JS del HTML → Node: extraer `<script>` inline a `__tmp_check.js` y `node --check`; grep con anclas; NUNCA `read` de archivos >500 líneas.
- **Los bashes que tiran SIGPIPE en este entorno (uso de `python3`) no existían hoy: el entorno está estable.**

## 14. Estado actual y próximos pasos

**HECHO hoy (13-ago):**
- [x] `recorrido.html`: modo captura, JPEG q88 (`mapa_plan.jpg`), botón ♻ reiniciarMedia, reintento de red + mensajes.
- [x] `consulta_movil.py`: flag `--quiet`.
- [x] `vigilar_tunel.py` escrito y compilado OK.
- [x] `relanzar_ngrok.bat`: [1/7]..[7/7], lanza el vigía en [6/7].
- [x] `consulta_db.py`: log `envios.log` + SMTP timeout 30 s / 1 reintento (compilado OK).
- [x] `__e2e_nuevo.js`: modo captura, JPEG checks, ♻, 2º envío, `analizarCapturaEnPagina` (sintaxis OK).
**HECHO 14-ago (pedido de la usuaria tras mandar gmail real):**
- [x] **Textos del panel AL DOBLE** (escritura legible en el gmail): duplicados #origen-info, #status, #totales, #lista, .instruccion, .plan-item, .plan-dir, .plan-num, #resumen-visitas, .rv-titulo, .rec-status, #panel h2, body (en base y en las 3 media queries: ≤820, ≤359, landscape). Botoneras (media-btn, iniciar-btn, emergencia-btn) NO cambiaron. Se eliminó `body.modo-captura #resumen-visitas{font-size:13px}` (la captura ahora muestra el tamaño real duplicado del panel). Valores: teléfono vertical resumen 26px, lista 30px, status 32px, h2 38px.
- [x] **Zoom fino**: `L.map('map', {zoomSnap: 0.2, zoomDelta: 0.2})` — los botones +/−, teclado y pellizco ajustan cada 0.2 niveles (antes 1.0 = 5× más grueso). `descargarTiles2x` robustecido con `Math.round(map.getZoom())` (con zoom fraccionario los tiles del DOM ya no coinciden con un entero).
- [x] **Círculos de números/letras FIJOS en 36px (16-08)**: `.num-circulo` (blancos, número/letra en negro sobre el mapa) con **diámetro = 36px**, IGUAL al círculo azul del origen (`origenMarker`, circleMarker radius 18 = 36px, que NO crece con el zoom). Letra proporcional: fuente **20px**, interlínea 34px, radio 18px; ancho auto para composiciones (C·E). **`escalarLetras()` eliminado** (antes crecía 28→84px según zoom): ya no hay crecimiento al acercarse (decidido con la usuaria: "fijos 36px en todo zoom", "no modificar el mapa" = solo los círculos, nada más). VERIFICADO con probe: zoom 13 y 14.6 → alto 36px idéntico, fuente 20px, sin errores. (Ojo al editar: NUNCA volver a llamar `escalarLetras` ni reintroducir el crecimiento — el pedido vigente es tamaño fijo igual al azul.)
- [x] **TrazarTramoAzul a prueba de OSRM**: el bloque `#seg-instr-{si}` (encabezado `🔴 A. nombre — dirección` con herencia de tamaño del panel + botón `✅ FINALIZAR VISITA` width 100%) se crea AL INSTANTE; la ruta azul/pasos/km se insertan cuando OSRM responde (fetch con **AbortController timeout 15 s**); en fallo queda "⚠ Ruta no disponible — seguí la calle a mano" pero el botón ya está. Nunca más queda la jornada trabada sin botón verde.
- [x] **Modo captura robusto**: `Promise.resolve().then(leerArchivos)` — un fallo síncrono cae en .catch y la clase `modo-captura` se quita apenas termina la captura (y en catch): nunca más desaparece el INICIAR/barra.
- [x] **Zoom de confort (vista inicial)**: `ajustarVistaInicial` ahora `map.setView(centro, max(getBoundsZoom(bounds.pad(0.12)) − 1, 13))` — la mitad de cuadras en el mismo rectángulo (encuadre 112% − 1 nivel = 200%), sin recortes. Visitas/regreso siguen encuadrando la ruta.
**INCIDENTE CORREGIDO (15-08 03:00)**: al insertar `escalarLetras` (turno anterior), la edición ancló en el `}).addTo(map);` del trazo de plan propuesto (línea ~413, dentro de `dibujar`) en vez del de la tileLayer (línea ~257) — la función quedó LOCAL de `dibujar`, nunca global → `actualizarNumerosPlan`→`escalarLetras()` lanzaba *ReferenceError* → `trazarTramoAzul` nunca se ejecutaba → **sin bloque, sin FINALIZAR VISITA, trabada en A** (síntoma reportado por la usuaria). Reparado: función + `map.on('zoomend')` movidas a nivel superior, tras la tileLayer (línea ~258) y restaurada `dibujar`. VERIFICADO con probe headless (puppeteer): plan→iniciar→visita A (bloque+botón verde+ruta azul)→finalizar→visita B (bloque ok), sin errores de consola. El servidor sirve el archivo de disco (GET con `Cache-Control: no-store`), así que el celular toma el fix al reabrir; sin caché que limpiar.
- [x] **Envíos SIN diálogos en PC (16-08)**: la usuaria reportó "se abren ventanas para guardar foto y audio y al Enviar se abre otra ventana (como si no supiera que envía 3 elementos: mapa, fotos, audios)". Causas y fixes en `recorrido.html`: (1) `guardarFotoBlob` y el guardado de audio descargaban el archivo en PC (`if (!esTactil()) <a download>`) "para verificación" → **eliminado**: la foto/audio queda solo en IndexedDB y viaja en los envíos; (2) `capturarScreenshot` usaba `getDisplayMedia` en cualquier dispositivo → el diálogo "elegir qué compartir" de Chrome era la "otra ventana" → ahora `var nativo = esTactil() && ...`: en PC (no táctil) captura en SILENCIO con modern-screenshot→html2canvas→canvas; en el celular táctil sigue la captura nativa (exige el gesto fresco). VERIFICADO con probe (viewport 1280×700, no táctil): foto guardada en DB con 0 descargas, captura sin método 'nativa', 0 descargas en todo el flujo. El celular (online) no cambia.
- [ ] Pendiente: confirmar en el celular real (botón FINALIZAR, vista inicial más cerca, círculos 36px fijos, orientación/ruta).
- [ ] Corrida E2E completa — sigue pendiente (la usuaria probó en el celular real).
- [ ] Smoke test iPhone real (pendiente del usuario) — modern-screenshot con tiles inlineados + envío real a Gmail.
- [ ] Confirmar que las modificaciones de hoy NO rompieron la vista en el celular (probaste con URL fija).

- [x] **Orden por prompt en consulta_db.py (pedido pre-PR, 15-08)**: el selector inline "ORDENAR POR (PRIMARIAS):" fue ELIMINADO (la usuaria pidió explícitamente *no desplegables ni de ninguna otra forma*). Ahora, JUSTO ANTES de mostrar los registros (`_consultar`), `simpledialog.askstring` pide con el texto exacto: *"Ingrese la secuencia de campos por los que quiera ordenar las bases de datos staging.db, final.db y clientes.db: " (ingrese los campos separados por `, ` — ejemplo: cp, dni, nombre...)*. `initialvalue` = último texto; Cancelar conserva el anterior. La secuencia tipiada ordena los registros (ORDER BY multi-campo + sort Python en `fetch_records`) y reordena las columnas de la tabla (primera columna = primer campo tipiado, segunda = segundo, etc. — lógica de columnas líderes ya existente en tkinter1). `_primary_order_active()` lee ahora `_primary_order_text` (ya no `_primary_order_var`); el texto se persiste en el save/restore de filtros (`primary_order_selected`). Importado `simpledialog`. py_compile OK. Pendiente: probar en mano.
**HECHO 15-08 2ª pasada — panel derecho (pedido de la usuaria: texto gigante, sin scroll, FINALIZAR inalcanzable):**
- [x] **Parte superior del panel a 10px** (solo reglas BASE; la usuaria aclaró que su versión local es escritorio/horizontal, NO la query landscape — "no va la ventana horizontal"): `#panel h2` 14→10, `#origen-info` 22→10, `#status` 24→10, `#totales` 24→10. Botoneras/lista/resumen intactos; queries ≤820 y landscape ≤900 NO se tocaron (la versión online/celular queda igual).
- [x] **Scroll del panel (bug de fondo corregido)**: `#panel` pasó de `overflow:hidden` a `overflow-y:auto;overflow-x:hidden` y `#lista` a `flex:1 1 auto;overflow-y:visible` — antes, al crecer el recorrido, la lista flex (sin `min-height:0` + overflow interno) no podía encogerse y el excedente se RECORTABA (por eso "ni ampliando el panel aparecía el scroll"). Ahora el PANEL es el contenedor de scroll en escritorio (la lista mantiene overflow-y:auto para móviles).
- [x] **Auto-scroll al iniciar visita** (en `trazarTramoAzul`, DESPUÉS del append del botón — el primer intento corría antes y anclaba a un bloque vacío): ancla el borde inferior del botón `✅ FINALIZAR VISITA` al borde del panel (`bY+16−clientHeight`, clamp) y, en móviles, a la lista (`offsetTop` resta). El encabezado queda arriba del botón y los pasos de OSRM llegan debajo. También `enviarMedia` resetea `panel.scrollTop=0` antes de capturar (además del `lista.scrollTop=0` existente).
- [x] **Revisita verificada en probe**: tocar el círculo de un destino ya visitado tras FINALIZAR abre una visita extra con letra nueva (A·B; patrón C·E) — ya existía y quedó accesible; confirma la usuaria en su pantalla local.
- **VERIFICADO con probes puppeteer (viewport 1280×700)**: top en 10px, panel con scroll (scrollHeight 1160 > 700), bloque+botón verde visibles al pie (sub-pixel 0.16px), clic FINALIZAR OK (status "✅ ... completado"), revisita A·B OK, paso 2º FINALIZAR OK, sin errores de consola (solo favicon 404, inofensivo).

**Próximos (cuando el usuario diga):** correr E2E en verde; luego diff vs `resguardo_20260812_recorrido/`; actualizar este archivo al cerrar iteración.

## 15. Errores a no reintroducir

- NO usar `modern-screenshot@4.4.41`.
- NO mover `#resumen-visitas` de vuelta dentro de `#lista` (debe ser hijo directo de `#panel`, sticky).
- NO quitar llamadas a `actualizarResumenVisitas()` en `tocarDestino`.
- NO volver a `mapa_plan.png` (la usuaria pidió JPEG).
- NO eliminar `capturaDefectuosa` ni el escalón html2canvas.
- NO reintroducir el decoder PNG viejo del E2E (los reintentos SMTP quedaron en 1, no en 2).
- NO borrar los `__e2e_*.js` legacy sin preguntar.
- En el panel: mantener botoneras compactas (≥44 px de toque en móvil) y los 4 botones Enviar visibles.
- El vigía ya está integrado en el .bat: no relanzar ngrok sin el vigía en producción.