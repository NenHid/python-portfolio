"""
TkinterAdmin — Interfaz gráfica para administrar permisos de acceso
a campos de bases de datos según rol del usuario.

Uso:
    python tkinter_admin.py

Requiere: Python 3.10+, Tkinter (incluido en la instalación estándar)
"""

import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.permissions import (
    ALL_ROLES, ROLE_DISPLAY, ALL_DBS, DB_DISPLAY, DB_FIELDS_ORDERED,
    DB_EMPLEADOS,
    get_permissions, save_permissions, get_roles_for_field,
    set_field_permission,
)
from app.cifrado import _cifrar_campo, _descifrar_campo


# ===============================================================
# Colores del tema (coinciden con login.html / registro.html)
# ===============================================================
COLOR_BG = "#0a1a0d"
COLOR_BG2 = "#0d2010"
COLOR_CARD = "#111d14"
COLOR_BORDER = "#d4af37"
COLOR_GOLD = "#d4af37"
COLOR_GOLD_HOVER = "#c5a231"
COLOR_TEXT = "#e8e0d0"
COLOR_TEXT_DIM = "rgba(232,224,208,.5)"
COLOR_INPUT_BG = "rgba(255,255,255,.06)"
COLOR_ERROR_BG = "rgba(200,50,50,.15)"
COLOR_ERROR_TEXT = "#e07070"
COLOR_SUCCESS_BG = "rgba(50,200,50,.15)"
COLOR_SUCCESS_TEXT = "#70e070"

# Tkinter no soporta rgba directamente, usamos colores sólidos equivalentes
TK_BG = "#0a1a0d"
TK_CARD = "#162618"
TK_INPUT = "#1e3222"
TK_GOLD = "#d4af37"
TK_GOLD_HOVER = "#c5a231"
TK_GOLD_DISABLED = "#8a7a4a"
TK_TEXT = "#e8e0d0"
TK_TEXT_DIM = "#9a9a8a"
TK_ERROR_BG = "#2a1414"
TK_ERROR_TEXT = "#e07070"
TK_SUCCESS_TEXT = "#70e070"
TK_WHITE = "#ffffff"
TK_BLACK = "#000000"
TK_ROW_EVEN = "#1a2e1e"
TK_ROW_ODD = "#162618"


# ===============================================================
# Utilidades de fuente
# ===============================================================
FONT_TITLE = ("Cinzel", 16, "bold")
FONT_SUBTITLE = ("EB Garamond", 11)
FONT_BODY = ("EB Garamond", 10)
FONT_SMALL = ("EB Garamond", 9)
FONT_LABEL = ("Cinzel", 8, "normal")
FONT_BUTTON = ("Cinzel", 9, "bold")
FONT_MONO = ("Courier", 9)


# ===============================================================
# Estilo ttk
# ===============================================================
def configurar_estilo():
    style = ttk.Style()
    style.theme_use("clam")

    style.configure(".", background=TK_BG, foreground=TK_TEXT, font=FONT_BODY)
    style.configure("TLabel", background=TK_BG, foreground=TK_TEXT, font=FONT_BODY)
    style.configure("TFrame", background=TK_BG)
    style.configure("Card.TFrame", background=TK_CARD, relief="solid", borderwidth=1)
    style.configure("CardTitle.TLabel",
                    background=TK_CARD, foreground=TK_GOLD, font=FONT_TITLE)
    style.configure("CardSubtitle.TLabel",
                    background=TK_CARD, foreground=TK_TEXT_DIM, font=FONT_SUBTITLE)
    style.configure("FieldLabel.TLabel",
                    background=TK_CARD, foreground=TK_TEXT_DIM, font=FONT_LABEL)
    style.configure("Gold.TButton",
                    background=TK_GOLD, foreground=TK_BLACK, font=FONT_BUTTON,
                    borderwidth=0, focuscolor="none")
    style.map("Gold.TButton",
              background=[("active", TK_GOLD_HOVER), ("disabled", TK_GOLD_DISABLED)],
              foreground=[("disabled", "#333333")])
    style.configure("Dim.TButton",
                    background=TK_INPUT, foreground=TK_TEXT, font=FONT_BUTTON,
                    borderwidth=0, focuscolor="none")
    style.map("Dim.TButton",
              background=[("active", "#2a4030")])

    # Treeview
    style.configure("Treeview",
                    background=TK_CARD, foreground=TK_TEXT,
                    fieldbackground=TK_CARD, rowheight=28,
                    font=FONT_BODY, borderwidth=0)
    style.configure("Treeview.Heading",
                    background=TK_INPUT, foreground=TK_GOLD,
                    font=FONT_LABEL, borderwidth=1)
    style.map("Treeview",
              background=[("selected", TK_GOLD)],
              foreground=[("selected", TK_BLACK)])

    # Checkbutton
    style.configure("TCheckbutton",
                    background=TK_BG, foreground=TK_TEXT, font=FONT_BODY)
    style.map("TCheckbutton",
              background=[("active", TK_BG), ("!active", TK_BG)])

    # Radiobutton
    style.configure("Gold.TRadiobutton",
                    background=TK_CARD, foreground=TK_TEXT, font=FONT_BODY,
                    indicatorbackground=TK_INPUT, indicatormargin=4)
    style.map("Gold.TRadiobutton",
              background=[("active", TK_CARD), ("!active", TK_CARD)],
              indicatorbackground=[("selected", TK_GOLD), ("!selected", TK_INPUT)])

    # Combobox
    style.configure("TCombobox",
                    background=TK_INPUT, foreground=TK_TEXT,
                    fieldbackground=TK_INPUT, arrowcolor=TK_GOLD,
                    font=FONT_BODY, selectbackground=TK_INPUT,
                    selectforeground=TK_TEXT)
    style.map("TCombobox",
              fieldbackground=[("focus", TK_INPUT), ("!focus", TK_INPUT)])

    # LabelFrame
    style.configure("TLabelframe",
                    background=TK_BG, foreground=TK_GOLD,
                    font=FONT_LABEL, bordercolor=TK_GOLD)
    style.configure("TLabelframe.Label",
                    background=TK_BG, foreground=TK_GOLD, font=FONT_LABEL)

    # Scrollbar
    style.configure("TScrollbar",
                    background=TK_INPUT, troughcolor=TK_BG,
                    bordercolor=TK_CARD, arrowcolor=TK_GOLD)

    return style


# ===============================================================
# Aplicación principal
# ===============================================================
class TkinterAdmin:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("TkinterAdmin — Salud Natura")
        self.root.configure(bg=TK_BG)
        self.root.geometry("900x700")
        self.root.minsize(800, 600)

        # Centrar en pantalla
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - 900) // 2
        y = (sh - 700) // 2
        self.root.geometry(f"900x700+{x}+{y}")

        self.style = configurar_estilo()
        self.permisos = get_permissions()
        self.admin_autenticado = False

        # Estado para mostrar DBs
        self._db_frames: list[tuple[str, ttk.Frame]] = []

        self._build_ui()

    def _clear(self):
        for w in self.root.winfo_children():
            w.destroy()

    def _build_ui(self):
        self._clear()

        main = ttk.Frame(self.root, style="TFrame")
        main.pack(fill="both", expand=True, padx=30, pady=30)

        card = ttk.Frame(main, style="Card.TFrame")
        card.pack(fill="both", expand=True, padx=10, pady=10)
        self._card = card

        inner = ttk.Frame(card, style="Card.TFrame")
        inner.pack(fill="both", expand=True, padx=30, pady=25)

        ttk.Label(inner, text="TkinterAdmin",
                  style="CardTitle.TLabel").pack()
        ttk.Label(inner, text="Panel de Administración de Permisos",
                  style="CardSubtitle.TLabel").pack(pady=(0, 25))

        self._inner = inner
        self._mostrar_autenticacion()

    # ── Autenticación: login o crear admin ──
    def _mostrar_autenticacion(self):
        self._limpiar_inner()

        if self._hay_admin_en_db():
            self._mostrar_login_admin()
        else:
            self._mostrar_crear_admin()

    def _hay_admin_en_db(self) -> bool:
        for db_name, table in (("empleados.db", "empleados"),
                                ("staging.db", "clientes"),
                                ("final.db", "clientes")):
            path = os.path.join(os.path.dirname(__file__), db_name)
            if not os.path.exists(path):
                continue
            try:
                conn = sqlite3.connect(path)
                row = conn.execute(
                    f"SELECT 1 FROM {table} WHERE rol = 'admin' LIMIT 1"
                ).fetchone()
                conn.close()
                if row:
                    return True
            except Exception:
                continue
        return False

    # ── Login Admin existente ──
    def _mostrar_login_admin(self):
        f = ttk.Frame(self._inner, style="Card.TFrame")
        f.pack(pady=20)

        ttk.Label(f, text="Verificación de identidad",
                  style="CardTitle.TLabel", font=("Cinzel", 13, "bold")).pack()
        ttk.Label(f, text="Ingrese sus credenciales de Admin",
                  style="CardSubtitle.TLabel").pack(pady=(5, 20))

        form = ttk.Frame(f, style="Card.TFrame")
        form.pack()

        ttk.Label(form, text="NOMBRE COMPLETO", style="FieldLabel.TLabel").pack(
            anchor="w", pady=(0, 4))
        self._entry_usuario_db = tk.Entry(form, bg=TK_INPUT, fg=TK_TEXT,
                                          insertbackground=TK_GOLD,
                                          font=FONT_BODY, relief="flat", bd=6)
        self._entry_usuario_db.pack(fill="x", pady=(0, 14), ipady=4)

        ttk.Label(form, text="CONTRASEÑA", style="FieldLabel.TLabel").pack(
            anchor="w", pady=(0, 4))
        self._entry_pass = tk.Entry(form, show="•", bg=TK_INPUT, fg=TK_TEXT,
                                    insertbackground=TK_GOLD,
                                    font=FONT_BODY, relief="flat", bd=6)
        self._entry_pass.pack(fill="x", pady=(0, 6), ipady=4)

        self._error_label = ttk.Label(form, text="", foreground=TK_ERROR_TEXT,
                                       background=TK_CARD, font=FONT_SMALL)
        self._error_label.pack(pady=(6, 0))

        btn_f = ttk.Frame(self._inner, style="Card.TFrame")
        btn_f.pack(pady=10)

        ttk.Button(btn_f, text="INGRESAR", style="Gold.TButton",
                   command=self._autenticar_login).pack(pady=4)

        olvido = ttk.Label(self._inner,
                           text="¿Olvidaste tu contraseña?",
                           foreground=TK_GOLD, background=TK_CARD,
                           font=FONT_SUBTITLE, cursor="hand2")
        olvido.pack()
        olvido.bind("<Button-1>", lambda e: self._mostrar_recuperar())

    def _autenticar_login(self):
        usuario_db = self._entry_usuario_db.get().strip()
        password = self._entry_pass.get()

        if not usuario_db or not password:
            self._error_label.config(text="Debe ingresar nombre completo y contraseña")
            return

        autenticado = self._verificar_admin_db(usuario_db, password)
        if autenticado:
            self.admin_autenticado = True
            self._error_label.config(text="", foreground=TK_SUCCESS_TEXT)
            self._mostrar_pregunta_permisos()
        else:
            self._error_label.config(
                text="Credenciales inválidas.",
                foreground=TK_ERROR_TEXT)

    def _verificar_admin_db(self, nombre: str, password: str) -> bool:
        import hashlib
        for db_name, table in (("empleados.db", "empleados"),
                                ("staging.db", "clientes"),
                                ("final.db", "clientes")):
            path = os.path.join(os.path.dirname(__file__), db_name)
            if not os.path.exists(path):
                continue
            try:
                conn = sqlite3.connect(path)
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    f"SELECT * FROM {table} WHERE rol = 'admin'"
                ).fetchall()
                row = None
                for r in rows:
                    d = dict(r)
                    if db_name == "empleados.db":
                        match_name = str(d.get("usuario_db", "") or "")
                    else:
                        apellido = _descifrar_campo(d.get("apellido", "") or "")
                        match_name = f"{d.get('nombre', '') or ''} {apellido}".strip()
                    if match_name == nombre:
                        row = r
                        break
                conn.close()
                if row:
                    stored_hash = row["password_hash"]
                    salt = row["password_salt"]
                    computed = hashlib.pbkdf2_hmac(
                        "sha256",
                        password.encode("utf-8"),
                        salt.encode("utf-8"),
                        100_000,
                    ).hex()
                    if computed == stored_hash:
                        return True
            except Exception:
                continue
        return False

    # ── Crear Admin (primera vez) ──
    def _mostrar_crear_admin(self):
        f = ttk.Frame(self._inner, style="Card.TFrame")
        f.pack(pady=20)

        ttk.Label(f, text="Crear cuenta de Administrador",
                  style="CardTitle.TLabel", font=("Cinzel", 13, "bold")).pack()
        ttk.Label(f, text="No hay Admin registrado. Complete el formulario.",
                  style="CardSubtitle.TLabel").pack(pady=(5, 20))

        form = ttk.Frame(f, style="Card.TFrame")
        form.pack()

        ttk.Label(form, text="NOMBRE COMPLETO", style="FieldLabel.TLabel").pack(
            anchor="w", pady=(0, 4))
        self._entry_usuario_db = tk.Entry(form, bg=TK_INPUT, fg=TK_TEXT,
                                          insertbackground=TK_GOLD,
                                          font=FONT_BODY, relief="flat", bd=6)
        self._entry_usuario_db.pack(fill="x", pady=(0, 10), ipady=4)

        ttk.Label(form, text="EMAIL", style="FieldLabel.TLabel").pack(
            anchor="w", pady=(0, 4))
        self._entry_email = tk.Entry(form, bg=TK_INPUT, fg=TK_TEXT,
                                     insertbackground=TK_GOLD,
                                     font=FONT_BODY, relief="flat", bd=6)
        self._entry_email.pack(fill="x", pady=(0, 10), ipady=4)

        ttk.Label(form, text="CONTRASEÑA (mín. 6 caracteres)",
                  style="FieldLabel.TLabel").pack(anchor="w", pady=(0, 4))
        self._entry_newpass = tk.Entry(form, show="•", bg=TK_INPUT, fg=TK_TEXT,
                                       insertbackground=TK_GOLD,
                                       font=FONT_BODY, relief="flat", bd=6)
        self._entry_newpass.pack(fill="x", pady=(0, 6), ipady=4)

        self._error_label = ttk.Label(form, text="", foreground=TK_ERROR_TEXT,
                                       background=TK_CARD, font=FONT_SMALL)
        self._error_label.pack(pady=(6, 0))

        btn_f = ttk.Frame(self._inner, style="Card.TFrame")
        btn_f.pack(pady=15)

        ttk.Button(btn_f, text="CREAR ADMIN", style="Gold.TButton",
                   command=self._crear_admin).pack()

    def _crear_admin(self):
        import hashlib, secrets
        usuario_db = self._entry_usuario_db.get().strip()
        email = self._entry_email.get().strip()
        password = self._entry_newpass.get()

        if not usuario_db or not email or not password:
            self._error_label.config(text="Todos los campos son obligatorios")
            return
        if len(password) < 6:
            self._error_label.config(text="La contraseña debe tener al menos 6 caracteres")
            return
        if "@" not in email or "." not in email:
            self._error_label.config(text="Email inválido")
            return

        salt = secrets.token_hex(16)
        pwd_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000
        ).hex()
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        db_path = os.path.join(os.path.dirname(__file__), "empleados.db")
        try:
            conn = sqlite3.connect(db_path)
            conn.execute(
                "INSERT INTO empleados (worker_mail, usuario_db, password_hash, "
                "password_salt, rol, fecha_alta, activo, date) "
                "VALUES (?, ?, ?, ?, 'admin', ?, 1, ?)",
                (email, usuario_db, pwd_hash, salt, ahora, ahora),
            )
            conn.commit()
            conn.close()
        except Exception as e:
            try:
                db_path = os.path.join(os.path.dirname(__file__), "staging.db")
                conn = sqlite3.connect(db_path)
                # Split compound name for clientes table
                partes = usuario_db.split(' ', 1)
                nom = partes[0] if partes else usuario_db
                ape = partes[1] if len(partes) > 1 else ''
                conn.execute(
                    "INSERT INTO clientes (email, nombre, apellido, password_hash, "
                    "password_salt, email_verificado, activo, fecha_alta, rol, date) "
                    "VALUES (?, ?, ?, ?, ?, 1, 1, ?, 'admin', ?)",
                    (email, nom, _cifrar_campo(ape), pwd_hash, salt, ahora, ahora),
                )
                conn.commit()
                conn.close()
            except Exception as e2:
                self._error_label.config(text=f"Error al crear Admin: {e2}")
                return

        self._error_label.config(text="Admin creado correctamente.",
                                  foreground=TK_SUCCESS_TEXT)
        self.admin_autenticado = True
        self.root.after(1000, self._mostrar_pregunta_permisos)

    # ── Recuperar contraseña ──
    def _mostrar_recuperar(self):
        self._limpiar_inner()

        f = ttk.Frame(self._inner, style="Card.TFrame")
        f.pack(pady=20)

        ttk.Label(f, text="Recuperar contraseña",
                  style="CardTitle.TLabel", font=("Cinzel", 13, "bold")).pack()
        ttk.Label(f, text="Ingrese su email para recibir el enlace",
                  style="CardSubtitle.TLabel").pack(pady=(5, 20))

        form = ttk.Frame(f, style="Card.TFrame")
        form.pack()

        ttk.Label(form, text="EMAIL", style="FieldLabel.TLabel").pack(
            anchor="w", pady=(0, 4))
        self._entry_rec_email = tk.Entry(form, bg=TK_INPUT, fg=TK_TEXT,
                                         insertbackground=TK_GOLD,
                                         font=FONT_BODY, relief="flat", bd=6)
        self._entry_rec_email.pack(fill="x", pady=(0, 6), ipady=4)

        self._rec_error = ttk.Label(form, text="", foreground=TK_ERROR_TEXT,
                                     background=TK_CARD, font=FONT_SMALL)
        self._rec_error.pack(pady=(6, 0))

        btn_f = ttk.Frame(self._inner, style="Card.TFrame")
        btn_f.pack(pady=15)

        ttk.Button(btn_f, text="ENVIAR ENLACE", style="Gold.TButton",
                   command=self._enviar_recuperacion).pack(pady=4)

        ttk.Button(btn_f, text="VOLVER", style="Dim.TButton",
                   command=self._build_ui).pack()

    def _enviar_recuperacion(self):
        import smtplib
        from email.mime.text import MIMEText
        email = self._entry_rec_email.get().strip()

        if not email or "@" not in email:
            self._rec_error.config(text="Email inválido")
            return

        admin_data = None
        for db_name, table in (("empleados.db", "empleados"),
                                ("staging.db", "clientes"),
                                ("final.db", "clientes")):
            path = os.path.join(os.path.dirname(__file__), db_name)
            if not os.path.exists(path):
                continue
            try:
                conn = sqlite3.connect(path)
                conn.row_factory = sqlite3.Row
                where_col = "worker_mail" if db_name == "empleados.db" else "email"
                row = conn.execute(
                    f"SELECT * FROM {table} WHERE {where_col} = ? AND rol = 'admin'",
                    (email,),
                ).fetchone()
                conn.close()
                if row:
                    admin_data = dict(row)
                    break
            except Exception:
                continue

        if not admin_data:
            self._rec_error.config(text="No hay Admin con ese email")
            return

        import secrets
        token = secrets.token_urlsafe(32)
        expira = datetime.now() + timedelta(hours=1)

        db_path = os.path.join(os.path.dirname(__file__), "staging.db")
        try:
            conn = sqlite3.connect(db_path)
            conn.execute(
                "CREATE TABLE IF NOT EXISTS reset_tokens ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "email TEXT NOT NULL, token TEXT UNIQUE NOT NULL, "
                "expira TIMESTAMP NOT NULL, usado INTEGER DEFAULT 0)"
            )
            conn.execute(
                "INSERT INTO reset_tokens (email, token, expira) VALUES (?, ?, ?)",
                (email, token, expira),
            )
            conn.commit()
            conn.close()
        except Exception as e:
            self._rec_error.config(text=f"Error al generar token: {e}")
            return

        enlace = f"http://localhost:8010/restablecer?token={token}"
        asunto = "Recuperación de contraseña - TkinterAdmin"
        cuerpo = f"""
        <html><body style="font-family:Arial;padding:20px;">
        <h2>Recupera tu contraseña de Admin</h2>
        <p>Haz clic para restablecer tu contraseña:</p>
        <p><a href="{enlace}" style="display:inline-block;padding:12px 24px;
        background:#d4af37;color:#0a1a0d;text-decoration:none;border-radius:6px;">
        Restablecer contraseña</a></p>
        <p style="color:#888;">Este enlace expira en 1 hora.</p>
        </body></html>
        """

        smtp_host = os.getenv("SMTP_HOST") or os.getenv("AUTH_SMTP_HOST", "smtp.gmail.com")
        smtp_port = int(os.getenv("SMTP_PORT") or os.getenv("AUTH_SMTP_PORT", "587"))
        smtp_user = os.getenv("SMTP_USER") or os.getenv("AUTH_GMAIL_USER")
        smtp_pass = os.getenv("SMTP_PASSWORD") or os.getenv("AUTH_GMAIL_PASSWORD")
        email_from = os.getenv("EMAIL_FROM", smtp_user)

        if not smtp_user or not smtp_pass:
            self._rec_error.config(
                text="SMTP no configurado. Token generado: use /restablecer?token=" + token,
                foreground=TK_GOLD,
            )
            return

        try:
            msg = MIMEText(cuerpo, "html")
            msg["Subject"] = asunto
            msg["From"] = email_from
            msg["To"] = email
            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
            self._rec_error.config(text="Email enviado. Revise su bandeja de entrada.",
                                    foreground=TK_SUCCESS_TEXT)
        except Exception as e:
            self._rec_error.config(text=f"Error al enviar email. Token: {token}",
                                    foreground=TK_ERROR_TEXT)

    # ── Pregunta: ¿otorgar permisos? (después de autenticación) ──
    def _mostrar_pregunta_permisos(self):
        self._limpiar_inner()

        f = ttk.Frame(self._inner, style="Card.TFrame")
        f.pack(pady=30)

        ttk.Label(f, text="Admin, desea otorgar permisos\nde acceso según rol?",
                  style="CardSubtitle.TLabel",
                  font=FONT_SUBTITLE).pack(pady=(0, 20))

        btn_frame = ttk.Frame(f, style="Card.TFrame")
        btn_frame.pack()

        self._respuesta = tk.StringVar(value="N")

        ttk.Radiobutton(btn_frame, text="Sí", variable=self._respuesta,
                        value="S", style="Gold.TRadiobutton").pack(
            side="left", padx=15)
        ttk.Radiobutton(btn_frame, text="No (por defecto)", variable=self._respuesta,
                        value="N", style="Gold.TRadiobutton").pack(
            side="left", padx=15)

        accion = ttk.Frame(self._inner, style="Card.TFrame")
        accion.pack(pady=25)

        self._btn_continuar = tk.Button(accion, text="CONTINUAR",
                                         bg=TK_GOLD, fg=TK_BLACK,
                                         activebackground=TK_GOLD_HOVER,
                                         activeforeground=TK_BLACK,
                                         font=FONT_BUTTON, bd=0,
                                         cursor="hand2",
                                         command=self._procesar_pregunta)
        self._btn_continuar.pack()

    def _procesar_pregunta(self):
        respuesta = self._respuesta.get()
        if respuesta == "S":
            try:
                self._mostrar_seleccion_rol()
            except Exception as e:
                messagebox.showerror("Error", f"Error al mostrar selección de rol:\n{e}")
        elif respuesta == "N":
            self.root.destroy()
        else:
            messagebox.showwarning("Selección vacía",
                                    "Debe seleccionar Sí o No antes de continuar.")

    # ── Selección de UN rol (radiobutton) ──
    def _mostrar_seleccion_rol(self):
        self._limpiar_inner()

        f = ttk.Frame(self._inner, style="Card.TFrame")
        f.pack(fill="both", expand=True)

        ttk.Label(f, text="Seleccione el rol a configurar",
                  style="CardTitle.TLabel", font=("Cinzel", 13, "bold")).pack()
        ttk.Label(f, text="Elija un rol y asigne los permisos correspondientes",
                  style="CardSubtitle.TLabel").pack(pady=(5, 15))

        can = tk.Canvas(f, bg=TK_CARD, highlightthickness=0)
        scroll = ttk.Scrollbar(f, orient="vertical", command=can.yview)
        scroll_f = ttk.Frame(can, style="Card.TFrame")

        scroll_f.bind("<Configure>", lambda e: can.configure(scrollregion=can.bbox("all")))
        can.create_window((0, 0), window=scroll_f, anchor="nw")
        can.configure(yscrollcommand=scroll.set)

        can.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self._rol_var = tk.StringVar(value="")
        cols = 4
        for i, rol in enumerate(ALL_ROLES):
            display = ROLE_DISPLAY.get(rol, rol.upper())
            rb = ttk.Radiobutton(scroll_f, text=display,
                                 variable=self._rol_var, value=rol,
                                 style="Gold.TRadiobutton")
            rb.grid(row=i // cols, column=i % cols, sticky="w", padx=10, pady=3)

        btn_f = ttk.Frame(f, style="Card.TFrame")
        btn_f.pack(pady=15)

        ttk.Button(btn_f, text="CONFIGURAR PERMISOS", style="Gold.TButton",
                   command=self._procesar_seleccion_rol).pack()

    def _procesar_seleccion_rol(self):
        rol = self._rol_var.get()
        if not rol:
            messagebox.showwarning("Selección vacía",
                                    "Debe seleccionar un rol.")
            return
        self._rol_actual = rol
        self._mostrar_edicion_permisos(rol)

    # ── Edición de permisos para un rol específico ──
    def _mostrar_edicion_permisos(self, rol: str):
        self._limpiar_inner()

        rol_display = ROLE_DISPLAY.get(rol, rol.upper())

        self._inner.pack_forget()
        main_scroll = tk.Canvas(self._card, bg=TK_CARD, highlightthickness=0)
        main_vbar = ttk.Scrollbar(self._card, orient="vertical", command=main_scroll.yview)
        main_content = ttk.Frame(main_scroll, style="Card.TFrame")

        main_content.bind("<Configure>",
                          lambda e: main_scroll.configure(
                              scrollregion=main_scroll.bbox("all")))
        main_scroll.create_window((0, 0), window=main_content, anchor="nw")
        main_scroll.configure(yscrollcommand=main_vbar.set)

        main_scroll.pack(side="left", fill="both", expand=True)
        main_vbar.pack(side="right", fill="y")

        def _on_mousewheel(event):
            main_scroll.yview_scroll(int(-1 * (event.delta / 120)), "units")
        def _bind_scroll(w):
            w.bind("<MouseWheel>", _on_mousewheel, add="+")
            for child in w.winfo_children():
                _bind_scroll(child)
        _bind_scroll(main_content)

        inner = ttk.Frame(main_content, style="Card.TFrame")
        inner.pack(fill="both", expand=True, padx=20, pady=15)
        self._inner2 = inner

        ttk.Label(inner, text=f"Permisos para: {rol_display}",
                  style="CardTitle.TLabel", font=("Cinzel", 13, "bold")).pack()
        ttk.Label(inner, text="Marque READ (lectura) o CREATE (lectura+escritura) por campo",
                  style="CardSubtitle.TLabel").pack(pady=(5, 20))

        # Forzar lectura fresca del JSON
        from app.permissions import reload_permissions
        perms = reload_permissions()
        self._perm_vars = {}

        for db_name in [d for d in ALL_DBS if d != DB_EMPLEADOS]:
            entries = DB_FIELDS_ORDERED.get(db_name, [])
            self._crear_tabla_db(inner, db_name, entries, rol, perms)

        # Bind mousewheel scroll to all permission widgets (after creation)
        def _on_mousewheel(event):
            main_scroll.yview_scroll(int(-1 * (event.delta / 120)), "units")
        def _bind_scroll(w):
            w.bind("<MouseWheel>", _on_mousewheel, add="+")
            for child in w.winfo_children():
                _bind_scroll(child)
        _bind_scroll(inner)

        btn_f = ttk.Frame(inner, style="Card.TFrame")
        btn_f.pack(pady=20)

        ttk.Button(btn_f, text="GUARDAR CAMBIOS", style="Gold.TButton",
                   command=lambda: self._guardar_cambios(rol)).pack(side="left", padx=6)
        ttk.Button(btn_f, text="CANCELAR", style="Dim.TButton",
                   command=self._build_ui).pack(side="left", padx=6)
        ttk.Button(btn_f, text="SALIR", style="Dim.TButton",
                   command=self.root.destroy).pack(side="left", padx=6)

    def _crear_tabla_db(self, parent: ttk.Frame, db_name: str,
                         entries: list[tuple[int, str, str]] | list[tuple[int, str]],
                         rol: str, perms: dict):
        db_title = DB_DISPLAY.get(db_name, db_name.upper())

        db_frame = ttk.LabelFrame(parent, text=f"  {db_title}  ",
                                  style="TLabelframe")
        db_frame.pack(fill="x", pady=(0, 16))

        hdr = ttk.Frame(db_frame, style="Card.TFrame")
        hdr.pack(fill="x", padx=5, pady=(8, 0))

        for col, w, anc in [("N°", 35, "center"), ("CAMPO", 200, "w"),
                              ("PERMISO", 110, "center")]:
            lbl = tk.Label(hdr, text=col, bg=TK_INPUT, fg=TK_GOLD,
                           font=FONT_LABEL, width=w // 7, anchor=anc)
            lbl.pack(side="left", padx=(0, 2), ipady=3)

        sep = tk.Frame(db_frame, bg=TK_GOLD, height=1)
        sep.pack(fill="x", padx=5, pady=4)

        for item in entries:
            if len(item) == 3:
                num, field_name, _ = item
            else:
                num, field_name = item

            fp = perms.get(db_name, {}).get(field_name, {"read": [], "create": []})
            read_set = set(fp["read"])
            create_set = set(fp["create"])
            if rol in create_set:
                permiso_actual = "CREATE"
            elif rol in read_set:
                permiso_actual = "READ"
            else:
                permiso_actual = "NONE"

            bg_row = TK_ROW_EVEN if num % 2 == 0 else TK_ROW_ODD
            row_f = tk.Frame(db_frame, bg=bg_row)
            row_f.pack(fill="x", padx=5, pady=1)

            tk.Label(row_f, text=str(num), bg=bg_row, fg=TK_TEXT_DIM,
                     font=FONT_MONO, width=4, anchor="center").pack(side="left")

            tk.Label(row_f, text=field_name, bg=bg_row, fg=TK_GOLD,
                     font=("EB Garamond", 10, "bold"), width=28,
                     anchor="w", padx=4).pack(side="left")

            perm_var = tk.StringVar(value=permiso_actual)
            combo = ttk.Combobox(row_f, textvariable=perm_var,
                                 values=["READ", "CREATE", "NONE"],
                                 state="readonly", width=10, font=FONT_BODY)
            combo.pack(side="left", padx=4)
            # Prevent mousewheel from cycling this Combobox value
            combo.bind("<MouseWheel>", lambda e: "break", add="+")

            self._perm_vars[(db_name, field_name)] = perm_var

    def _guardar_cambios(self, rol: str):
        from app.permissions import reload_permissions
        perms = reload_permissions()

        cambios = 0
        for (db_name, field_name), var in getattr(self, "_perm_vars", {}).items():
            nuevo_perm = var.get()
            fp = perms.get(db_name, {}).get(field_name, {"read": [], "create": []})
            read_r = set(fp["read"])
            create_r = set(fp["create"])

            if nuevo_perm == "READ":
                if rol not in read_r or rol in create_r:
                    read_r.add(rol)
                    create_r.discard(rol)
                    cambios += 1
            elif nuevo_perm == "CREATE":
                if rol not in create_r or rol in read_r:
                    create_r.add(rol)
                    read_r.discard(rol)
                    cambios += 1
            elif nuevo_perm == "NONE":
                if rol in read_r or rol in create_r:
                    read_r.discard(rol)
                    create_r.discard(rol)
                    cambios += 1

            # Ensure the field record exists in perms
            if db_name not in perms:
                perms[db_name] = {}
            if field_name not in perms[db_name]:
                perms[db_name][field_name] = {"read": [], "create": []}
            perms[db_name][field_name]["read"] = sorted(read_r)
            perms[db_name][field_name]["create"] = sorted(create_r)

        if cambios > 0:
            from app.permissions import save_permissions
            save_permissions(perms)
            messagebox.showinfo("Guardado",
                                f"Permisos para {ROLE_DISPLAY.get(rol, rol.upper())} "
                                f"actualizados correctamente.\n"
                                f"{cambios} campo(s) modificado(s).")
        else:
            messagebox.showinfo("Sin cambios",
                                "No se detectaron cambios.")

        self._preguntar_otro_rol()

    def _preguntar_otro_rol(self):
        respuesta = messagebox.askyesno(
            "Configurar otro rol",
            "¿Desea configurar otro rol?")
        if respuesta:
            self._mostrar_seleccion_rol()
        else:
            messagebox.showinfo("Finalizado",
                                "Configuración de permisos finalizada.")
            self.root.destroy()

    def _limpiar_inner(self):
        for w in self._card.winfo_children():
            if w is not self._inner:
                w.destroy()
        for w in self._inner.winfo_children():
            w.destroy()
        try:
            self._inner.pack(fill="both", expand=True, padx=30, pady=25)
        except tk.TclError:
            pass


# ===============================================================
# Punto de entrada
# ===============================================================
def main():
    root = tk.Tk()
    try:
        root.iconbitmap(default="")
    except Exception:
        pass
    app = TkinterAdmin(root)
    root.mainloop()


if __name__ == "__main__":
    main()
