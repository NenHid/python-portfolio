import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, func
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nombre_completo = Column(String(200), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    whatsapp = Column(String(50), nullable=True)
    ubicacion = Column(String(255), nullable=True)
    email_verificado = Column(Boolean, default=False, nullable=False)
    activo = Column(Boolean, default=True, nullable=False)
    fecha_alta = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    fecha_baja = Column(DateTime(timezone=True), nullable=True)
    # Roles y permisos
    rol = Column(String(20), default="socio", nullable=False)
    # Nuevos campos de clientes
    provincia_pais = Column(String(255), nullable=True)
    apellido = Column(String(200), nullable=True)
    admincoment = Column(Text, nullable=True)
    direcenvio = Column(Text, nullable=True)
    dni = Column(String(20), nullable=True)
    cp = Column(String(10), nullable=True)
    clientprefer = Column(Text, nullable=True)
    clientcoment = Column(Text, nullable=True)
    date = Column(String(10), nullable=True)
    # Campos estándar de tracking
    usuario_db = Column(String(200), nullable=True)
    worker_mail = Column(String(50), nullable=True)
    workerwhapp = Column(String(50), nullable=True)
    origen_db = Column(String(50), nullable=True)
    fecha = Column(String(20), nullable=True)
    fuente = Column(String(20), nullable=True)
