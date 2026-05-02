"""
ARIS - Agri-Risk Intelligent System
Punto de entrada principal: FastAPI + Telegram Bot via Webhook

Modos de ejecucion:
  Desarrollo:  python main.py --mode polling
  Produccion:  python main.py --mode webhook (requiere WEBHOOK_URL en .env)
"""

import sys
import asyncio
import logging
import argparse
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from telegram import Update

from config import (
    HOST, PORT, DEBUG, TELEGRAM_TOKEN, WEBHOOK_URL, WEBHOOK_PATH
)
from bot.handlers import crear_aplicacion
from db.models import crear_tablas

# ─────────────────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.DEBUG if DEBUG else logging.INFO,
    handlers=[
        logging.StreamHandler(sys.stdout),
    ]
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────
# Validaciones al arranque
# ─────────────────────────────────────────────────────────
def validar_configuracion():
    errores = []
    if not TELEGRAM_TOKEN:
        errores.append("TELEGRAM_TOKEN no configurado en .env")
    if errores:
        logger.error("❌ Errores de configuracion:")
        for e in errores:
            logger.error(f"   • {e}")
        logger.error("   Revisa el archivo .env (copia .env.example y llena los valores)")
        sys.exit(1)


# ─────────────────────────────────────────────────────────
# Instancia global del bot
# ─────────────────────────────────────────────────────────
telegram_app = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Inicializa el bot y la BD al arrancar el servidor"""
    global telegram_app

    logger.info("🌱 Iniciando ARIS...")
    validar_configuracion()

    # Crear tablas de BD
    crear_tablas()
    logger.info("✅ Base de datos lista.")

    # Inicializar bot de Telegram
    telegram_app = crear_aplicacion()
    await telegram_app.initialize()
    await telegram_app.start()

    # En modo webhook: registrar la URL en Telegram
    if WEBHOOK_URL:
        webhook_full = f"{WEBHOOK_URL.rstrip('/')}{WEBHOOK_PATH}"
        await telegram_app.bot.set_webhook(
            url=webhook_full,
            drop_pending_updates=True
        )
        logger.info(f"✅ Webhook registrado en: {webhook_full}")
    else:
        logger.info("⚠️  WEBHOOK_URL no configurado. Usa modo polling para desarrollo.")

    logger.info("🚀 ARIS listo para recibir mensajes.")
    yield

    # Cleanup al cerrar
    logger.info("🛑 Cerrando ARIS...")
    await telegram_app.stop()
    await telegram_app.shutdown()


# ─────────────────────────────────────────────────────────
# Aplicacion FastAPI
# ─────────────────────────────────────────────────────────
app = FastAPI(
    title="ARIS - Agri-Risk Intelligent System",
    description="Sistema inteligente de deteccion de plagas via Bot de Telegram",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Health check"""
    return {
        "sistema": "ARIS - Agri-Risk Intelligent System",
        "estado": "activo",
        "version": "1.0.0",
        "region": "Cuenca del Papaloapan"
    }


@app.get("/health")
async def health():
    """Health check para Cloud Run"""
    return {"status": "ok"}


@app.post(WEBHOOK_PATH)
async def webhook(request: Request):
    """
    Endpoint del webhook de Telegram.
    Telegram envia aqui cada mensaje que recibe el bot.
    """
    if not telegram_app:
        raise HTTPException(status_code=503, detail="Bot no inicializado")

    try:
        data = await request.json()
        update = Update.de_json(data, telegram_app.bot)
        await telegram_app.process_update(update)
        return Response(status_code=200)
    except Exception as e:
        logger.error(f"Error procesando webhook: {e}", exc_info=True)
        # Devolvemos 200 de todas formas para que Telegram no reintente
        return Response(status_code=200)


@app.get("/stats")
async def stats():
    """Estadisticas basicas del sistema"""
    from db.models import SessionLocal, Diagnostico, Usuario
    db = SessionLocal()
    try:
        total_usuarios = db.query(Usuario).count()
        total_diagnosticos = db.query(Diagnostico).count()
        return {
            "usuarios_registrados": total_usuarios,
            "diagnosticos_realizados": total_diagnosticos,
        }
    finally:
        db.close()


# ─────────────────────────────────────────────────────────
# Modo Polling (solo para desarrollo local)
# ─────────────────────────────────────────────────────────
def modo_polling():
    """
    Modo polling: el bot va a buscar mensajes activamente.
    No requiere WEBHOOK_URL ni servidor publico.
    Usar solo para desarrollo y pruebas locales.

    NOTA: run_polling() de python-telegram-bot v20+ maneja su propio
    event loop internamente. No debe envolverse en asyncio.run().
    """
    logger.info("🔄 Iniciando en MODO POLLING (desarrollo)...")
    validar_configuracion()
    crear_tablas()

    telegram_app = crear_aplicacion()

    # run_polling bloquea hasta Ctrl+C y maneja el loop por si solo
    telegram_app.run_polling(
        drop_pending_updates=True,
        allowed_updates=Update.ALL_TYPES
    )


# ─────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ARIS Bot")
    parser.add_argument(
        "--mode",
        choices=["polling", "webhook"],
        default="polling",
        help="polling=desarrollo local, webhook=produccion en servidor"
    )
    args = parser.parse_args()

    if args.mode == "polling":
        # Desarrollo local: polling directo (sin asyncio.run)
        modo_polling()
    else:
        # Produccion: servidor FastAPI con webhook
        uvicorn.run(
            "main:app",
            host=HOST,
            port=PORT,
            reload=DEBUG,
            log_level="debug" if DEBUG else "info"
        )