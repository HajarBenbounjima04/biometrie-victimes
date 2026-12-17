FROM python:3.11-slim

# Installation des dépendances système pour OpenCV
RUN apt-get update && apt-get install -y \
    libgl1 \
    libglib2.0-0 \
    libxcb1 \
    && rm -rf /var/lib/apt/lists/*

# Création d'un utilisateur non-root pour la sécurité
RUN useradd -m appuser

WORKDIR /app

# Copie des dépendances et installation
COPY requirements.txt .
COPY config/ ./config/  
RUN pip install --no-cache-dir -r requirements.txt

# Copie du code
COPY app/ ./app/

# Attribution des droits
RUN chown -R appuser:appuser /app
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
