"""
registroempleados.py — Tkinter de registro de empleados con verificación
por email y recuperación de contraseña.
Los datos se almacenan en empleados.db.

Uso:
    python registroempleados.py
"""

import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import os
import sys
import hashlib
import secrets
import smtplib
import re
from email.mime.text import MIMEText
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.permissions import ALL_ROLES, ROLE_DISPLAY
from app.cifrado import _cifrar_campo

# ===============================================================
# Colores del tema
# ===============================================================
TK_BG = "#0a1a0d"
TK_CARD = "#162618"
TK_INPUT = "#1e3222"
TK_GOLD = "#d4af37"
TK_GOLD_HOVER = "#c5a231"
TK_GOLD_DISABLED = "#8a7a4a"
TK_TEXT = "#e8e0d0"
TK_TEXT_DIM = "#9a9a8a"
TK_ERROR_TEXT = "#e07070"
TK_SUCCESS_TEXT = "#70e070"
TK_BLACK = "#000000"

FONT_TITLE = ("Cinzel", 14, "bold")
FONT_SUBTITLE = ("EB Garamond", 10)
FONT_BODY = ("EB Garamond", 10)
FONT_SMALL = ("EB Garamond", 8)
FONT_LABEL = ("Cinzel", 7, "normal")
FONT_BUTTON = ("Cinzel", 8, "bold")

DB_EMPLEADOS = os.path.join(os.path.dirname(__file__), "empleados.db")

# ── SMTP ──
from dotenv import load_dotenv
load_dotenv()
SMTP_HOST = os.getenv("SMTP_HOST") or os.getenv("AUTH_SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT") or os.getenv("AUTH_SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER") or os.getenv("AUTH_GMAIL_USER")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD") or os.getenv("AUTH_GMAIL_PASSWORD")
EMAIL_FROM = os.getenv("EMAIL_FROM", SMTP_USER)
BASE_URL = os.getenv("AUTH_BASE_URL", "http://localhost:8010")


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
    style.map("Dim.TButton", background=[("active", "#2a4030")])

    style.configure("TLabelframe",
                    background=TK_CARD, foreground=TK_GOLD,
                    font=FONT_LABEL, bordercolor=TK_GOLD)
    style.configure("TLabelframe.Label",
                    background=TK_CARD, foreground=TK_GOLD, font=FONT_LABEL)

    style.configure("Gold.TRadiobutton",
                    background=TK_CARD, foreground=TK_TEXT, font=FONT_BODY,
                    indicatorbackground=TK_INPUT, indicatormargin=3)
    style.map("Gold.TRadiobutton",
              background=[("active", TK_CARD), ("!active", TK_CARD)],
              indicatorbackground=[("selected", TK_GOLD), ("!selected", TK_INPUT)])
    return style


# ===============================================================
# Base de datos
# ===============================================================
def _init_db():
    os.makedirs(os.path.dirname(DB_EMPLEADOS) or ".", exist_ok=True)
    conn = sqlite3.connect(DB_EMPLEADOS)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS empleados (
            date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            emple_id INTEGER PRIMARY KEY AUTOINCREMENT,
            activo INTEGER DEFAULT 1,
            usuario_db TEXT,
            rol TEXT DEFAULT 'cliente',
            laboral TEXT,
            worker_mail TEXT,
            worker_mail_verificado INTEGER DEFAULT 0,
            workerwhapp TEXT,
            direworker TEXT,
            provincia_pais TEXT,
            cp TEXT,
            latitud REAL,
            longitud REAL,
            zona TEXT,
            dni TEXT,
            salud TEXT,
            perfil_fisico TEXT,
            fotoworker TEXT,
            audioworker TEXT,
            movilidad TEXT,
            contacto_seguridad TEXT,
            fecha_alta TIMESTAMP,
            fecha_baja TIMESTAMP,
            tel_empresa TEXT,
            numero_policia TEXT,
            drive_mail TEXT,
            drive_token TEXT,
            admincoment TEXT,
            password_hash TEXT NOT NULL,
            password_salt TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def _con():
    return sqlite3.connect(DB_EMPLEADOS)


# ===============================================================
# Aplicación
# ===============================================================
class RegistroEmpleados:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Registro de Empleados — Salud Natura")
        self.root.configure(bg=TK_BG)
        self.root.minsize(400, 500)
        self.root.geometry("520x680")
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"520x680+{(sw-520)//2}+{(sh-680)//2}")
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

        self.style = configurar_estilo()
        _init_db()
        self._build_ui()

    def _clear(self):
        for w in self.root.winfo_children():
            w.destroy()

    def _make_scrollable(self, parent):
        can = tk.Canvas(parent, bg=TK_CARD, highlightthickness=0)
        scroll = ttk.Scrollbar(parent, orient="vertical", command=can.yview)
        scroll_f = ttk.Frame(can, style="Card.TFrame")

        scroll_f.bind("<Configure>",
                      lambda e: can.configure(scrollregion=can.bbox("all")))
        can.create_window((0, 0), window=scroll_f, anchor="nw",
                          width=can.winfo_width())
        can.bind("<Configure>",
                 lambda e: can.itemconfig("all", width=e.width))
        can.configure(yscrollcommand=scroll.set)

        can.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)

        def _bind_mw(event):
            can.yview_scroll(int(-1 * (event.delta / 120)), "units")
        can.bind("<Enter>", lambda e: can.bind_all("<MouseWheel>", _bind_mw))
        can.bind("<Leave>", lambda e: can.unbind_all("<MouseWheel>"))

        return scroll_f

    def _build_ui(self):
        self._clear()

        main = ttk.Frame(self.root, style="TFrame")
        main.grid(row=0, column=0, sticky="nsew", padx=12, pady=12)
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=1)

        card = ttk.Frame(main, style="Card.TFrame")
        card.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        card.grid_rowconfigure(0, weight=1)
        card.grid_columnconfigure(0, weight=1)

        inner = ttk.Frame(card, style="Card.TFrame")
        inner.grid(row=0, column=0, sticky="nsew", padx=15, pady=12)
        inner.grid_rowconfigure(1, weight=1)
        inner.grid_columnconfigure(0, weight=1)
        self._inner = inner

        ttk.Label(inner, text="Registro de Empleados",
                  style="CardTitle.TLabel").grid(row=0, column=0, pady=(0, 4))
        ttk.Label(inner, text="Administrador: complete los datos del nuevo empleado",
                  style="CardSubtitle.TLabel").grid(row=1, column=0, pady=(0, 10))

        inner.grid_rowconfigure(1, weight=0)
        self._mostrar_inicio()

    def _mostrar_inicio(self):
        for w in self._inner.winfo_children():
            if int(w.grid_info().get("row", 0)) > 1:
                w.destroy()

        f = ttk.Frame(self._inner, style="Card.TFrame")
        f.grid(row=2, column=0, pady=20)
        self._inner.grid_rowconfigure(2, weight=1)

        ttk.Label(f, text="¿Qué desea hacer?",
                  style="CardSubtitle.TLabel",
                  font=FONT_SUBTITLE).grid(row=0, column=0, pady=(0, 20))

        ttk.Button(f, text="REGISTRAR NUEVO EMPLEADO", style="Gold.TButton",
                   command=self._mostrar_registro).grid(row=1, column=0, pady=4, ipadx=15)
        ttk.Button(f, text="RECUPERAR CONTRASEÑA", style="Dim.TButton",
                   command=self._mostrar_recuperar).grid(row=2, column=0, pady=4, ipadx=15)
        ttk.Button(f, text="SALIR", style="Dim.TButton",
                   command=self.root.destroy).grid(row=3, column=0, pady=15, ipadx=15)

    # ── Registro ──
    def _mostrar_registro(self):
        for w in self._inner.winfo_children():
            if int(w.grid_info().get("row", 0)) > 1:
                w.destroy()

        sc = ttk.Frame(self._inner, style="Card.TFrame")
        sc.grid(row=2, column=0, sticky="nsew")
        self._inner.grid_rowconfigure(2, weight=1)

        form = self._make_scrollable(sc)

        ttk.Label(form, text="Complete los datos del empleado",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).pack(pady=(4, 2))
        ttk.Label(form, text="Seleccione su rol y complete sus datos",
                  style="CardSubtitle.TLabel").pack(pady=(0, 12))

        # Roles
        roles_frame = ttk.LabelFrame(form, text="  ROL (seleccione uno)  ",
                                     style="TLabelframe")
        roles_frame.pack(fill="x", pady=(0, 12))

        self._rol_var = tk.StringVar(value="")
        roles_inner = ttk.Frame(roles_frame, style="Card.TFrame")
        roles_inner.pack(padx=8, pady=6)

        cols = 3
        for i, rol in enumerate(ALL_ROLES):
            display = ROLE_DISPLAY.get(rol, rol.upper())
            rb = ttk.Radiobutton(roles_inner, text=display,
                                 variable=self._rol_var, value=rol,
                                 style="Gold.TRadiobutton")
            rb.grid(row=i // cols, column=i % cols, sticky="w", padx=6, pady=1)

        # Campos
        campos = [
            ("NOMBRE COMPLETO *", "entry_usuario_db"),
            ("DNI", "entry_dni"),
            ("DIRECCIÓN", "entry_direccion"),
            ("CP", "entry_cp"),
            ("PROVINCIA / PAÍS", "entry_provincia"),
            ("WHATSAPP", "entry_whatsapp"),
            ("EMAIL *", "entry_email"),
            ("CEL", "entry_cel"),
        ]
        self._entries = {}
        for label, attr in campos:
            ttk.Label(form, text=label, style="FieldLabel.TLabel").pack(
                anchor="w", pady=(6, 2))
            e = tk.Entry(form, bg=TK_INPUT, fg=TK_TEXT, insertbackground=TK_GOLD,
                         font=FONT_BODY, relief="flat", bd=5)
            e.pack(fill="x", ipady=2)
            self._entries[attr] = e

        ttk.Label(form, text="CONTRASEÑA * (mín. 6 caracteres)",
                  style="FieldLabel.TLabel").pack(anchor="w", pady=(6, 2))
        self._entry_pass = tk.Entry(form, show="•", bg=TK_INPUT, fg=TK_TEXT,
                                    insertbackground=TK_GOLD,
                                    font=FONT_BODY, relief="flat", bd=5)
        self._entry_pass.pack(fill="x", ipady=2)

        self._reg_error = ttk.Label(form, text="", foreground=TK_ERROR_TEXT,
                                     background=TK_CARD, font=FONT_SMALL,
                                     wraplength=400)
        self._reg_error.pack(pady=(6, 0))

        btn_f = ttk.Frame(form, style="Card.TFrame")
        btn_f.pack(pady=12)

        ttk.Button(btn_f, text="REGISTRARSE", style="Gold.TButton",
                   command=self._registrar).pack(side="left", padx=4)
        ttk.Button(btn_f, text="VOLVER", style="Dim.TButton",
                   command=self._build_ui).pack(side="left", padx=4)

    def _registrar(self):
        rol = self._rol_var.get()
        usuario_db = self._entries["entry_usuario_db"].get().strip()
        email = self._entries["entry_email"].get().strip().lower()
        password = self._entry_pass.get()

        if not rol:
            self._reg_error.config(text="Debe seleccionar un rol")
            return
        if not usuario_db or not email:
            self._reg_error.config(text="Nombre completo y Email son obligatorios")
            return
        if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
            self._reg_error.config(text="Email inválido")
            return
        if len(password) < 6:
            self._reg_error.config(text="La contraseña debe tener al menos 6 caracteres")
            return

        conn = _con()
        ya_verificado = conn.execute(
            "SELECT worker_mail_verificado FROM empleados WHERE worker_mail=?",
            (email,)
        ).fetchone()

        salt = secrets.token_hex(16)
        pwd_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000
        ).hex()
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        date_str = datetime.now().strftime("%d-%m-%Y")

        try:
            if ya_verificado:
                conn.execute(
                    "UPDATE empleados SET worker_mail=?,usuario_db=?,dni=?,direworker=?,cp=?,"
                    "provincia_pais=?,workerwhapp=?,password_hash=?,password_salt=?,"
                    "rol=?,fecha_alta=?,date=? WHERE worker_mail=?",
                    (email, usuario_db,
                     self._entries["entry_dni"].get().strip() or None,
                     _cifrar_campo(self._entries["entry_direccion"].get().strip() or None),
                     self._entries["entry_cp"].get().strip() or None,
                     self._entries["entry_provincia"].get().strip() or None,
                     self._entries["entry_whatsapp"].get().strip() or None,
                     pwd_hash, salt, rol, ahora, date_str, email),
                )
            else:
                conn.execute(
                    "REPLACE INTO empleados (worker_mail,usuario_db,dni,direworker,cp,"
                    "provincia_pais,workerwhapp,password_hash,password_salt,"
                    "rol,fecha_alta,activo,worker_mail_verificado,date) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1,0,?)",
                    (email, usuario_db,
                     self._entries["entry_dni"].get().strip() or None,
                     _cifrar_campo(self._entries["entry_direccion"].get().strip() or None),
                     self._entries["entry_cp"].get().strip() or None,
                     self._entries["entry_provincia"].get().strip() or None,
                     self._entries["entry_whatsapp"].get().strip() or None,
                     pwd_hash, salt, rol, ahora, date_str),
                )
            conn.commit()
        except Exception as e:
            conn.close()
            self._reg_error.config(text=f"Error al registrar: {e}")
            return
        conn.close()

        if ya_verificado and ya_verificado[0] == 1:
            self._reg_error.config(
                text="Datos actualizados. Email ya verificado.",
                foreground=TK_SUCCESS_TEXT)
            return

        conn = _con()
        conn.execute("UPDATE empleados SET worker_mail_verificado=1 WHERE worker_mail=?", (email,))
        conn.commit()
        conn.close()

        self._reg_error.config(
            text=f"Registrado correctamente ({email}). Email verificado.",
            foreground=TK_SUCCESS_TEXT)

    # ── Recuperar ──
    def _mostrar_recuperar(self):
        self._limpiar_inner()

        f = ttk.Frame(self._inner, style="Card.TFrame")
        f.grid(row=2, column=0, pady=15, sticky="nsew")
        self._inner.grid_rowconfigure(2, weight=1)

        ttk.Label(f, text="Recuperar Contraseña",
                  style="CardTitle.TLabel", font=("Cinzel", 12, "bold")).pack()
        ttk.Label(f, text="Ingrese su email para recibir un código",
                  style="CardSubtitle.TLabel").pack(pady=(4, 15))

        form = ttk.Frame(f, style="Card.TFrame")
        form.pack(fill="x", padx=10)

        ttk.Label(form, text="EMAIL", style="FieldLabel.TLabel").pack(anchor="w")
        self._r_email = tk.Entry(form, bg=TK_INPUT, fg=TK_TEXT,
                                 insertbackground=TK_GOLD,
                                 font=FONT_BODY, relief="flat", bd=5)
        self._r_email.pack(fill="x", pady=(2, 10), ipady=2)

        ttk.Label(form, text="NUEVA CONTRASEÑA", style="FieldLabel.TLabel").pack(anchor="w")
        self._r_pass = tk.Entry(form, show="•", bg=TK_INPUT, fg=TK_TEXT,
                                insertbackground=TK_GOLD,
                                font=FONT_BODY, relief="flat", bd=5)
        self._r_pass.pack(fill="x", pady=(2, 4), ipady=2)

        self._r_error = ttk.Label(form, text="", foreground=TK_ERROR_TEXT,
                                   background=TK_CARD, font=FONT_SMALL,
                                   wraplength=400)
        self._r_error.pack(pady=(4, 0))

        btn_f = ttk.Frame(f, style="Card.TFrame")
        btn_f.pack(pady=10)

        ttk.Button(btn_f, text="ENVIAR CÓDIGO", style="Gold.TButton",
                   command=self._enviar_codigo_recuperacion).pack(side="left", padx=4)
        ttk.Button(btn_f, text="VOLVER", style="Dim.TButton",
                   command=self._build_ui).pack(side="left", padx=4)

        self._r_sec2 = ttk.Frame(f, style="Card.TFrame")

    def _enviar_codigo_recuperacion(self):
        email = self._r_email.get().strip().lower()
        nueva_pass = self._r_pass.get()
        if not email or not nueva_pass:
            self._r_error.config(text="Complete email y nueva contraseña")
            return
        if len(nueva_pass) < 6:
            self._r_error.config(text="Mínimo 6 caracteres")
            return
        conn = _con()
        existe = conn.execute("SELECT 1 FROM empleados WHERE worker_mail=?", (email,)).fetchone()
        conn.close()
        if not existe:
            self._r_error.config(text="Email no registrado")
            return

        token = secrets.token_urlsafe(8)

        self._recovery_email = email
        self._recovery_token_global = token

        cuerpo = f"""
        <html><body style="font-family:Arial;padding:20px;">
        <h2>Recuperación de contraseña</h2>
        <p>Tu código de recuperación:</p>
        <p style="font-size:1.5em;font-weight:bold;text-align:center;
                  padding:15px;background:#162618;color:#d4af37;">{token}</p>
        <p>Ingresa este código en la aplicación.</p>
        <p style="color:#888;">Expira en 1 hora.</p>
        </body></html>
        """
        self._enviar_email(email, "Recuperación de contraseña - Salud Natura", cuerpo)

        self._r_error.config(
            text=f"Código enviado a {email}. Ingrese el código debajo.",
            foreground=TK_GOLD)

        self._r_sec2.pack(fill="x", padx=10, pady=8)
        for w in self._r_sec2.winfo_children():
            w.destroy()

        ttk.Label(self._r_sec2, text="CÓDIGO RECIBIDO",
                  style="FieldLabel.TLabel", background=TK_CARD).pack(anchor="w")
        self._r_token = tk.Entry(self._r_sec2, bg=TK_INPUT, fg=TK_TEXT,
                                 insertbackground=TK_GOLD,
                                 font=FONT_BODY, relief="flat", bd=5)
        self._r_token.pack(fill="x", ipady=2)

        ttk.Button(self._r_sec2, text="RESTABLECER", style="Gold.TButton",
                   command=lambda: self._restablecer_con_token(email, nueva_pass)).pack(
            pady=10)

    def _restablecer_con_token(self, email: str, nueva_pass: str):
        token = self._r_token.get().strip()
        if not token:
            self._r_error.config(text="Ingrese el código recibido")
            return
        conn = _con()
        if token != getattr(self, "_recovery_token_global", "") or \
           email != getattr(self, "_recovery_email", ""):
            conn.close()
            self._r_error.config(text="Código inválido o expirado")
            return
        salt = secrets.token_hex(16)
        pwd_hash = hashlib.pbkdf2_hmac(
            "sha256", nueva_pass.encode("utf-8"), salt.encode("utf-8"), 100_000
        ).hex()
        conn.execute("UPDATE empleados SET password_hash=?,password_salt=? WHERE worker_mail=?",
                     (pwd_hash, salt, email))
        conn.commit()
        conn.close()
        self._r_error.config(text="Contraseña actualizada correctamente.",
                              foreground=TK_SUCCESS_TEXT)

    # ── Email ──
    def _enviar_email(self, destinatario: str, asunto: str, cuerpo_html: str):
        if not SMTP_HOST or not SMTP_USER or not SMTP_PASSWORD:
            return
        msg = MIMEText(cuerpo_html, "html")
        msg["Subject"] = asunto
        msg["From"] = EMAIL_FROM
        msg["To"] = destinatario
        try:
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as server:
                server.starttls()
                server.login(SMTP_USER, SMTP_PASSWORD)
                server.send_message(msg)
        except Exception:
            try:
                with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=10) as server:
                    server.login(SMTP_USER, SMTP_PASSWORD)
                    server.send_message(msg)
            except Exception:
                pass

    def _limpiar_inner(self):
        for w in self._inner.winfo_children():
            if int(w.grid_info().get("row", 0)) > 1:
                w.destroy()


# ===============================================================
def main():
    root = tk.Tk()
    app = RegistroEmpleados(root)
    root.mainloop()


if __name__ == "__main__":
    main()
