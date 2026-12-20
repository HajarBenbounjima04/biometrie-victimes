FROM python:3.11-slim

# Installation des dépendances système pour OpenCV
RUN apt-get update && apt-get install -y \
    libgl1 \
    libglib2.0-0 \
    libxcb1 \
    && rm -rf /var/lib/apt/lists/*

# Création d'un utilisateur non-root pour la sécurité
RUN useradd -m appuser
# Répertoire des modèles visage (volume nommé) accessible à l'utilisateur applicatif
RUN mkdir -p /home/appuser/.insightface && chown -R appuser:appuser /home/appuser/.insightface

WORKDIR /app

# Copie des dépendances et installation
# Par défaut, build léger (sans InsightFace/ONNX Runtime).
# Pour activer le modèle visage dans l'image : docker compose build --build-arg INSTALL_FACE=true
ARG INSTALL_FACE=false
COPY requirements.txt requirements-face.txt ./
COPY config/ ./config/
RUN pip install --no-cache-dir -r requirements.txt \
    && if [ "$INSTALL_FACE" = "true" ]; then pip install --no-cache-dir -r requirements-face.txt; fi

# Copie du code
COPY app/ ./app/

# Attribution des droits
RUN chown -R appuser:appuser /app
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
