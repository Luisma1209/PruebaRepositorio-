"""
ARIS - Tests basicos del sistema
Prueba todos los componentes sin necesidad de Telegram ni GPU.

Uso:
    python tests/test_sistema.py
"""

import sys
import os
import json
import asyncio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# ─────────────────────────────────────────────────────────────────
# TEST 1: Base de conocimientos
# ─────────────────────────────────────────────────────────────────
def test_knowledge_base():
    print("\n📚 TEST 1: Base de conocimientos")
    print("-" * 40)

    from db.knowledge import obtener_plaga, listar_plagas, construir_respuesta_diagnostico

    plagas = listar_plagas()
    print(f"✅ Plagas en el catalogo: {', '.join(plagas)}")

    # Probar con pugon
    pugon = obtener_plaga("pugon")
    assert pugon is not None, "No se encontro informacion del pugon"
    assert "tratamientos_organicos" in pugon, "Falta tratamientos en pugon"
    print(f"✅ Plaga 'pugon' cargada: {pugon['nombre_comun']} ({pugon['nombre_cientifico']})")

    # Probar construccion de respuesta
    respuesta = construir_respuesta_diagnostico(
        plaga_clave="pugon",
        estado_salud="enferma",
        confianza=0.91,
        cultivo="limon"
    )
    assert len(respuesta) > 100, "Respuesta muy corta"
    assert "PLAGA DETECTADA" in respuesta, "Falta seccion de plaga"
    assert "TRATAMIENTO" in respuesta, "Falta seccion de tratamiento"
    print(f"✅ Respuesta construida correctamente ({len(respuesta)} caracteres)")

    # Planta sana
    respuesta_sana = construir_respuesta_diagnostico(
        plaga_clave=None,
        estado_salud="sana",
        confianza=0.85
    )
    assert "No se detecto plaga" in respuesta_sana
    print("✅ Respuesta para planta sana correcta")

    print("✅ TEST 1 PASADO")


# ─────────────────────────────────────────────────────────────────
# TEST 2: Base de datos
# ─────────────────────────────────────────────────────────────────
def test_database():
    print("\n🗄️  TEST 2: Base de datos")
    print("-" * 40)

    # Usar BD de prueba en memoria
    os.environ["DATABASE_URL"] = "sqlite:///:memory:"

    from db.models import (
        crear_tablas, get_o_crear_usuario, SessionLocal,
        puede_diagnosticar, agregar_mensaje_conversacion,
        obtener_historial_conversacion
    )

    crear_tablas()
    print("✅ Tablas creadas en BD de prueba (SQLite en memoria)")

    db = SessionLocal()

    # Crear usuario
    usuario = get_o_crear_usuario(db, telegram_id="123456", nombre="Don Manuel", username="don_manuel")
    assert usuario.id is not None, "Usuario no creado"
    assert usuario.plan == "gratuito", "Plan incorrecto"
    print(f"✅ Usuario creado: {usuario.nombre} (ID={usuario.id}, plan={usuario.plan})")

    # Verificar limite
    assert puede_diagnosticar(usuario, 10) == True
    usuario.diagnosticos_hoy = 10
    db.commit()
    assert puede_diagnosticar(usuario, 10) == False
    print("✅ Control de limite diario funcionando")

    # Historial de conversacion
    agregar_mensaje_conversacion(db, "123456", usuario.id, "user", "Tengo pugon en mi limon")
    agregar_mensaje_conversacion(db, "123456", usuario.id, "assistant", "El pugon se trata con jabon potasico...")
    historial = obtener_historial_conversacion(db, "123456")
    assert len(historial) == 2
    assert historial[0]["role"] == "user"
    print(f"✅ Historial de conversacion: {len(historial)} mensajes")

    db.close()
    print("✅ TEST 2 PASADO")


# ─────────────────────────────────────────────────────────────────
# TEST 3: Analizador de imagenes (modo simulacion)
# ─────────────────────────────────────────────────────────────────
def test_analyzer():
    print("\n🤖 TEST 3: Analizador de imagenes (modo simulacion)")
    print("-" * 40)

    # Crear imagen de prueba
    test_img = "/tmp/test_plant.jpg"

    try:
        from PIL import Image, ImageDraw
        import numpy as np

        # Crear imagen con hojas verdes y manchas amarillas (simula planta enferma)
        img = Image.new("RGB", (640, 640), color=(34, 139, 34))  # Fondo verde
        draw = ImageDraw.Draw(img)

        # Agregar manchas amarillas (simula roya/deficiencia)
        for i in range(20):
            x = (i * 30) % 600
            y = (i * 45) % 600
            draw.ellipse([x, y, x+30, y+30], fill=(255, 215, 0))

        img.save(test_img)
        print(f"✅ Imagen de prueba creada: {test_img}")

    except ImportError:
        # Si no hay Pillow, crear archivo vacio
        with open(test_img, "wb") as f:
            f.write(b"")
        print("⚠️  Pillow no disponible, imagen vacia creada")

    from ai.analyzer import AnalizadorPlantas

    analizador = AnalizadorPlantas(
        model_path="/tmp/modelo_inexistente.pt",  # Forzar modo simulacion
        fallback_path="/tmp/fallback_inexistente.pt",
        confidence=0.45
    )

    print(f"   Modo del analizador: {analizador.modo}")
    resultado = analizador.analizar(test_img)

    assert "plaga_clave" in resultado, "Falta clave 'plaga_clave' en resultado"
    assert "estado_salud" in resultado, "Falta clave 'estado_salud' en resultado"
    assert "confianza" in resultado, "Falta clave 'confianza' en resultado"
    assert "tiempo_ms" in resultado, "Falta tiempo de procesamiento"
    assert resultado["tiempo_ms"] >= 0

    print(f"✅ Resultado del analisis:")
    print(f"   Estado de salud: {resultado['estado_salud']}")
    print(f"   Plaga detectada: {resultado.get('plaga_clave') or 'Ninguna'}")
    print(f"   Confianza:       {resultado['confianza']:.2f} ({resultado['confianza']*100:.0f}%)")
    print(f"   Tiempo:          {resultado['tiempo_ms']} ms")

    print("✅ TEST 3 PASADO")


# ─────────────────────────────────────────────────────────────────
# TEST 4: Modulo LLM (respuestas locales sin API)
# ─────────────────────────────────────────────────────────────────
async def test_llm():
    print("\n💬 TEST 4: Modulo LLM (respuestas locales)")
    print("-" * 40)

    # Asegurarse de que no haya claves de API para probar respuestas locales
    os.environ["ANTHROPIC_API_KEY"] = ""
    os.environ["GOOGLE_API_KEY"] = ""

    from ai.chat import responder_pregunta

    preguntas_prueba = [
        "tengo pugon en mi limon que hago",
        "como controlo la roya",
        "que pesticida uso para el pugon",
        "mis hojas estan amarillas",
    ]

    for pregunta in preguntas_prueba:
        respuesta = await responder_pregunta(
            pregunta=pregunta,
            historial=[],
            ultimo_diagnostico=None
        )
        assert len(respuesta) > 50, f"Respuesta muy corta para: '{pregunta}'"
        print(f"✅ '{pregunta[:35]}...' -> {len(respuesta)} caracteres")

    print("✅ TEST 4 PASADO")


# ─────────────────────────────────────────────────────────────────
# TEST 5: Mensajes del bot
# ─────────────────────────────────────────────────────────────────
def test_messages():
    print("\n📱 TEST 5: Mensajes del bot")
    print("-" * 40)

    from bot.messages import (
        MSG_BIENVENIDA, MSG_ANALIZANDO, MSG_AYUDA_FOTO,
        MSG_PLAGAS_LISTA, MSG_LIMITE_ALCANZADO
    )

    assert "ARIS" in MSG_BIENVENIDA
    assert "foto" in MSG_BIENVENIDA.lower() or "Foto" in MSG_BIENVENIDA
    print("✅ MSG_BIENVENIDA valido")

    assert "Analizando" in MSG_ANALIZANDO or "analizando" in MSG_ANALIZANDO
    print("✅ MSG_ANALIZANDO valido")

    assert "Pugon" in MSG_PLAGAS_LISTA or "pugon" in MSG_PLAGAS_LISTA.lower()
    assert "Roya" in MSG_PLAGAS_LISTA or "roya" in MSG_PLAGAS_LISTA.lower()
    print("✅ MSG_PLAGAS_LISTA valido")

    print("✅ TEST 5 PASADO")


# ─────────────────────────────────────────────────────────────────
# EJECUTAR TODOS LOS TESTS
# ─────────────────────────────────────────────────────────────────
async def main():
    print("=" * 50)
    print("  ARIS - Suite de pruebas del sistema")
    print("=" * 50)

    resultados = []

    tests = [
        ("Knowledge Base", test_knowledge_base, False),
        ("Base de Datos",  test_database,        False),
        ("Analizador IA",  test_analyzer,        False),
        ("Modulo LLM",     test_llm,             True),   # True = es async
        ("Mensajes Bot",   test_messages,        False),
    ]

    for nombre, test_fn, es_async in tests:
        try:
            if es_async:
                await test_fn()
            else:
                test_fn()
            resultados.append((nombre, "✅ PASADO"))
        except AssertionError as e:
            resultados.append((nombre, f"❌ FALLIDO: {e}"))
        except Exception as e:
            resultados.append((nombre, f"⚠️  ERROR: {type(e).__name__}: {e}"))

    print("\n" + "=" * 50)
    print("  Resumen de pruebas")
    print("=" * 50)
    for nombre, estado in resultados:
        print(f"  {estado} — {nombre}")

    fallidos = [r for r in resultados if "FALLIDO" in r[1] or "ERROR" in r[1]]
    print()
    if fallidos:
        print(f"❌ {len(fallidos)} prueba(s) fallaron.")
        sys.exit(1)
    else:
        print(f"✅ Todas las pruebas pasaron ({len(resultados)}/{len(resultados)})")
        print()
        print("El sistema esta listo. Para iniciar el bot:")
        print("  python main.py --mode polling")


if __name__ == "__main__":
    asyncio.run(main())
