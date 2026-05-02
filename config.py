"""
ARIS - Agri-Risk Intelligent System
Configuracion central del proyecto
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ─────────────────────────────────────────────────────────
# TELEGRAM
# ─────────────────────────────────────────────────────────
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
# URL publica donde corre el servidor (para el webhook)
# Ejemplo: https://tu-servicio.a.run.app
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")
WEBHOOK_PATH = "/webhook"

# ─────────────────────────────────────────────────────────
# IA - MODELO DE VISION (YOLOv8)
# ─────────────────────────────────────────────────────────
# Ruta al modelo entrenado. Usa "yolov8n.pt" para desarrollo
# (modelo base de Ultralytics) hasta que tengas tu modelo propio.
MODEL_PATH = os.getenv("MODEL_PATH", "models/aris_plant_model.pt")
MODEL_FALLBACK = "yolov8n.pt"          # Fallback si no existe el modelo propio
CONFIDENCE_THRESHOLD = 0.45            # Confianza minima para reportar deteccion (45%)
IMAGE_SIZE = 640                        # Tamano de entrada del modelo (px)

# ─────────────────────────────────────────────────────────
# IA - MODULO CONVERSACIONAL (LLM)
# ─────────────────────────────────────────────────────────
# Proveedor: "anthropic" o "google"
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "anthropic")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
LLM_MODEL_ANTHROPIC = "claude-haiku-4-5-20251001"   # Modelo economico para prototipo
LLM_MODEL_GOOGLE = "gemini-1.5-flash"
LLM_MAX_TOKENS = 600
LLM_TEMPERATURE = 0.3

# ─────────────────────────────────────────────────────────
# BASE DE DATOS
# ─────────────────────────────────────────────────────────
# SQLite para desarrollo local, PostgreSQL para produccion
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./aris_local.db"
)
# Supabase (produccion): postgresql://user:password@host:5432/aris

# ─────────────────────────────────────────────────────────
# ALMACENAMIENTO DE IMAGENES
# ─────────────────────────────────────────────────────────
IMAGES_DIR = os.getenv("IMAGES_DIR", "uploads")
MAX_IMAGE_SIZE_MB = 10
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

# ─────────────────────────────────────────────────────────
# SERVIDOR FASTAPI
# ─────────────────────────────────────────────────────────
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8080"))
DEBUG = os.getenv("DEBUG", "false").lower() == "true"

# ─────────────────────────────────────────────────────────
# LIMITES DEL SISTEMA (plan gratuito)
# ─────────────────────────────────────────────────────────
FREE_PLAN_DAILY_LIMIT = 10     # Diagnosticos por dia en plan gratuito
MAX_CONVERSATION_HISTORY = 10  # Mensajes guardados en memoria por usuario

# ─────────────────────────────────────────────────────────
# MENSAJES DEL BOT (textos reutilizables)
# ─────────────────────────────────────────────────────────
BOT_NAME = "ARIS"
BOT_DESCRIPTION = "Agri-Risk Intelligent System"
REGION = "Cuenca del Papaloapan"
SUPPORTED_CROPS = ["limon", "cana de azucar", "pina", "cafe"]
