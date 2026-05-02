"""
ARIS - Script de configuracion inicial
Ejecutar una sola vez antes de correr el sistema por primera vez.

Uso:
    python setup.py
"""

import json
import sys
import os

# Agregar directorio raiz al path
sys.path.insert(0, os.path.dirname(__file__))

from db.models import crear_tablas, SessionLocal, PlantaEnfermedadCatalogo


def cargar_catalogo_en_bd():
    """Carga el catalogo de enfermedades del JSON a la base de datos"""
    ruta_kb = os.path.join(os.path.dirname(__file__), "data", "knowledge_base.json")

    with open(ruta_kb, "r", encoding="utf-8") as f:
        kb = json.load(f)

    db = SessionLocal()
    try:
        plagas = kb.get("plagas", {})
        cargadas = 0

        for clave, info in plagas.items():
            # Verificar si ya existe
            existente = db.query(PlantaEnfermedadCatalogo).filter(
                PlantaEnfermedadCatalogo.clave == clave
            ).first()

            if not existente:
                tratamientos = info.get("tratamientos_organicos", [])
                resumen = tratamientos[0]["nombre"] if tratamientos else "Consultar base de conocimientos"

                entrada = PlantaEnfermedadCatalogo(
                    clave=clave,
                    nombre_comun=info.get("nombre_comun", clave),
                    nombre_cientifico=info.get("nombre_cientifico"),
                    cultivos_afectados=json.dumps(info.get("cultivos_afectados", [])),
                    nivel_urgencia=info.get("nivel_urgencia", "MEDIA"),
                    tratamiento_resumen=resumen
                )
                db.add(entrada)
                cargadas += 1

        db.commit()
        print(f"✅ {cargadas} plagas cargadas al catalogo de la BD.")

    finally:
        db.close()


def verificar_directorios():
    """Crea los directorios necesarios"""
    from config import IMAGES_DIR

    dirs = [IMAGES_DIR, "models", "logs"]
    for d in dirs:
        os.makedirs(d, exist_ok=True)
    print(f"✅ Directorios creados: {', '.join(dirs)}")


def verificar_env():
    """Verifica que el .env este configurado"""
    from config import TELEGRAM_TOKEN, LLM_PROVIDER, ANTHROPIC_API_KEY, GOOGLE_API_KEY

    print("\n📋 Verificacion de configuracion:")
    print(f"  TELEGRAM_TOKEN:   {'✅ Configurado' if TELEGRAM_TOKEN else '❌ FALTA - necesario para correr el bot'}")
    print(f"  LLM_PROVIDER:     {LLM_PROVIDER}")

    if LLM_PROVIDER == "anthropic":
        print(f"  ANTHROPIC_API_KEY: {'✅ Configurado' if ANTHROPIC_API_KEY else '⚠️  No configurado (preguntas libres usaran respuestas locales)'}")
    elif LLM_PROVIDER == "google":
        print(f"  GOOGLE_API_KEY:    {'✅ Configurado' if GOOGLE_API_KEY else '⚠️  No configurado (preguntas libres usaran respuestas locales)'}")

    if not TELEGRAM_TOKEN:
        print("\n⚠️  Para configurar el bot:")
        print("  1. Copia .env.example a .env")
        print("  2. Abre Telegram y busca @BotFather")
        print("  3. Escribe /newbot y sigue las instrucciones")
        print("  4. Copia el token que te da BotFather al archivo .env")


def main():
    print("=" * 50)
    print("  ARIS - Setup inicial del sistema")
    print("=" * 50)
    print()

    print("1. Verificando directorios...")
    verificar_directorios()

    print("\n2. Creando tablas de base de datos...")
    crear_tablas()

    print("\n3. Cargando catalogo de plagas a la BD...")
    cargar_catalogo_en_bd()

    print("\n4. Verificando configuracion...")
    verificar_env()

    print("\n" + "=" * 50)
    print("✅ Setup completado.")
    print()
    print("Para iniciar el bot:")
    print("  Desarrollo local:  python main.py --mode polling")
    print("  Produccion:        python main.py --mode webhook")
    print("=" * 50)


if __name__ == "__main__":
    main()
