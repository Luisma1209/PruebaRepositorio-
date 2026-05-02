"""
ARIS - Modulo de Vision Artificial
Analiza imagenes de plantas usando YOLOv8 para detectar:
  1. Estado de salud general de la planta
  2. Plaga o enfermedad especifica presente
"""

import os
import time
import logging
from pathlib import Path
from typing import Optional
import numpy as np

logger = logging.getLogger(__name__)

# Mapa de clases del modelo entrenado -> claves de la base de conocimientos
# Ajustar segun las clases de tu dataset en Roboflow
CLASES_MODELO = {
    0: "pugon",
    1: "roya",
    2: "mosca_pinta",
    3: "cochinilla_harinosa",
    4: "manchas_foliares_hongos",
    5: "sana",                    # Planta sana detectada
}

# Clases que indican ENFERMEDAD (no salud)
CLASES_PLAGAS = {"pugon", "roya", "mosca_pinta", "cochinilla_harinosa", "manchas_foliares_hongos"}


class AnalizadorPlantas:
    """
    Wrapper de YOLOv8 para analisis agricola.
    En modo desarrollo (sin modelo entrenado propio), usa heuristicas de color
    para demostrar el flujo completo.
    """

    def __init__(self, model_path: str, fallback_path: str, confidence: float = 0.45, img_size: int = 640):
        self.confidence = confidence
        self.img_size = img_size
        self.model = None
        self.modo = "desarrollo"

        self._cargar_modelo(model_path, fallback_path)

    def _cargar_modelo(self, model_path: str, fallback_path: str):
        """Intenta cargar el modelo entrenado, si no usa el fallback de Ultralytics"""
        try:
            from ultralytics import YOLO

            if os.path.exists(model_path):
                self.model = YOLO(model_path)
                self.modo = "produccion"
                logger.info(f"✅ Modelo ARIS cargado: {model_path}")
            else:
                logger.warning(f"⚠️  Modelo propio no encontrado en: {model_path}")
                logger.warning(f"    Usando fallback: {fallback_path}")
                self.model = YOLO(fallback_path)
                self.modo = "fallback"
                logger.info("✅ Modelo fallback YOLOv8 cargado (para desarrollo).")

        except ImportError:
            logger.error("❌ Ultralytics no instalado. Corriendo en modo simulacion.")
            self.modo = "simulacion"
        except Exception as e:
            logger.error(f"❌ Error cargando modelo: {e}")
            self.modo = "simulacion"

    def analizar(self, imagen_path: str) -> dict:
        """
        Analiza una imagen de planta.

        Retorna:
        {
            "plaga_clave": str | None,
            "plaga_nombre": str | None,
            "estado_salud": str,
            "confianza": float,
            "nivel_urgencia": str,
            "bboxes": list,
            "tiempo_ms": int,
            "modo": str
        }
        """
        inicio = time.time()

        if self.modo == "simulacion":
            resultado = self._analizar_simulacion(imagen_path)
        elif self.modo in ("produccion", "fallback"):
            resultado = self._analizar_yolo(imagen_path)
        else:
            resultado = self._analizar_simulacion(imagen_path)

        resultado["tiempo_ms"] = int((time.time() - inicio) * 1000)
        resultado["modo"] = self.modo
        return resultado

    def _analizar_yolo(self, imagen_path: str) -> dict:
        """Analisis real con YOLOv8"""
        try:
            resultados = self.model(
                imagen_path,
                conf=self.confidence,
                imgsz=self.img_size,
                verbose=False
            )

            if not resultados or len(resultados) == 0:
                return self._resultado_sano()

            r = resultados[0]
            boxes = r.boxes

            if boxes is None or len(boxes) == 0:
                return self._resultado_sano()

            # Ordenar detecciones por confianza (mayor primero)
            detecciones = []
            for box in boxes:
                clase_id = int(box.cls[0])
                confianza = float(box.conf[0])
                clase_nombre = CLASES_MODELO.get(clase_id, "desconocida")
                bbox = box.xyxy[0].tolist()
                detecciones.append({
                    "clase": clase_nombre,
                    "confianza": confianza,
                    "bbox": bbox
                })

            detecciones.sort(key=lambda x: x["confianza"], reverse=True)

            # La deteccion de mayor confianza es el resultado principal
            principal = detecciones[0]
            clase = principal["clase"]

            if clase in CLASES_PLAGAS:
                from db.knowledge import obtener_plaga
                plaga_info = obtener_plaga(clase) or {}
                return {
                    "plaga_clave": clase,
                    "plaga_nombre": plaga_info.get("nombre_comun", clase),
                    "estado_salud": "enferma",
                    "confianza": principal["confianza"],
                    "nivel_urgencia": plaga_info.get("nivel_urgencia", "MEDIA"),
                    "bboxes": detecciones[:3],
                    "detecciones_totales": len(detecciones)
                }
            else:
                return self._resultado_sano(confianza=principal["confianza"])

        except Exception as e:
            logger.error(f"Error en analisis YOLOv8: {e}")
            return self._resultado_error()

    def _analizar_simulacion(self, imagen_path: str) -> dict:
        """
        Modo simulacion cuando no hay modelo disponible.
        Usa analisis de color HSV para detectar indicadores basicos.
        Util para demos y desarrollo.
        """
        try:
            import cv2

            imagen = cv2.imread(imagen_path)
            if imagen is None:
                return self._resultado_error()

            hsv = cv2.cvtColor(imagen, cv2.COLOR_BGR2HSV)
            h, w = imagen.shape[:2]
            total_pixels = h * w

            # Detectar amarillo (roya, deficiencia nutricional)
            amarillo_mask = cv2.inRange(hsv, (20, 50, 50), (35, 255, 255))
            pct_amarillo = np.sum(amarillo_mask > 0) / total_pixels

            # Detectar marron/cafe oscuro (manchas, necrósis)
            marron_mask = cv2.inRange(hsv, (5, 40, 20), (20, 200, 150))
            pct_marron = np.sum(marron_mask > 0) / total_pixels

            # Detectar verde saludable
            verde_mask = cv2.inRange(hsv, (35, 40, 40), (85, 255, 200))
            pct_verde = np.sum(verde_mask > 0) / total_pixels

            logger.info(f"Simulacion - Amarillo: {pct_amarillo:.2%}, Marron: {pct_marron:.2%}, Verde: {pct_verde:.2%}")

            if pct_amarillo > 0.15:
                return {
                    "plaga_clave": "roya",
                    "plaga_nombre": "Posible Roya o deficiencia",
                    "estado_salud": "enferma",
                    "confianza": 0.62 + pct_amarillo,
                    "nivel_urgencia": "ALTA",
                    "bboxes": [],
                    "nota_simulacion": "Deteccion por analisis de color (modo demo)"
                }
            elif pct_marron > 0.10:
                return {
                    "plaga_clave": "manchas_foliares_hongos",
                    "plaga_nombre": "Manchas Foliares / Antracnosis",
                    "estado_salud": "enferma",
                    "confianza": 0.58 + pct_marron,
                    "nivel_urgencia": "MEDIA",
                    "bboxes": [],
                    "nota_simulacion": "Deteccion por analisis de color (modo demo)"
                }
            else:
                return self._resultado_sano(confianza=0.78 + pct_verde * 0.2)

        except ImportError:
            logger.warning("OpenCV no disponible para simulacion. Usando resultado generico.")
            return self._resultado_sano(confianza=0.80)
        except Exception as e:
            logger.error(f"Error en simulacion: {e}")
            return self._resultado_error()

    def _resultado_sano(self, confianza: float = 0.85) -> dict:
        return {
            "plaga_clave": None,
            "plaga_nombre": None,
            "estado_salud": "sana",
            "confianza": min(confianza, 0.99),
            "nivel_urgencia": "NINGUNA",
            "bboxes": [],
            "detecciones_totales": 0
        }

    def _resultado_error(self) -> dict:
        return {
            "plaga_clave": None,
            "plaga_nombre": None,
            "estado_salud": "error",
            "confianza": 0.0,
            "nivel_urgencia": "NINGUNA",
            "bboxes": [],
            "error": "No se pudo procesar la imagen"
        }


# ─────────────────────────────────────────────────────────
# Instancia global (se inicializa una sola vez al arrancar)
# ─────────────────────────────────────────────────────────
_analizador: Optional[AnalizadorPlantas] = None


def get_analizador() -> AnalizadorPlantas:
    global _analizador
    if _analizador is None:
        from config import MODEL_PATH, MODEL_FALLBACK, CONFIDENCE_THRESHOLD, IMAGE_SIZE
        _analizador = AnalizadorPlantas(
            model_path=MODEL_PATH,
            fallback_path=MODEL_FALLBACK,
            confidence=CONFIDENCE_THRESHOLD,
            img_size=IMAGE_SIZE
        )
    return _analizador
