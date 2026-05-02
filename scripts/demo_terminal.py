"""
ARIS - Demo interactivo en terminal
Simula el comportamiento del bot sin necesidad de Telegram.
Util para probar el sistema rapidamente antes de conectar el bot.

Uso:
    python scripts/demo_terminal.py
"""

import sys
import os
import asyncio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Colores ANSI para la terminal
VERDE   = "\033[92m"
AZUL    = "\033[94m"
AMARILLO = "\033[93m"
GRIS    = "\033[90m"
RESET   = "\033[0m"
NEGRITA = "\033[1m"

def print_bot(texto):
    """Simula mensaje del bot"""
    print(f"\n{VERDE}{NEGRITA}🤖 ARIS:{RESET}")
    # Limpiar markdown para terminal
    texto_limpio = texto.replace("*", "").replace("_", "")
    for linea in texto_limpio.split("\n"):
        print(f"  {linea}")

def print_user(texto):
    """Simula mensaje del usuario"""
    print(f"\n{AZUL}{NEGRITA}👨‍🌾 Tú:{RESET} {texto}")

def print_sistema(texto):
    """Mensaje del sistema"""
    print(f"\n{GRIS}  [{texto}]{RESET}")

async def demo():
    os.makedirs("uploads", exist_ok=True)

    # Importar módulos
    from db.models import crear_tablas, SessionLocal, get_o_crear_usuario
    from db.knowledge import construir_respuesta_diagnostico, obtener_alternativas_tratamiento
    from ai.analyzer import AnalizadorPlantas
    from ai.chat import responder_pregunta
    from bot.messages import MSG_BIENVENIDA, MSG_ANALIZANDO, MSG_PLAGAS_LISTA

    # Inicializar BD
    os.environ.setdefault("DATABASE_URL", "sqlite:///./aris_demo.db")
    crear_tablas()

    print("\n" + "=" * 60)
    print(f"{NEGRITA}  ARIS — Demo interactivo de terminal{RESET}")
    print(f"  Simula el bot de Telegram en tu consola")
    print("=" * 60)
    print(f"{GRIS}  (Ctrl+C para salir){RESET}")

    # --- INICIO: /start ---
    print_sistema("Usuario escribe /start")
    print_bot(MSG_BIENVENIDA)

    await asyncio.sleep(0.5)

    # --- DEMO 1: Análisis de foto ---
    print("\n" + "-" * 60)
    print(f"{AMARILLO}{NEGRITA}DEMO 1: Diagnóstico por fotografía{RESET}")
    print("-" * 60)
    print_sistema("Usuario envía una foto de planta de limón con manchas")
    print_bot(MSG_ANALIZANDO)

    # Crear imagen de prueba con manchas amarillas (simula roya/pugón)
    img_path = "/tmp/demo_limon.jpg"
    try:
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (640, 480), (34, 100, 34))
        draw = ImageDraw.Draw(img)
        # Manchas amarillas = posible roya
        for i in range(15):
            x, y = 50 + i * 38, 60 + (i % 5) * 80
            draw.ellipse([x, y, x+35, y+35], fill=(220, 200, 20))
        # Pequeños puntos (simula colonias de pugón)
        for i in range(30):
            x, y = 30 + (i * 19) % 580, 30 + (i * 13) % 420
            draw.ellipse([x, y, x+6, y+6], fill=(80, 60, 20))
        img.save(img_path)
        print_sistema(f"Imagen de prueba creada: {img_path}")
    except ImportError:
        # Sin Pillow, usar análisis de simulación básico
        with open(img_path, "wb") as f:
            f.write(b"\xff\xd8\xff")  # Header JPEG mínimo
        print_sistema("Imagen de prueba básica creada (sin Pillow)")

    analizador = AnalizadorPlantas(
        model_path="/tmp/modelo_inexistente.pt",
        fallback_path="/tmp/fallback_inexistente.pt",
        confidence=0.45
    )

    resultado = analizador.analizar(img_path)
    plaga     = resultado.get("plaga_clave")
    salud     = resultado.get("estado_salud", "sana")
    confianza = resultado.get("confianza", 0.0)

    respuesta_diagnostico = construir_respuesta_diagnostico(
        plaga_clave=plaga,
        estado_salud=salud,
        confianza=confianza,
        cultivo="limon"
    )

    print_bot(respuesta_diagnostico)
    print_sistema(f"Tiempo de procesamiento: {resultado.get('tiempo_ms', 0)} ms | Modo: {resultado.get('modo', '?')}")

    await asyncio.sleep(0.5)

    # --- DEMO 2: Pregunta libre ---
    print("\n" + "-" * 60)
    print(f"{AMARILLO}{NEGRITA}DEMO 2: Preguntas libres en lenguaje natural{RESET}")
    print("-" * 60)

    preguntas = [
        "El pugon puede afectar tambien mi cana de azucar?",
        "cuanto tiempo tarda en controlarse con el jabon potasico?",
        "que pesticida me recomiendas si no funciona lo organico?",
    ]

    historial = []
    for pregunta in preguntas:
        print_user(pregunta)
        print_sistema("ARIS procesando...")

        respuesta = await responder_pregunta(
            pregunta=pregunta,
            historial=historial,
            ultimo_diagnostico=resultado
        )
        print_bot(respuesta)

        historial.append({"role": "user", "content": pregunta})
        historial.append({"role": "assistant", "content": respuesta})

        await asyncio.sleep(0.3)

    # --- DEMO 3: Alternativas de tratamiento ---
    print("\n" + "-" * 60)
    print(f"{AMARILLO}{NEGRITA}DEMO 3: Alternativas de tratamiento{RESET}")
    print("-" * 60)

    if plaga:
        print_user("alternativas")
        alternativas = obtener_alternativas_tratamiento(plaga)
        print_bot(alternativas)

    # --- DEMO 4: Planta sana ---
    print("\n" + "-" * 60)
    print(f"{AMARILLO}{NEGRITA}DEMO 4: Planta sana (sin plaga){RESET}")
    print("-" * 60)

    respuesta_sana = construir_respuesta_diagnostico(
        plaga_clave=None,
        estado_salud="sana",
        confianza=0.88,
        cultivo="pina"
    )
    print_sistema("Usuario envía foto de planta de piña saludable")
    print_bot(respuesta_sana)

    # --- Resumen ---
    print("\n" + "=" * 60)
    print(f"{VERDE}{NEGRITA}  Demo completada con éxito.{RESET}")
    print("=" * 60)
    print()
    print("Para conectar el bot real de Telegram:")
    print(f"  {AZUL}1. Consigue tu token en @BotFather{RESET}")
    print(f"  {AZUL}2. Pon TELEGRAM_TOKEN=tu_token en .env{RESET}")
    print(f"  {AZUL}3. python main.py --mode polling{RESET}")
    print()


# --- Modo interactivo (si el usuario quiere escribir sus propias preguntas) ---
async def modo_interactivo():
    from ai.chat import responder_pregunta

    print("\n" + "=" * 60)
    print(f"{NEGRITA}  ARIS — Modo interactivo{RESET}")
    print(f"  Escribe tus preguntas agrícolas (escribe 'salir' para terminar)")
    print("=" * 60)

    historial = []
    while True:
        try:
            print(f"\n{AZUL}{NEGRITA}👨‍🌾 Tú:{RESET} ", end="")
            pregunta = input().strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not pregunta:
            continue
        if pregunta.lower() in ("salir", "exit", "quit"):
            break

        respuesta = await responder_pregunta(
            pregunta=pregunta,
            historial=historial,
            ultimo_diagnostico=None
        )
        print_bot(respuesta)

        historial.append({"role": "user", "content": pregunta})
        historial.append({"role": "assistant", "content": respuesta})

    print(f"\n{GRIS}Sesión terminada.{RESET}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Demo ARIS en terminal")
    parser.add_argument("--interactivo", action="store_true",
                        help="Modo interactivo: escribe tus propias preguntas")
    args = parser.parse_args()

    if args.interactivo:
        asyncio.run(modo_interactivo())
    else:
        asyncio.run(demo())
