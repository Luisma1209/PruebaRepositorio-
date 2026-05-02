"""
ARIS - Handlers del Bot de Telegram
Toda la logica de procesamiento de mensajes, fotos y comandos.
"""

import os
import logging
import asyncio
from pathlib import Path
from datetime import datetime

from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    ContextTypes, filters
)
from telegram.constants import ParseMode, ChatAction

from config import (
    TELEGRAM_TOKEN, IMAGES_DIR, FREE_PLAN_DAILY_LIMIT,
    MAX_CONVERSATION_HISTORY, ANTHROPIC_API_KEY, GOOGLE_API_KEY, LLM_PROVIDER
)
from bot.messages import (
    MSG_BIENVENIDA, MSG_ANALIZANDO, MSG_SIN_PLANTA,
    MSG_ERROR_IMAGEN, MSG_LIMITE_ALCANZADO, MSG_AYUDA_FOTO,
    MSG_PLAGAS_LISTA, MSG_SIN_LLM, msg_resultado_con_nota_simulacion
)
from db.models import (
    SessionLocal, get_o_crear_usuario, resetear_contador_diario_si_necesario,
    puede_diagnosticar, agregar_mensaje_conversacion,
    obtener_historial_conversacion, guardar_diagnostico
)
from db.knowledge import (
    construir_respuesta_diagnostico, obtener_alternativas_tratamiento
)
from ai.analyzer import get_analizador
from ai.chat import responder_pregunta

logger = logging.getLogger(__name__)

# Directorio de imagenes
Path(IMAGES_DIR).mkdir(parents=True, exist_ok=True)

# Cache en memoria del ultimo diagnostico por usuario
# Formato: {telegram_id: resultado_dict}
_ultimo_diagnostico: dict = {}


# ─────────────────────────────────────────────────────────
# COMANDOS
# ─────────────────────────────────────────────────────────

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /start — Bienvenida y registro del usuario"""
    user = update.effective_user
    db = SessionLocal()
    try:
        get_o_crear_usuario(
            db,
            telegram_id=str(user.id),
            nombre=user.full_name,
            username=user.username
        )
    finally:
        db.close()

    await update.message.reply_text(
        MSG_BIENVENIDA,
        parse_mode=ParseMode.MARKDOWN
    )


async def cmd_ayuda(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /ayuda"""
    await update.message.reply_text(
        MSG_BIENVENIDA,
        parse_mode=ParseMode.MARKDOWN
    )


async def cmd_analizar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /analizar — Instrucciones de foto"""
    await update.message.reply_text(
        MSG_AYUDA_FOTO,
        parse_mode=ParseMode.MARKDOWN
    )


async def cmd_plagas(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /plagas — Lista de plagas detectables"""
    await update.message.reply_text(
        MSG_PLAGAS_LISTA,
        parse_mode=ParseMode.MARKDOWN
    )


async def cmd_alternativas(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /alternativas — Otros tratamientos para la ultima plaga detectada"""
    user_id = str(update.effective_user.id)
    ultimo = _ultimo_diagnostico.get(user_id)

    if not ultimo or not ultimo.get("plaga_clave"):
        await update.message.reply_text(
            "Primero enviame una foto de tu planta para analizarla. "
            "Despues podre mostrarte alternativas de tratamiento."
        )
        return

    texto = obtener_alternativas_tratamiento(ultimo["plaga_clave"])
    await update.message.reply_text(texto, parse_mode=ParseMode.MARKDOWN)


# ─────────────────────────────────────────────────────────
# HANDLER DE FOTO (el mas importante)
# ─────────────────────────────────────────────────────────

async def handle_foto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Flujo principal: agricultor envia foto -> ARIS analiza y responde.

    Pasos:
    1. Verificar limite diario del usuario
    2. Descargar la imagen de Telegram
    3. Analizar con YOLOv8
    4. Construir respuesta con base de conocimientos
    5. Enviar respuesta al agricultor
    6. Guardar diagnostico en BD
    """
    user = update.effective_user
    telegram_id = str(user.id)

    db = SessionLocal()
    try:
        # 1. Obtener / crear usuario y verificar limite
        usuario = get_o_crear_usuario(
            db, telegram_id=telegram_id,
            nombre=user.full_name, username=user.username
        )
        usuario = resetear_contador_diario_si_necesario(db, usuario)

        if not puede_diagnosticar(usuario, FREE_PLAN_DAILY_LIMIT):
            await update.message.reply_text(
                MSG_LIMITE_ALCANZADO,
                parse_mode=ParseMode.MARKDOWN
            )
            return

        # 2. Confirmar recepcion y mostrar "escribiendo..."
        await update.message.reply_text(MSG_ANALIZANDO)
        await context.bot.send_chat_action(
            chat_id=update.effective_chat.id,
            action=ChatAction.TYPING
        )

        # 3. Descargar la imagen
        photo = update.message.photo[-1]  # La de mayor resolucion
        file = await context.bot.get_file(photo.file_id)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{IMAGES_DIR}/{telegram_id}_{timestamp}.jpg"
        await file.download_to_drive(filename)

        # 4. Analizar con IA de vision
        analizador = get_analizador()
        resultado = analizador.analizar(filename)

        if resultado.get("estado_salud") == "error":
            await update.message.reply_text(
                MSG_ERROR_IMAGEN,
                parse_mode=ParseMode.MARKDOWN
            )
            return

        # Verificar si la imagen tiene algo procesable
        if resultado.get("confianza", 0) < 0.15:
            await update.message.reply_text(
                MSG_SIN_PLANTA,
                parse_mode=ParseMode.MARKDOWN
            )
            return

        # 5. Construir respuesta con base de conocimientos
        plaga_clave = resultado.get("plaga_clave")
        estado_salud = resultado.get("estado_salud", "sana")
        confianza = resultado.get("confianza", 0.0)

        respuesta = construir_respuesta_diagnostico(
            plaga_clave=plaga_clave,
            estado_salud=estado_salud,
            confianza=confianza
        )

        # Agregar nota si estamos en modo simulacion/fallback
        if resultado.get("modo") in ("simulacion", "fallback") or resultado.get("nota_simulacion"):
            respuesta = msg_resultado_con_nota_simulacion(respuesta)

        # 6. Enviar respuesta al agricultor
        await update.message.reply_text(
            respuesta,
            parse_mode=ParseMode.MARKDOWN
        )

        # 7. Guardar en memoria para contexto futuro y en BD
        _ultimo_diagnostico[telegram_id] = resultado

        usuario.diagnosticos_hoy += 1
        db.commit()

        guardar_diagnostico(
            db,
            telegram_id=telegram_id,
            usuario_id=usuario.id,
            imagen_path=filename,
            imagen_telegram_id=photo.file_id,
            estado_salud=estado_salud,
            plaga_detectada=plaga_clave or "ninguna",
            plaga_nombre_comun=resultado.get("plaga_nombre"),
            confianza=confianza,
            nivel_urgencia=resultado.get("nivel_urgencia"),
            respuesta_enviada=respuesta,
            tiempo_procesamiento_ms=resultado.get("tiempo_ms"),
            modelo_version=resultado.get("modo")
        )

        logger.info(
            f"Diagnostico: usuario={telegram_id} plaga={plaga_clave} "
            f"confianza={confianza:.2f} tiempo={resultado.get('tiempo_ms')}ms"
        )

    except Exception as e:
        logger.error(f"Error en handle_foto para usuario {telegram_id}: {e}", exc_info=True)
        await update.message.reply_text(
            "Ocurrio un error procesando tu foto. Por favor intenta de nuevo en unos segundos.",
        )
    finally:
        db.close()


# ─────────────────────────────────────────────────────────
# HANDLER DE TEXTO (preguntas libres)
# ─────────────────────────────────────────────────────────

async def handle_texto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    El agricultor escribe una pregunta en texto libre.
    Se responde via LLM con contexto del ultimo diagnostico.
    """
    user = update.effective_user
    telegram_id = str(user.id)
    texto = update.message.text.strip()

    if not texto:
        return

    # Verificar si pide alternativas de tratamiento
    if "alternativa" in texto.lower() or texto.lower() == "alternativas":
        await cmd_alternativas(update, context)
        return

    # Verificar si hay LLM configurado
    tiene_llm = (LLM_PROVIDER == "anthropic" and ANTHROPIC_API_KEY) or \
                (LLM_PROVIDER == "google" and GOOGLE_API_KEY)

    if not tiene_llm:
        # Intentar con respuestas locales de todas formas
        pass

    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id,
        action=ChatAction.TYPING
    )

    db = SessionLocal()
    try:
        usuario = get_o_crear_usuario(db, telegram_id=telegram_id, nombre=user.full_name)

        # Obtener historial para contexto
        historial = obtener_historial_conversacion(db, telegram_id, MAX_CONVERSATION_HISTORY)
        ultimo = _ultimo_diagnostico.get(telegram_id)

        # Generar respuesta
        respuesta = await responder_pregunta(
            pregunta=texto,
            historial=historial,
            ultimo_diagnostico=ultimo
        )

        # Guardar en historial
        agregar_mensaje_conversacion(
            db, telegram_id=telegram_id, usuario_id=usuario.id,
            rol="user", contenido=texto, max_historial=MAX_CONVERSATION_HISTORY
        )
        agregar_mensaje_conversacion(
            db, telegram_id=telegram_id, usuario_id=usuario.id,
            rol="assistant", contenido=respuesta, max_historial=MAX_CONVERSATION_HISTORY
        )

        await update.message.reply_text(respuesta, parse_mode=ParseMode.MARKDOWN)

    except Exception as e:
        logger.error(f"Error en handle_texto para usuario {telegram_id}: {e}", exc_info=True)
        await update.message.reply_text(
            "Tuve un problema respondiendo tu pregunta. Intentalo de nuevo en un momento."
        )
    finally:
        db.close()


# ─────────────────────────────────────────────────────────
# HANDLER DE DOCUMENTOS (fotos enviadas como archivo)
# ─────────────────────────────────────────────────────────

async def handle_documento(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cuando el agricultor envia la foto como archivo adjunto (no como imagen comprimida)"""
    doc = update.message.document
    if doc and doc.mime_type in ("image/jpeg", "image/png", "image/webp"):
        # Simular que es una foto normal redirigiendo al handler de fotos
        # Descargamos el documento y lo procesamos igual
        user = update.effective_user
        telegram_id = str(user.id)

        file = await context.bot.get_file(doc.file_id)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{IMAGES_DIR}/{telegram_id}_{timestamp}_doc.jpg"
        await file.download_to_drive(filename)

        await update.message.reply_text(MSG_ANALIZANDO)

        analizador = get_analizador()
        resultado = analizador.analizar(filename)

        plaga_clave = resultado.get("plaga_clave")
        estado_salud = resultado.get("estado_salud", "sana")
        confianza = resultado.get("confianza", 0.0)

        respuesta = construir_respuesta_diagnostico(
            plaga_clave=plaga_clave,
            estado_salud=estado_salud,
            confianza=confianza
        )
        if resultado.get("modo") in ("simulacion", "fallback"):
            respuesta = msg_resultado_con_nota_simulacion(respuesta)

        _ultimo_diagnostico[telegram_id] = resultado
        await update.message.reply_text(respuesta, parse_mode=ParseMode.MARKDOWN)
    else:
        await update.message.reply_text(
            "Solo puedo analizar imagenes (JPG, PNG). "
            "Enviame una foto de tu planta directamente desde la camara de tu telefono."
        )


# ─────────────────────────────────────────────────────────
# CONSTRUIR LA APLICACION DE TELEGRAM
# ─────────────────────────────────────────────────────────

def crear_aplicacion() -> Application:
    """Crea y configura la aplicacion de Telegram con todos los handlers"""
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    # Comandos
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("ayuda", cmd_ayuda))
    app.add_handler(CommandHandler("help", cmd_ayuda))
    app.add_handler(CommandHandler("analizar", cmd_analizar))
    app.add_handler(CommandHandler("plagas", cmd_plagas))
    app.add_handler(CommandHandler("alternativas", cmd_alternativas))

    # Fotos e imagenes
    app.add_handler(MessageHandler(filters.PHOTO, handle_foto))
    app.add_handler(MessageHandler(filters.Document.IMAGE, handle_documento))

    # Texto libre (lo ultimo, para no interceptar comandos)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_texto))

    logger.info("✅ Handlers del bot configurados.")
    return app
