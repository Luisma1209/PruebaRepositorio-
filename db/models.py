"""
ARIS - Modelos de base de datos
SQLAlchemy ORM compatible con SQLite (dev) y PostgreSQL (produccion via Supabase)
"""

from sqlalchemy import (
    create_engine, Column, Integer, String, Float, DateTime,
    Text, Boolean, ForeignKey
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from datetime import datetime
from config import DATABASE_URL

# ─────────────────────────────────────────────────────────
# Conexion
# ─────────────────────────────────────────────────────────
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ─────────────────────────────────────────────────────────
# Modelos
# ─────────────────────────────────────────────────────────

class Usuario(Base):
    """Un agricultor que usa el bot de Telegram"""
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, index=True)
    telegram_id = Column(String, unique=True, index=True, nullable=False)
    nombre = Column(String, nullable=True)
    username = Column(String, nullable=True)
    cultivo_principal = Column(String, nullable=True)     # limon / cana / pina
    municipio = Column(String, nullable=True)
    plan = Column(String, default="gratuito")             # gratuito / productor / institucional
    diagnosticos_hoy = Column(Integer, default=0)
    fecha_ultimo_reset = Column(DateTime, default=datetime.utcnow)
    activo = Column(Boolean, default=True)
    creado_en = Column(DateTime, default=datetime.utcnow)

    diagnosticos = relationship("Diagnostico", back_populates="usuario")
    conversaciones = relationship("MensajeConversacion", back_populates="usuario")


class Diagnostico(Base):
    """Resultado de analizar una foto de planta"""
    __tablename__ = "diagnosticos"

    id = Column(Integer, primary_key=True, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    telegram_id = Column(String, nullable=False)

    # Imagen
    imagen_path = Column(String, nullable=True)
    imagen_telegram_id = Column(String, nullable=True)

    # Resultado de la IA de vision
    estado_salud = Column(String, nullable=True)          # sana / deficiencia / estres / enferma
    plaga_detectada = Column(String, nullable=True)       # nombre de la plaga o "ninguna"
    plaga_nombre_comun = Column(String, nullable=True)
    confianza = Column(Float, nullable=True)              # 0.0 - 1.0
    nivel_urgencia = Column(String, nullable=True)        # ALTA / MEDIA / BAJA
    cultivo_detectado = Column(String, nullable=True)

    # Texto de respuesta enviado al agricultor
    respuesta_enviada = Column(Text, nullable=True)

    # Metadata
    tiempo_procesamiento_ms = Column(Integer, nullable=True)
    modelo_version = Column(String, nullable=True)
    creado_en = Column(DateTime, default=datetime.utcnow)

    usuario = relationship("Usuario", back_populates="diagnosticos")


class MensajeConversacion(Base):
    """Historial de conversacion de un usuario para contexto del LLM"""
    __tablename__ = "conversaciones"

    id = Column(Integer, primary_key=True, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    telegram_id = Column(String, nullable=False)
    rol = Column(String, nullable=False)        # "user" o "assistant"
    contenido = Column(Text, nullable=False)
    creado_en = Column(DateTime, default=datetime.utcnow)

    usuario = relationship("Usuario", back_populates="conversaciones")


class PlantaEnfermedadCatalogo(Base):
    """Catalogo de enfermedades para consultas rapidas"""
    __tablename__ = "catalogo_enfermedades"

    id = Column(Integer, primary_key=True, index=True)
    clave = Column(String, unique=True, index=True)    # "pugon", "roya", etc.
    nombre_comun = Column(String, nullable=False)
    nombre_cientifico = Column(String, nullable=True)
    cultivos_afectados = Column(String, nullable=True)  # JSON string
    nivel_urgencia = Column(String, nullable=True)
    tratamiento_resumen = Column(Text, nullable=True)   # Texto breve para respuesta rapida
    activo = Column(Boolean, default=True)


# ─────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────

def get_db():
    """Dependency injection para FastAPI"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def crear_tablas():
    """Crear todas las tablas si no existen"""
    Base.metadata.create_all(bind=engine)
    print("✅ Tablas creadas correctamente.")


def get_o_crear_usuario(db, telegram_id: str, nombre: str = None, username: str = None):
    """Obtener usuario o crearlo si es nuevo"""
    usuario = db.query(Usuario).filter(Usuario.telegram_id == str(telegram_id)).first()
    if not usuario:
        usuario = Usuario(
            telegram_id=str(telegram_id),
            nombre=nombre,
            username=username,
        )
        db.add(usuario)
        db.commit()
        db.refresh(usuario)
    return usuario


def resetear_contador_diario_si_necesario(db, usuario: Usuario):
    """Resetea el contador de diagnosticos si es un dia nuevo"""
    hoy = datetime.utcnow().date()
    ultimo_reset = usuario.fecha_ultimo_reset.date() if usuario.fecha_ultimo_reset else None
    if ultimo_reset != hoy:
        usuario.diagnosticos_hoy = 0
        usuario.fecha_ultimo_reset = datetime.utcnow()
        db.commit()
        db.refresh(usuario)
    return usuario


def puede_diagnosticar(usuario: Usuario, limite_diario: int) -> bool:
    """Verificar si el usuario puede hacer otro diagnostico hoy"""
    if usuario.plan != "gratuito":
        return True  # Planes de pago no tienen limite
    return usuario.diagnosticos_hoy < limite_diario


def agregar_mensaje_conversacion(db, telegram_id: str, usuario_id: int, rol: str, contenido: str, max_historial: int = 10):
    """Guardar mensaje en el historial de conversacion"""
    msg = MensajeConversacion(
        usuario_id=usuario_id,
        telegram_id=str(telegram_id),
        rol=rol,
        contenido=contenido
    )
    db.add(msg)
    db.commit()

    # Mantener solo los ultimos N mensajes por usuario
    mensajes = db.query(MensajeConversacion)\
        .filter(MensajeConversacion.telegram_id == str(telegram_id))\
        .order_by(MensajeConversacion.creado_en.desc())\
        .all()

    if len(mensajes) > max_historial:
        for m in mensajes[max_historial:]:
            db.delete(m)
        db.commit()


def obtener_historial_conversacion(db, telegram_id: str, max_mensajes: int = 8) -> list:
    """Obtener historial reciente para el contexto del LLM"""
    mensajes = db.query(MensajeConversacion)\
        .filter(MensajeConversacion.telegram_id == str(telegram_id))\
        .order_by(MensajeConversacion.creado_en.asc())\
        .limit(max_mensajes)\
        .all()
    return [{"role": m.rol, "content": m.contenido} for m in mensajes]


def guardar_diagnostico(db, telegram_id: str, usuario_id: int, **kwargs) -> Diagnostico:
    """Guardar resultado de un diagnostico"""
    d = Diagnostico(
        telegram_id=str(telegram_id),
        usuario_id=usuario_id,
        **kwargs
    )
    db.add(d)
    db.commit()
    db.refresh(d)
    return d
