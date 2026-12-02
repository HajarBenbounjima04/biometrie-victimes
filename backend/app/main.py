from fastapi import FastAPI

app = FastAPI(
    title="Plateforme Biométrique Multimodale",
    description="Prototype académique - ENSET Mohammedia",
    version="1.0.0"
)

@app.get("/health", tags=["system"])
def health_check():
    """Endpoint de vérification de l'état du service."""
    return {"status": "ok"}