# 🌱 ARIS — Agri-Risk Intelligent System

**Sistema inteligente de detección de plagas y salud vegetal vía Bot de Telegram**
Cuenca del Papaloapan · Tuxtepec, Oaxaca / Veracruz · 2025-2026

---

## ¿Qué hace ARIS?

El agricultor abre Telegram, manda una foto de su planta y en menos de 30 segundos recibe:

1. **Estado de salud** de la planta
2. **Plaga identificada** (con nombre científico, nivel de confianza y urgencia)
3. **Tratamiento orgánico** específico: qué aplicar, cómo prepararlo, cuándo y cuánto
4. **Modo de preguntas libres**: el agricultor puede escribir cualquier duda y ARIS responde como un técnico agrícola regional

---

## Estructura del Proyecto

```
aris/
├── main.py                  # Punto de entrada (FastAPI + Telegram Bot)
├── config.py                # Configuración central
├── setup.py                 # Script de instalación inicial
├── requirements.txt         # Dependencias Python
├── Dockerfile               # Para despliegue en Google Cloud Run
├── docker-compose.yml       # Para desarrollo con Docker
├── .env.example             # Plantilla de variables de entorno
│
├── bot/
│   ├── handlers.py          # Lógica de todos los mensajes de Telegram
│   └── messages.py          # Textos del bot (bienvenida, errores, etc.)
│
├── ai/
│   ├── analyzer.py          # YOLOv8: analiza fotos de plantas
│   └── chat.py              # LLM: responde preguntas libres
│
├── db/
│   ├── models.py            # Modelos SQLAlchemy (usuarios, diagnósticos, historial)
│   └── knowledge.py         # Consulta la base de conocimientos fitosanitarios
│
├── data/
│   └── knowledge_base.json  # Catálogo de plagas y tratamientos orgánicos
│
├── scripts/
│   └── train_model.py       # Entrena el modelo YOLOv8 con tu dataset
│
└── tests/
    └── test_sistema.py      # Pruebas de todos los componentes
```

---

## Instalación y Configuración

### Requisitos previos
- Python 3.10 o superior
- Cuenta de Telegram
- (Opcional) Cuenta de Anthropic o Google para el módulo de preguntas libres

### Paso 1: Clonar y preparar el entorno

```bash
# Clonar el proyecto
git clone https://github.com/tu-usuario/aris.git
cd aris

# Crear entorno virtual (recomendado)
python -m venv venv
source venv/bin/activate       # Linux/Mac
# o: venv\Scripts\activate     # Windows
```

### Paso 2: Instalar dependencias

```bash
# PyTorch para CPU (más ligero, suficiente para el servidor)
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu

# Resto de dependencias
pip install -r requirements.txt
```

### Paso 3: Crear el Bot de Telegram

1. Abre Telegram y busca **@BotFather**
2. Escribe `/newbot`
3. Pon un nombre al bot: `ARIS Agro Bot`
4. Pon un username: `ARISAgroBot` (debe terminar en "bot")
5. BotFather te dará un **token** como: `1234567890:AAFxxxxxxxxxxxxxxxxxx`
6. Guarda ese token, lo necesitas en el siguiente paso

### Paso 4: Configurar variables de entorno

```bash
# Copiar la plantilla
cp .env.example .env

# Editar el archivo .env
nano .env   # o usa cualquier editor de texto
```

Mínimo necesario en `.env`:
```
TELEGRAM_TOKEN=1234567890:AAFxxxxxxxxxxxxxxxxxx
```

Opcional (para activar preguntas libres con IA):
```
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxx
```
> Obtén tu clave gratis en: https://console.anthropic.com

### Paso 5: Inicializar la base de datos

```bash
python setup.py
```

Esto crea las tablas, carga el catálogo de plagas y verifica tu configuración.

### Paso 6: Iniciar el bot

```bash
# Modo desarrollo (polling - no necesitas servidor público)
python main.py --mode polling
```

Busca tu bot en Telegram por el username que creaste y mándale una foto 📸

---

## Entrenamiento del Modelo de IA

> El sistema funciona en **modo simulación** hasta que tengas tu propio modelo entrenado.
> En modo simulación, detecta plagas por análisis de color (útil para demos).

### Paso 1: Recopilar imágenes

Necesitas al menos **200 fotos por plaga** (hojas sanas + hojas enfermas).

Fuentes:
- Fotos propias en campo (las más valiosas para la región del Papaloapan)
- [Kaggle Plant Disease Dataset](https://www.kaggle.com/datasets/vipoooool/new-plant-diseases-dataset)
- [Roboflow Universe - Plant Disease](https://universe.roboflow.com/search?q=plant%20disease)
- [PlantVillage Dataset](https://github.com/spMohanty/PlantVillage-Dataset)

### Paso 2: Etiquetar con Roboflow

1. Crea cuenta en [roboflow.com](https://roboflow.com) (gratuito)
2. Crea proyecto: `Object Detection`
3. Sube tus imágenes
4. Etiqueta: dibuja un rectángulo sobre cada plaga y asigna la clase
5. En `Generate Dataset`: activa **Augmentation** (rotación, brillo, flip)
6. Exporta en formato `YOLOv8` y descarga el ZIP

### Paso 3: Entrenar en Google Colab (GPU gratuita)

```python
# En Google Colab (T4 GPU gratuita):
!pip install ultralytics

# Subir tu dataset exportado de Roboflow
from google.colab import files
files.upload()  # Subir el ZIP del dataset

# Descomprimir
import zipfile
with zipfile.ZipFile("dataset.zip") as z:
    z.extractall("dataset")

# Entrenar (50 épocas tarda ~30-60 min en T4)
!python scripts/train_model.py --epocas 50 --batch 16 --dataset dataset
```

El mejor modelo se guarda en: `runs/detect/aris_v1/weights/best.pt`

### Paso 4: Activar tu modelo

```bash
# Copiar el modelo entrenado
cp runs/detect/aris_v1/weights/best.pt models/aris_plant_model.pt

# Actualizar .env
# MODEL_PATH=models/aris_plant_model.pt

# Reiniciar el bot
python main.py --mode polling
```

---

## Despliegue en Producción (Google Cloud Run)

### Requisitos
- Cuenta de Google Cloud (gratuita con créditos iniciales)
- Google Cloud CLI instalado

### Desplegar

```bash
# Autenticarse
gcloud auth login
gcloud config set project TU_PROJECT_ID

# Construir y subir la imagen
gcloud builds submit --tag gcr.io/TU_PROJECT_ID/aris

# Desplegar en Cloud Run
gcloud run deploy aris \
  --image gcr.io/TU_PROJECT_ID/aris \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars TELEGRAM_TOKEN=TU_TOKEN,LLM_PROVIDER=anthropic,ANTHROPIC_API_KEY=TU_CLAVE
```

Cloud Run te dará una URL pública. Ponla en `.env`:
```
WEBHOOK_URL=https://aris-xxxx-uc.a.run.app
```

Y reinicia con: `python main.py --mode webhook`

---

## Comandos del Bot

| Comando | Función |
|---------|---------|
| `/start` | Bienvenida y registro del usuario |
| `/ayuda` | Muestra las instrucciones |
| `/analizar` | Consejos para tomar la foto ideal |
| `/plagas` | Lista de plagas que puede detectar |
| `/alternativas` | Otros tratamientos para la última plaga detectada |
| *(foto)* | Analiza la planta y da diagnóstico |
| *(texto libre)* | Responde cualquier pregunta agrícola |

---

## Plagas que ARIS Detecta

| Plaga | Cultivo | Urgencia |
|-------|---------|---------|
| Pugón (Aphididae) | Limón, caña, piña | 🟡 Media |
| Roya (Hemileia vastatrix) | Café, limón | 🔴 Alta |
| Mosca Pinta (Cercopidae) | Caña de azúcar | 🔴 Alta |
| Cochinilla Harinosa (Pseudococcidae) | Piña, limón | 🟡 Media |
| Antracnosis (Colletotrichum) | Limón, piña, caña | 🟡 Media |

---

## Ejecutar Pruebas

```bash
python tests/test_sistema.py
```

Prueba todos los componentes sin necesitar Telegram ni GPU.

---

## Configuración Completa del .env

```env
# OBLIGATORIO
TELEGRAM_TOKEN=1234567890:AAFxxxxxxxxxxxxxxxxxx

# PRODUCCION (dejar vacío para desarrollo)
WEBHOOK_URL=https://aris-xxxx-uc.a.run.app

# IA CONVERSACIONAL (opcional, activa preguntas libres)
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxx
# o: GOOGLE_API_KEY=AIzaxxxxxxxxxx

# MODELO DE VISION (cuando tengas tu modelo entrenado)
MODEL_PATH=models/aris_plant_model.pt

# BASE DE DATOS
DATABASE_URL=sqlite:///./aris_local.db
# Producción: postgresql://postgres:PASSWORD@host:5432/aris

# SERVIDOR
HOST=0.0.0.0
PORT=8080
DEBUG=false
```

---

## Stack Tecnológico ($0 en prototipo)

| Componente | Tecnología | Costo |
|-----------|-----------|-------|
| Bot de Telegram | python-telegram-bot v21 | $0 |
| Servidor backend | FastAPI + Uvicorn | $0 |
| IA de visión | YOLOv8 (Ultralytics) | $0 |
| Entrenamiento | Google Colab (GPU T4) | $0 |
| IA conversacional | Claude Haiku / Gemini Flash | $0 |
| Base de datos | SQLite (dev) / Supabase (prod) | $0 |
| Despliegue | Google Cloud Run (free tier) | $0 |

---

## Contribuir

1. Fork del repositorio
2. Crear rama: `git checkout -b feature/nueva-plaga`
3. Agregar imágenes al dataset y reentrenar el modelo
4. Agregar la plaga al `data/knowledge_base.json`
5. Abrir Pull Request

---

## Licencia

MIT License — Proyecto académico del Instituto Tecnológico de Tuxtepec.
