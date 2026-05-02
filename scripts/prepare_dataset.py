"""
ARIS - Preparacion del Dataset para Roboflow
─────────────────────────────────────────────
Este script ayuda a organizar y verificar las imagenes
ANTES de subirlas a Roboflow para etiquetado.

Uso:
    python scripts/prepare_dataset.py --carpeta mis_fotos/
    python scripts/prepare_dataset.py --carpeta mis_fotos/ --resize
"""

import os
import sys
import argparse
import shutil
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def verificar_imagenes(carpeta: str) -> dict:
    """
    Revisa una carpeta de imagenes y reporta su estado.
    Ayuda a detectar imagenes corruptas, muy oscuras o de baja resolucion.
    """
    carpeta_path = Path(carpeta)
    extensiones = {".jpg", ".jpeg", ".png", ".webp"}

    stats = {
        "total": 0,
        "validas": 0,
        "invalidas": 0,
        "muy_pequenas": 0,    # < 200x200 px
        "muy_oscuras": 0,     # brillo promedio < 30
        "archivos_validos": [],
        "archivos_problemas": []
    }

    try:
        import cv2
        import numpy as np
        tiene_cv2 = True
    except ImportError:
        tiene_cv2 = False
        print("⚠️  OpenCV no disponible. Solo se verificaran extensiones.")

    imagenes = [f for f in carpeta_path.rglob("*") if f.suffix.lower() in extensiones]
    stats["total"] = len(imagenes)

    if stats["total"] == 0:
        print(f"❌ No se encontraron imagenes en: {carpeta}")
        return stats

    print(f"🔍 Verificando {stats['total']} imagenes en: {carpeta}")

    for img_path in imagenes:
        problema = None

        if tiene_cv2:
            img = cv2.imread(str(img_path))
            if img is None:
                problema = "No se puede abrir (corrupta o formato no soportado)"
            else:
                h, w = img.shape[:2]
                if h < 200 or w < 200:
                    problema = f"Resolucion muy baja: {w}x{h} (minimo 200x200)"
                    stats["muy_pequenas"] += 1
                else:
                    brillo = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).mean()
                    if brillo < 30:
                        problema = f"Imagen muy oscura (brillo={brillo:.0f})"
                        stats["muy_oscuras"] += 1

        if problema:
            stats["invalidas"] += 1
            stats["archivos_problemas"].append((str(img_path), problema))
        else:
            stats["validas"] += 1
            stats["archivos_validos"].append(str(img_path))

    return stats


def organizar_por_clase(carpeta_origen: str, carpeta_destino: str):
    """
    Organiza imagenes en subcarpetas por clase para facilitar el etiquetado.
    Ejemplo de estructura esperada en carpeta_origen:
        fotos/limon_pugon_001.jpg
        fotos/cana_moscapinta_002.jpg
        fotos/limon_sana_003.jpg

    Se organizara en:
        dataset_organizado/pugon/limon_pugon_001.jpg
        dataset_organizado/mosca_pinta/cana_moscapinta_002.jpg
        dataset_organizado/sana/limon_sana_003.jpg
    """
    CLASES = {
        "pugon": ["pugon", "pulgon", "aphid"],
        "roya": ["roya", "rust"],
        "mosca_pinta": ["moscapinta", "mosca_pinta", "salivazo", "spittlebug"],
        "cochinilla": ["cochinilla", "mealybug"],
        "antracnosis": ["antracnosis", "mancha", "colletotrichum"],
        "sana": ["sana", "healthy", "normal"],
    }

    carpeta_origen_path = Path(carpeta_origen)
    carpeta_destino_path = Path(carpeta_destino)
    carpeta_destino_path.mkdir(parents=True, exist_ok=True)

    copiadas = 0
    sin_clasificar = 0

    extensiones = {".jpg", ".jpeg", ".png"}
    imagenes = [f for f in carpeta_origen_path.rglob("*") if f.suffix.lower() in extensiones]

    print(f"📁 Organizando {len(imagenes)} imagenes de: {carpeta_origen}")

    for img_path in imagenes:
        nombre_lower = img_path.stem.lower()
        clase_encontrada = None

        for clase, palabras_clave in CLASES.items():
            if any(k in nombre_lower for k in palabras_clave):
                clase_encontrada = clase
                break

        if clase_encontrada:
            destino_clase = carpeta_destino_path / clase_encontrada
            destino_clase.mkdir(exist_ok=True)
            shutil.copy2(img_path, destino_clase / img_path.name)
            copiadas += 1
        else:
            destino_sin_clase = carpeta_destino_path / "_sin_clasificar"
            destino_sin_clase.mkdir(exist_ok=True)
            shutil.copy2(img_path, destino_sin_clase / img_path.name)
            sin_clasificar += 1

    print(f"\n✅ Organizacion completada:")
    print(f"   Clasificadas: {copiadas}")
    print(f"   Sin clasificar: {sin_clasificar} (en _sin_clasificar/)")

    # Mostrar conteo por clase
    print(f"\n📊 Imagenes por clase:")
    for clase_dir in sorted(carpeta_destino_path.iterdir()):
        if clase_dir.is_dir():
            n = len(list(clase_dir.glob("*.jpg")) + list(clase_dir.glob("*.png")))
            estado = "✅" if n >= 50 else "⚠️ " if n >= 20 else "❌"
            print(f"   {estado} {clase_dir.name}: {n} imagenes", end="")
            if n < 50:
                print(f" (recomendado: minimo 50, ideal 200+)", end="")
            print()


def redimensionar_imagenes(carpeta: str, tamano: int = 640):
    """Redimensiona imagenes a tamano estandar de YOLO (640x640)"""
    try:
        import cv2
    except ImportError:
        print("❌ OpenCV requerido para redimensionar. pip install opencv-python")
        return

    carpeta_path = Path(carpeta)
    extensiones = {".jpg", ".jpeg", ".png"}
    imagenes = [f for f in carpeta_path.rglob("*") if f.suffix.lower() in extensiones]

    print(f"🔄 Redimensionando {len(imagenes)} imagenes a {tamano}x{tamano}...")

    procesadas = 0
    for img_path in imagenes:
        img = cv2.imread(str(img_path))
        if img is None:
            continue

        h, w = img.shape[:2]
        if h == tamano and w == tamano:
            continue

        # Redimensionar manteniendo aspect ratio con padding
        escala = tamano / max(h, w)
        nuevo_h, nuevo_w = int(h * escala), int(w * escala)
        img_redim = cv2.resize(img, (nuevo_w, nuevo_h))

        # Agregar padding para hacer cuadrada
        delta_h = tamano - nuevo_h
        delta_w = tamano - nuevo_w
        top, bottom = delta_h // 2, delta_h - delta_h // 2
        left, right = delta_w // 2, delta_w - delta_w // 2

        img_cuadrada = cv2.copyMakeBorder(
            img_redim, top, bottom, left, right,
            cv2.BORDER_CONSTANT, value=(114, 114, 114)  # Gris YOLO estandar
        )

        cv2.imwrite(str(img_path), img_cuadrada)
        procesadas += 1

    print(f"✅ {procesadas} imagenes redimensionadas.")


def generar_reporte(carpeta: str):
    """Genera un reporte completo del dataset"""
    print("\n" + "=" * 50)
    print("  REPORTE DEL DATASET PARA ARIS")
    print("=" * 50)

    stats = verificar_imagenes(carpeta)

    print(f"\n📊 Resumen:")
    print(f"   Total de imagenes:     {stats['total']}")
    print(f"   Validas:               {stats['validas']}")
    print(f"   Con problemas:         {stats['invalidas']}")
    print(f"   Muy pequenas (<200px): {stats['muy_pequenas']}")
    print(f"   Muy oscuras:           {stats['muy_oscuras']}")

    if stats["archivos_problemas"]:
        print(f"\n⚠️  Imagenes con problemas:")
        for archivo, problema in stats["archivos_problemas"][:10]:
            print(f"   • {Path(archivo).name}: {problema}")
        if len(stats["archivos_problemas"]) > 10:
            print(f"   ... y {len(stats['archivos_problemas'])-10} mas")

    print(f"\n💡 Recomendaciones para Roboflow:")
    if stats["validas"] < 100:
        print(f"   ⚠️  Pocas imagenes ({stats['validas']}). Recomendado: minimo 200 por clase.")
    else:
        print(f"   ✅ Dataset con suficientes imagenes para entrenamiento inicial.")

    print(f"   • Exporta en formato 'YOLOv8' al descargar de Roboflow")
    print(f"   • Activa augmentation: flip, brillo, rotacion")
    print(f"   • Divide: 80% entrenamiento / 10% validacion / 10% prueba")
    print("=" * 50)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Preparar dataset para ARIS")
    parser.add_argument("--carpeta", type=str, default="mis_fotos",
                        help="Carpeta con las imagenes")
    parser.add_argument("--organizar", action="store_true",
                        help="Organizar imagenes por clase segun nombre de archivo")
    parser.add_argument("--resize", action="store_true",
                        help="Redimensionar imagenes a 640x640")
    parser.add_argument("--reporte", action="store_true",
                        help="Generar reporte del dataset (default)")
    args = parser.parse_args()

    if not os.path.exists(args.carpeta):
        os.makedirs(args.carpeta, exist_ok=True)
        print(f"📁 Carpeta creada: {args.carpeta}")
        print(f"   Agrega tus fotos de plantas ahi y ejecuta de nuevo.")
        sys.exit(0)

    if args.organizar:
        organizar_por_clase(args.carpeta, "dataset_organizado")
    if args.resize:
        redimensionar_imagenes(args.carpeta)

    # Siempre generar reporte al final
    generar_reporte(args.carpeta)
