import os


def es_publica() -> bool:
    """La build desplegada oculta evaluación y usa Groq real."""
    return os.getenv("ECOTURISMO_PUBLICO", "false").lower() == "true"
