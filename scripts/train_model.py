"""
ARIS - Script de Entrenamiento del Modelo YOLOv8
─────────────────────────────────────────────────
Ejecutar en Google Colab con GPU gratuita o localmente.

ANTES DE CORRER:
  1. Sube tu dataset de Roboflow exportado en formato YOLOv8 (carpeta /dataset)
  2. Ajusta NUM_EPOCAS y BATCH_SIZE segun tus recursos
  3. El modelo entrenado se guardara en runs/detect/aris_v1/weights/best.pt
  4. Copia ese archivo a la carpeta models/ del proyecto ARIS

Uso:
    python scripts/train_model.py
    python scripts/train_model.py --epocas 100 --batch 16
"""

import argparse
import os
import shutil
from pathlib import Path


def train(epocas: int = 50, batch: int = 8, img_size: int = 640, dataset_path: str = "dataset"):
    """
    Entrena el modelo YOLOv8 con el dataset de plagas.

    Args:
        epocas:       Numero de ciclos de entrenamiento. Mas epocas = mejor precision (pero mas tiempo)
        batch:        Imagenes procesadas a la vez. Reducir si te falta memoria RAM/VRAM
        img_size:     Tamano de imagen de entrada (640 es el estandar de YOLO)
        dataset_path: Ruta a la carpeta del dataset exportado de Roboflow
    """
    try:
        from ultralytics import YOLO
    except ImportError:
        print("❌ Ultralytics no instalado. Ejecuta: pip install ultralytics")
        return

    # Verificar que existe el dataset
    yaml_files = list(Path(dataset_path).glob("*.yaml"))
    if not yaml_files:
        print(f"❌ No se encontro archivo .yaml en: {dataset_path}")
        print()
        print("Para obtener tu dataset:")
        print("  1. Ve a roboflow.com y crea una cuenta gratuita")
        print("  2. Crea un proyecto de 'Object Detection'")
        print("  3. Sube tus imagenes de plagas etiquetadas")
        print("  4. En 'Export Dataset' elige formato 'YOLOv8'")
        print("  5. Descarga y extrae en la carpeta 'dataset/'")
        return

    dataset_yaml = str(yaml_files[0])
    print(f"✅ Dataset encontrado: {dataset_yaml}")

    # Verificar estructrura del dataset
    train_imgs = Path(dataset_path) / "train" / "images"
    val_imgs = Path(dataset_path) / "valid" / "images"

    if train_imgs.exists():
        n_train = len(list(train_imgs.glob("*.jpg")) + list(train_imgs.glob("*.png")))
        print(f"   Imagenes de entrenamiento: {n_train}")
    if val_imgs.exists():
        n_val = len(list(val_imgs.glob("*.jpg")) + list(val_imgs.glob("*.png")))
        print(f"   Imagenes de validacion: {n_val}")

    print()
    print(f"⚙️  Configuracion de entrenamiento:")
    print(f"   Modelo base:  YOLOv8n (nano, liviano para CPU/servidor basico)")
    print(f"   Epocas:       {epocas}")
    print(f"   Batch size:   {batch}")
    print(f"   Image size:   {img_size}x{img_size}")
    print()

    # Cargar modelo base (se descarga automaticamente si no existe)
    model = YOLO("yolov8n.pt")  # Nano: rapido y eficiente para nuestro caso

    # Entrenamiento
    print("🚀 Iniciando entrenamiento...")
    resultados = model.train(
        data=dataset_yaml,
        epochs=epocas,
        batch=batch,
        imgsz=img_size,
        name="aris_v1",
        project="runs/detect",
        patience=20,        # Detener si no mejora en 20 epocas (early stopping)
        save=True,
        save_period=10,     # Guardar checkpoint cada 10 epocas
        exist_ok=True,
        verbose=True,
        # Aumentacion de datos (ya incluida en YOLO por defecto)
        # hsv_h=0.015, hsv_s=0.7, hsv_v=0.4,  # Variaciones de color (util para diferentes condiciones de luz)
        # flipud=0.0, fliplr=0.5,               # Voltear imagenes horizontalmente
        # mosaic=1.0,                            # Mosaico de 4 imagenes (mejora deteccion en campo)
    )

    print()
    print("=" * 50)
    print("✅ Entrenamiento completado!")
    print()

    # Mostrar metricas
    metrics = resultados.results_dict
    if metrics:
        map50 = metrics.get("metrics/mAP50(B)", 0)
        precision = metrics.get("metrics/precision(B)", 0)
        recall = metrics.get("metrics/recall(B)", 0)
        print(f"📊 Resultados finales:")
        print(f"   mAP50 (precision):  {map50:.3f} ({map50*100:.1f}%)")
        print(f"   Precision:          {precision:.3f} ({precision*100:.1f}%)")
        print(f"   Recall:             {recall:.3f} ({recall*100:.1f}%)")
        print()

        if map50 >= 0.85:
            print("🎯 ¡Excelente! El modelo supera el objetivo del 85% de precision.")
        elif map50 >= 0.70:
            print("📈 Precision aceptable. Puedes mejorarla agregando mas imagenes al dataset.")
        else:
            print("⚠️  Precision baja. Considera:")
            print("   • Agregar mas imagenes (minimo 200 por clase)")
            print("   • Mejorar el etiquetado (bounding boxes mas precisos)")
            print("   • Aumentar el numero de epocas")

    # Copiar el mejor modelo al directorio del proyecto
    mejor_modelo = Path("runs/detect/aris_v1/weights/best.pt")
    if mejor_modelo.exists():
        destino = Path("../models/aris_plant_model.pt")
        os.makedirs(destino.parent, exist_ok=True)
        shutil.copy2(mejor_modelo, destino)
        print(f"✅ Modelo copiado a: {destino}")
        print()
        print("Proximos pasos:")
        print("  1. Actualiza MODEL_PATH=models/aris_plant_model.pt en tu .env")
        print("  2. Reinicia el bot: python main.py --mode polling")
    else:
        print(f"⚠️  No se encontro el modelo en: {mejor_modelo}")
        print(f"   Busca el modelo en: runs/detect/aris_v1/weights/")


def evaluar(model_path: str = "models/aris_plant_model.pt", dataset_path: str = "dataset"):
    """Evalua el modelo con el dataset de validacion"""
    try:
        from ultralytics import YOLO
    except ImportError:
        print("❌ Ultralytics no instalado.")
        return

    if not os.path.exists(model_path):
        print(f"❌ Modelo no encontrado: {model_path}")
        return

    yaml_files = list(Path(dataset_path).glob("*.yaml"))
    if not yaml_files:
        print(f"❌ Dataset no encontrado en: {dataset_path}")
        return

    print(f"📊 Evaluando modelo: {model_path}")
    model = YOLO(model_path)
    metrics = model.val(data=str(yaml_files[0]))

    print()
    print(f"mAP50:     {metrics.box.map50:.3f} ({metrics.box.map50*100:.1f}%)")
    print(f"mAP50-95:  {metrics.box.map:.3f}")
    print(f"Precision: {metrics.box.mp:.3f}")
    print(f"Recall:    {metrics.box.mr:.3f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Entrenar modelo ARIS YOLOv8")
    parser.add_argument("--epocas", type=int, default=50, help="Numero de epocas")
    parser.add_argument("--batch", type=int, default=8, help="Batch size")
    parser.add_argument("--img", type=int, default=640, help="Tamano de imagen")
    parser.add_argument("--dataset", type=str, default="dataset", help="Ruta al dataset")
    parser.add_argument("--eval", action="store_true", help="Solo evaluar, sin entrenar")
    args = parser.parse_args()

    if args.eval:
        evaluar(dataset_path=args.dataset)
    else:
        train(
            epocas=args.epocas,
            batch=args.batch,
            img_size=args.img,
            dataset_path=args.dataset
        )
