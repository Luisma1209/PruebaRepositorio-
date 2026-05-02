"""
ARIS - Plantillas de mensajes del Bot de Telegram
Todos los textos que el bot envia al agricultor en un solo lugar.
"""

MSG_BIENVENIDA = """
👨‍🌾 *Bienvenido a ARIS Bot*
_Agri-Risk Intelligent System — Cuenca del Papaloapan_

Soy tu asistente agricola con IA. Puedo ayudarte a:

🌿 *Diagnosticar el estado de salud de tus plantas*
🐛 *Identificar plagas y enfermedades*
💊 *Recomendar tratamientos organicos*
💬 *Responder tus dudas agricolas*

*¿Como usar ARIS?*

📸 *Opcion 1 — Analizar una planta:*
Solo *toma una foto* de la hoja o planta con sintomas y enviamela directamente aqui.

💬 *Opcion 2 — Hacer una pregunta:*
Escribe tu duda libremente. Ejemplo: "¿Como controlo el pugon en mi limon?"

*Comandos disponibles:*
/analizar — Te explica como tomar la foto ideal
/ayuda — Este mensaje de bienvenida
/plagas — Lista de plagas que puedo detectar

_Cultivos que conozco bien: limon, cana de azucar, pina y cafe de la region del Papaloapan._
""".strip()

MSG_ANALIZANDO = "🔍 Foto recibida. Analizando con IA agricola... un momento por favor."

MSG_SIN_PLANTA = """
Hmm, no pude identificar claramente una planta en esa imagen.

*Para mejores resultados:*
• Toma la foto de cerca (30-50cm de distancia)
• Asegurate de que la hoja o planta este en el centro
• Buena iluminacion natural (no flash directo)
• Evita fotos movidas o muy oscuras

Enviame otra foto e intento de nuevo 📸
""".strip()

MSG_ERROR_IMAGEN = """
Tuve un problema al procesar esa imagen. 

Puede ser que la imagen este muy oscura, borrosa o en un formato no compatible.

*Intentalo de nuevo con:*
• Formato JPG o PNG
• Buena iluminacion
• Foto clara y enfocada

¿Tienes otra foto de la planta? 📸
""".strip()

MSG_LIMITE_ALCANZADO = """
⚠️ *Limite diario alcanzado*

Has usado tus 10 diagnosticos gratuitos de hoy. El contador se reinicia automaticamente a medianoche.

*¿Necesitas mas diagnosticos?*
El Plan Productor (\\$99 MXN/mes) incluye diagnosticos ilimitados + alertas preventivas por temporada.

Mientras tanto, puedes seguir haciendome preguntas de texto libremente, sin limite.
""".strip()

MSG_AYUDA_FOTO = """
📸 *Como tomar la foto perfecta para ARIS*

Para que la IA detecte mejor el problema:

1️⃣ *Distancia:* 20-40 cm de la hoja o planta
2️⃣ *Iluminacion:* Usa luz natural, evita el flash
3️⃣ *Enfoque:* La hoja debe estar nitida, sin movimiento
4️⃣ *Angulo:* Incluye el haz Y el enves de la hoja si puedes
5️⃣ *Encuadre:* Que la hoja afectada ocupe la mayor parte de la foto

*Que fotografiar:*
• Si hay manchas: captura la hoja mas afectada de cerca
• Si hay insectos: acercate para que se vean claramente
• Si hay espuma o polvo: enfoca esa zona especificamente

Cuando tengas la foto, enviamela directamente aqui 👇
""".strip()

MSG_PLAGAS_LISTA = """
🐛 *Plagas que puedo detectar*

Las plagas mas comunes en la Cuenca del Papaloapan:

🐛 *Pugon (Aphididae)*
Insectos pequenos en enves de hojas. Afecta: limon, cana, pina.

🍂 *Roya (Hemileia vastatrix)*
Polvo anaranjado en hojas. Afecta: cafe, limon.

🦟 *Mosca Pinta / Salivazo (Cercopidae)*
Espuma blanca en base de tallos. Afecta: cana de azucar.

🤍 *Cochinilla Harinosa (Pseudococcidae)*
Masas blancas algodonosas en raices y frutos. Afecta: pina, limon.

🍃 *Antracnosis / Manchas Foliares*
Manchas cafe o negras en hojas. Afecta: limon, pina, cana.

_Enviame una foto para analizar tu planta especifica_ 📸
""".strip()

MSG_SIN_LLM = """
El modulo de preguntas libres requiere configurar una clave de API en el servidor.

*Mientras tanto puedes:*
• Enviarme una 📸 *foto* de tu planta para analizarla
• Escribir /plagas para ver las plagas que detecto
• Escribir /analizar para saber como tomar la foto ideal
""".strip()

def msg_resultado_con_nota_simulacion(texto: str) -> str:
    """Agrega nota de modo desarrollo al mensaje"""
    return texto + "\n\n_⚙️ Modo demostracion activo. En produccion el modelo estara entrenado con imagenes regionales._"
