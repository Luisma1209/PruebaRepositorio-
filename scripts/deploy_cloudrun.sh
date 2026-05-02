#!/bin/bash
# ─────────────────────────────────────────────────────────
# ARIS - Despliegue en Google Cloud Run
# Ejecutar desde la raiz del proyecto: bash scripts/deploy_cloudrun.sh
# ─────────────────────────────────────────────────────────
# ANTES DE EJECUTAR:
#   1. Instalar Google Cloud CLI: https://cloud.google.com/sdk/docs/install
#   2. gcloud auth login
#   3. Crear proyecto en console.cloud.google.com
#   4. Habilitar APIs: Cloud Run, Cloud Build, Container Registry
# ─────────────────────────────────────────────────────────

set -e  # Salir si cualquier comando falla

# ── Configuracion (editar estos valores) ─────────────────
PROJECT_ID="aris-agro-bot"           # Tu ID de proyecto en Google Cloud
REGION="us-central1"                 # Region (us-central1 tiene mejor free tier)
SERVICE_NAME="aris"
IMAGE_NAME="gcr.io/${PROJECT_ID}/${SERVICE_NAME}"

# Variables de entorno del servidor (ajustar con tus valores reales)
TELEGRAM_TOKEN="${TELEGRAM_TOKEN:-}"
ANTHROPIC_API_KEY="${ANTHROPIC_API_KEY:-}"
# ─────────────────────────────────────────────────────────

echo "═══════════════════════════════════════════"
echo "  ARIS - Deploy en Google Cloud Run"
echo "═══════════════════════════════════════════"
echo ""

# Verificar configuracion
if [ -z "$TELEGRAM_TOKEN" ]; then
    echo "❌ TELEGRAM_TOKEN no configurado."
    echo "   Exportalo: export TELEGRAM_TOKEN=tu_token"
    exit 1
fi

echo "📋 Configuracion:"
echo "   Proyecto:    $PROJECT_ID"
echo "   Region:      $REGION"
echo "   Servicio:    $SERVICE_NAME"
echo ""

# 1. Configurar proyecto
echo "1. Configurando proyecto GCP..."
gcloud config set project $PROJECT_ID

# 2. Habilitar APIs necesarias
echo "2. Habilitando APIs..."
gcloud services enable run.googleapis.com \
    cloudbuild.googleapis.com \
    containerregistry.googleapis.com \
    --quiet

# 3. Construir imagen Docker
echo "3. Construyendo imagen Docker..."
gcloud builds submit --tag $IMAGE_NAME --quiet

echo "   ✅ Imagen construida: $IMAGE_NAME"

# 4. Desplegar en Cloud Run
echo "4. Desplegando en Cloud Run..."
gcloud run deploy $SERVICE_NAME \
    --image $IMAGE_NAME \
    --platform managed \
    --region $REGION \
    --allow-unauthenticated \
    --memory 1Gi \
    --cpu 1 \
    --min-instances 0 \
    --max-instances 2 \
    --timeout 60 \
    --set-env-vars "TELEGRAM_TOKEN=${TELEGRAM_TOKEN},LLM_PROVIDER=anthropic,ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY},DEBUG=false" \
    --quiet

# 5. Obtener URL del servicio
echo "5. Obteniendo URL del servicio..."
SERVICE_URL=$(gcloud run services describe $SERVICE_NAME \
    --platform managed \
    --region $REGION \
    --format 'value(status.url)')

echo ""
echo "═══════════════════════════════════════════"
echo "  ✅ Despliegue completado!"
echo "═══════════════════════════════════════════"
echo ""
echo "  URL del servicio: $SERVICE_URL"
echo ""
echo "IMPORTANTE - Configura el Webhook de Telegram:"
echo "  Agrega esta URL a tu .env:"
echo "  WEBHOOK_URL=$SERVICE_URL"
echo ""
echo "  O registra el webhook manualmente:"
echo "  curl https://api.telegram.org/bot\$TELEGRAM_TOKEN/setWebhook?url=$SERVICE_URL/webhook"
echo ""
echo "  Verifica que el bot responde:"
echo "  curl $SERVICE_URL/health"
echo "═══════════════════════════════════════════"
