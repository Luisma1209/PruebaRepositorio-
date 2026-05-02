# ─────────────────────────────────────────────────────────
# ARIS - Dockerfile para Google Cloud Run
# Imagen optimizada para CPU (sin GPU) para la capa gratuita
# ─────────────────────────────────────────────────────────

FROM python:3.11-slim

# Evitar prompts interactivos
ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Instalar dependencias del sistema para OpenCV y torch
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libsm6 \
    libxrender1 \
    libxext6 \
    libgl1-mesa-glx \
    && rm -rf /var/lib/apt/lists/*

# Directorio de trabajo
WORKDIR /app

# Copiar requirements primero (para cache de Docker)
COPY requirements.txt .

# Instalar PyTorch CPU primero (mas liviano para Cloud Run)
RUN pip install --no-cache-dir torch torchvision \
    --index-url https://download.pytorch.org/whl/cpu

# Instalar el resto de dependencias
RUN pip install --no-cache-dir -r requirements.txt

# Copiar el codigo
COPY . .

# Crear directorios necesarios
RUN mkdir -p uploads models logs

# Puerto de Cloud Run
ENV PORT=8080
EXPOSE 8080

# Comando de inicio (modo webhook para produccion)
CMD ["python", "main.py", "--mode", "webhook"]
