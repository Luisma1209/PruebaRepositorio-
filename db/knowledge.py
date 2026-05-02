"""
ARIS - Base de Conocimientos Fitosanitario
Carga y consulta el catalogo de plagas y recomendaciones
"""

import json
import os
from typing import Optional


_BASE_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "knowledge_base.json")
_kb = None


def _cargar():
    global _kb
    if _kb is None:
        with open(_BASE_PATH, "r", encoding="utf-8") as f:
            _kb = json.load(f)
    return _kb


def obtener_plaga(clave: str) -> Optional[dict]:
    """Devuelve toda la info de una plaga por su clave. Ej: 'pugon', 'roya'"""
    kb = _cargar()
    return kb.get("plagas", {}).get(clave)


def obtener_condicion_salud(clave: str) -> Optional[dict]:
    """Devuelve info de condicion de salud. Ej: 'sana', 'estres_hidrico'"""
    kb = _cargar()
    return kb.get("condiciones_salud", {}).get(clave)


def obtener_info_cultivo(clave: str) -> Optional[dict]:
    """Info regional del cultivo. Ej: 'limon', 'cana', 'pina'"""
    kb = _cargar()
    return kb.get("cultivos_region", {}).get(clave)


def listar_plagas() -> list:
    """Lista todas las claves de plagas disponibles"""
    kb = _cargar()
    return list(kb.get("plagas", {}).keys())


def construir_respuesta_diagnostico(plaga_clave: Optional[str], estado_salud: str, confianza: float, cultivo: str = None) -> str:
    """
    Construye el mensaje de respuesta completo para el agricultor.
    Combina: estado de salud + plaga detectada + recomendaciones.
    """
    kb = _cargar()
    lineas = []

    # ── BLOQUE 1: Estado de salud ─────────────────────────
    lineas.append("🌿 *ESTADO DE SALUD DE LA PLANTA*")

    if plaga_clave and plaga_clave != "ninguna":
        plaga = kb["plagas"].get(plaga_clave, {})
        urgencia = plaga.get("nivel_urgencia", "MEDIA")
        emoji_urgencia = "🔴" if urgencia == "ALTA" else "🟡" if urgencia == "MEDIA" else "🟢"
        lineas.append(f"Estado: Afectada — {emoji_urgencia} Urgencia {urgencia}")
    else:
        estado = kb["condiciones_salud"].get(estado_salud, {})
        lineas.append(f"Estado: {estado.get('descripcion', 'Evaluando condicion...')}")

    lineas.append("")

    # ── BLOQUE 2: Plaga detectada ─────────────────────────
    lineas.append("🐛 *PLAGA DETECTADA*")

    if plaga_clave and plaga_clave != "ninguna":
        plaga = kb["plagas"].get(plaga_clave, {})
        pct = int(confianza * 100)
        emoji = plaga.get("emoji", "🔍")
        lineas.append(f"{emoji} {plaga.get('nombre_comun', plaga_clave)} ({plaga.get('nombre_cientifico', '')})")
        lineas.append(f"Confianza de la IA: *{pct}%*")
        lineas.append(f"Cultivos que afecta: {', '.join(plaga.get('cultivos_afectados', []))}")
        lineas.append("")

        # Sintomas
        lineas.append("*Que observar en tu planta:*")
        for s in plaga.get("sintomas_visuales", [])[:3]:
            lineas.append(f"• {s}")
        lineas.append("")

        # Tratamiento principal
        tratamientos = plaga.get("tratamientos_organicos", [])
        if tratamientos:
            t = tratamientos[0]  # El mejor tratamiento primero
            lineas.append("*✅ TRATAMIENTO RECOMENDADO (organico):*")
            lineas.append(f"*{t['nombre']}*")
            lineas.append(f"Preparacion: {t['preparacion']}")
            lineas.append(f"Como aplicar: {t['aplicacion']}")
            lineas.append(f"Frecuencia: {t['frecuencia']}")
            lineas.append(f"Mejor hora: {t['mejor_hora']}")
            lineas.append("")

        # Que no hacer
        lineas.append("*❌ QUE NO HACER:*")
        for q in plaga.get("que_no_hacer", [])[:2]:
            lineas.append(f"• {q}")
        lineas.append("")

        # Indicadores de mejoria
        if plaga.get("indicadores_mejoria"):
            lineas.append(f"📈 *Señal de mejoria:* {plaga['indicadores_mejoria']}")
            lineas.append("")

    else:
        lineas.append("No se detecto plaga activa en la imagen.")
        estado = kb["condiciones_salud"].get(estado_salud, kb["condiciones_salud"]["sana"])
        lineas.append("")
        lineas.append("*Recomendaciones preventivas:*")
        for r in estado.get("recomendaciones", [])[:3]:
            lineas.append(f"• {r}")
        lineas.append("")

    # ── Tip regional ───────────────────────────────────────
    if cultivo:
        info_cultivo = kb["cultivos_region"].get(cultivo)
        if info_cultivo and info_cultivo.get("tip_regional"):
            lineas.append(f"💡 *Tip regional ({info_cultivo['nombre']}):*")
            lineas.append(info_cultivo["tip_regional"])
            lineas.append("")

    # ── Footer ─────────────────────────────────────────────
    lineas.append("─────────────────────")
    lineas.append("Puedes preguntarme cualquier duda adicional sobre tu cultivo.")
    if plaga_clave and plaga_clave != "ninguna":
        plaga = kb["plagas"].get(plaga_clave, {})
        if plaga.get("tratamientos_organicos") and len(plaga["tratamientos_organicos"]) > 1:
            lineas.append("Escribe *'alternativas'* para ver otros tratamientos organicos disponibles.")

    return "\n".join(lineas)


def obtener_alternativas_tratamiento(plaga_clave: str) -> str:
    """Devuelve los tratamientos alternativos de una plaga"""
    kb = _cargar()
    plaga = kb["plagas"].get(plaga_clave)
    if not plaga:
        return "No encontre alternativas para esa plaga. Enviame una foto para analizar."

    tratamientos = plaga.get("tratamientos_organicos", [])
    if len(tratamientos) <= 1:
        return f"Para {plaga['nombre_comun']}, el unico tratamiento organico recomendado es el jabon potasico. Si no funciona, consulta con un tecnico sobre opciones quimicas controladas."

    lineas = [f"*Alternativas organicas para {plaga['nombre_comun']}:*", ""]
    for i, t in enumerate(tratamientos[1:], 2):
        lineas.append(f"*Opcion {i}: {t['nombre']}*")
        lineas.append(f"Preparacion: {t['preparacion']}")
        lineas.append(f"Como aplicar: {t['aplicacion']}")
        lineas.append(f"Frecuencia: {t['frecuencia']}")
        lineas.append("")

    return "\n".join(lineas)
