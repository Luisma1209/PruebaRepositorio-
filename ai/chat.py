"""
ARIS - Modulo LLM Conversacional
Permite al agricultor hacer preguntas libres en lenguaje natural.
Compatible con Claude (Anthropic) y Gemini (Google).
"""

import logging
from typing import Optional
from config import (
    LLM_PROVIDER, ANTHROPIC_API_KEY, GOOGLE_API_KEY,
    LLM_MODEL_ANTHROPIC, LLM_MODEL_GOOGLE,
    LLM_MAX_TOKENS, LLM_TEMPERATURE, REGION, SUPPORTED_CROPS
)

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = f"""Eres ARIS (Agri-Risk Intelligent System), un asesor agricola especializado en los cultivos de la {REGION} en Mexico, especificamente de los municipios de Tuxtepec, Loma Bonita, Isla y San Juan Evangelista en Oaxaca y Veracruz.

Tu rol es ayudar a pequenos y medianos agricultores a:
1. Identificar plagas y enfermedades en sus cultivos
2. Recomendar tratamientos organicos y biologicos antes que quimicos
3. Explicar como aplicar los tratamientos en lenguaje sencillo, sin tecnicismos innecesarios
4. Orientar sobre el calendario fitosanitario regional

Cultivos principales que manejas: {", ".join(SUPPORTED_CROPS)}
Plagas principales de la region: Pugon (Aphididae), Roya (Hemileia vastatrix), Mosca Pinta (Cercopidae), Cochinilla Harinosa (Pseudococcidae), Antracnosis (Colletotrichum)

REGLAS IMPORTANTES:
- Responde SIEMPRE en espanol sencillo, como si hablaras con un agricultor que no es tecnico
- Sé especifico con cantidades, frecuencias y horas de aplicacion
- Siempre prioriza el tratamiento organico o biologico antes del quimico
- Si no sabes algo con certeza, dilo honestamente y sugiere consultar con un tecnico de campo o SADER
- Mantén las respuestas cortas (maximo 4-5 parrafos) para que sean faciles de leer en el celular
- Si el agricultor pregunta sobre plagas especificas, da ejemplos concretos de como se ven
- NO des recomendaciones de dosis de pesticidas quimicos (remite a un tecnico o la etiqueta)
- El agricultor puede usar Telegram desde un telefono basico, mantén las respuestas concisas

Contexto de la ultima foto analizada (si hay): {{ultimo_diagnostico}}
"""


async def responder_pregunta(
    pregunta: str,
    historial: list,
    ultimo_diagnostico: Optional[dict] = None
) -> str:
    """
    Genera respuesta a una pregunta libre del agricultor.

    Args:
        pregunta: Texto del mensaje del agricultor
        historial: Lista de mensajes anteriores [{"role": "user/assistant", "content": "..."}]
        ultimo_diagnostico: Resultado del ultimo analisis de foto (opcional, para contexto)

    Returns:
        str: Respuesta del LLM lista para enviar por Telegram
    """
    # Construir system prompt con contexto del diagnostico
    contexto_diag = "Ninguno aun."
    if ultimo_diagnostico:
        plaga = ultimo_diagnostico.get("plaga_nombre") or "No detectada"
        confianza = int(ultimo_diagnostico.get("confianza", 0) * 100)
        estado = ultimo_diagnostico.get("estado_salud", "desconocido")
        contexto_diag = f"Ultima foto analizada: Estado={estado}, Plaga={plaga} (confianza {confianza}%)"

    system = SYSTEM_PROMPT.replace("{ultimo_diagnostico}", contexto_diag)

    # Preparar mensajes para el LLM
    messages = historial[-6:] if historial else []  # Ultimos 6 mensajes
    messages.append({"role": "user", "content": pregunta})

    if LLM_PROVIDER == "anthropic" and ANTHROPIC_API_KEY:
        return await _responder_anthropic(system, messages)
    elif LLM_PROVIDER == "google" and GOOGLE_API_KEY:
        return await _responder_google(system, messages)
    else:
        logger.warning("Sin clave de LLM configurada. Usando respuesta local.")
        return _respuesta_local(pregunta)


async def _responder_anthropic(system: str, messages: list) -> str:
    """Llamada a la API de Anthropic (Claude)"""
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

        response = client.messages.create(
            model=LLM_MODEL_ANTHROPIC,
            max_tokens=LLM_MAX_TOKENS,
            system=system,
            messages=messages,
            temperature=LLM_TEMPERATURE
        )
        return response.content[0].text

    except ImportError:
        logger.error("Libreria 'anthropic' no instalada. Ejecuta: pip install anthropic")
        return _respuesta_local(messages[-1]["content"])
    except Exception as e:
        logger.error(f"Error en API Anthropic: {e}")
        return _respuesta_fallback()


async def _responder_google(system: str, messages: list) -> str:
    """Llamada a la API de Google Gemini"""
    try:
        import google.generativeai as genai
        genai.configure(api_key=GOOGLE_API_KEY)

        model = genai.GenerativeModel(
            model_name=LLM_MODEL_GOOGLE,
            system_instruction=system
        )

        # Convertir historial al formato de Gemini
        chat = model.start_chat(history=[
            {"role": m["role"] if m["role"] != "assistant" else "model",
             "parts": [m["content"]]}
            for m in messages[:-1]
        ])

        response = chat.send_message(messages[-1]["content"])
        return response.text

    except ImportError:
        logger.error("Libreria 'google-generativeai' no instalada. Ejecuta: pip install google-generativeai")
        return _respuesta_local(messages[-1]["content"])
    except Exception as e:
        logger.error(f"Error en API Google Gemini: {e}")
        return _respuesta_fallback()


def _respuesta_local(pregunta: str) -> str:
    """
    Respuestas basicas locales cuando no hay LLM configurado.
    Basadas en palabras clave para las preguntas mas comunes.
    """
    pregunta_lower = pregunta.lower()

    if any(p in pregunta_lower for p in ["pugon", "pulgon", "insecto verde", "insecto pequeno"]):
        return (
            "El pugon es un insecto muy pequeno (1-3mm) que se agrupa en colonias en el enves de las hojas y los brotes tiernos. "
            "Lo puedes identificar porque las hojas se rizan y se vuelven pegajosas (produce una sustancia dulce llamada melaza). "
            "El tratamiento mas efectivo y economico es el jabon potasico: disuelve 5ml de jabon liquido en 1 litro de agua y "
            "pulveriza directamente sobre las colonias. Aplica en la manana temprano o al atardecer para mejores resultados."
        )
    elif any(p in pregunta_lower for p in ["roya", "mancha amarilla", "manchas naranjas", "hongo"]):
        return (
            "La roya es un hongo que aparece como polvo anaranjado o cafe en el enves de las hojas. "
            "Cuando la ves, debes actuar rapido porque se propaga con el viento y la lluvia. "
            "El caldo bordelés es el mejor tratamiento organico: mezcla sulfato de cobre (azul) con cal apagada. "
            "Lo puedes conseguir listo en tiendas de agroquimicos. Aplica cada 15 dias. "
            "IMPORTANTE: recoge y quema las hojas caidas para evitar que las esporas se esparzan."
        )
    elif any(p in pregunta_lower for p in ["mosca pinta", "salivazo", "espuma", "cana"]):
        return (
            "La mosca pinta hace una espuma blanca en la base de los tallos de la cana. "
            "Es la plaga mas danina para la cana en Veracruz y Oaxaca. "
            "El mejor control es el hongo Metarhizium anisopliae, que matas a las ninfas en el suelo. "
            "Algunos ingenios de la region como Calipam tienen programas de control biologico. "
            "Consulta con tu ingenio si ofrece este servicio a los productores afiliados."
        )
    elif any(p in pregunta_lower for p in ["pesticida", "insecticida", "quimico", "veneno"]):
        return (
            "Antes de usar pesticidas quimicos, te recomiendo agotar las opciones organicas: "
            "jabon potasico, extracto de neem, caldo bordelés y control biologico. "
            "Son mas baratos y no danan el suelo ni el agua. "
            "Si la plaga persiste despues de 2 semanas de tratamiento organico, consulta con un tecnico de SADER "
            "o con la tienda de agroquimicos de confianza para que te recomiende el producto correcto y la dosis exacta. "
            "Nunca apliques quimicos sin conocer la dosis, puede ser contraproducente."
        )
    elif any(p in pregunta_lower for p in ["fertilizante", "abono", "nutriente", "amarillo", "clorosis"]):
        return (
            "Si tus hojas estan amarillentas sin presencia de plaga, puede ser deficiencia nutricional. "
            "Las causas mas comunes: "
            "• Amarillo entre las venas: falta de hierro o magnesio. Aplica sulfato de magnesio foliar (2g por litro). "
            "• Amarillo general: falta de nitrogeno. Aplica vermicomposta o urea (con supervision tecnica). "
            "• Hojas purpuras: falta de fosforo. "
            "La vermicomposta es el abono mas completo y economico para la mayoria de cultivos de la region."
        )
    elif any(p in pregunta_lower for p in ["riego", "agua", "marchita", "seco"]):
        return (
            "Si tu planta se ve marchita, primero revisa el suelo con el dedo: mete el dedo 5cm. "
            "• Si el suelo esta seco: necesita agua, riega en la manana temprano. "
            "• Si el suelo esta humedo pero la planta esta marchita: puede ser pudricion de raices por exceso de agua o nematodos. "
            "El riego por goteo es la mejor inversion para ahorrar agua y mantener humedad constante, "
            "especialmente en la temporada de sequia (enero-marzo) en la region del Papaloapan."
        )
    else:
        return (
            "Entiendo tu pregunta. Para darte la mejor respuesta, configura la clave de API en el archivo .env "
            "para activar el asistente completo. "
            "Mientras tanto, puedes enviarme una foto de tu planta y te digo si detecto alguna plaga. "
            "Si tienes dudas urgentes, contacta a la oficina de SADER en Tuxtepec o Loma Bonita."
        )


def _respuesta_fallback() -> str:
    return (
        "Hubo un problema al conectarme con el asistente de preguntas. "
        "Puedes intentar de nuevo en un momento. "
        "Si el problema persiste, enviame una foto de tu planta y la analizo directamente."
    )
