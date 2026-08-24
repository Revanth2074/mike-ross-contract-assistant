from fastapi import APIRouter

from app.config import get_settings
from app.schemas import ModelListResponse

router = APIRouter(prefix="/api/v1/models", tags=["models"])
settings = get_settings()


@router.get("", response_model=ModelListResponse)
def list_models():
    """Return selectable models and the automatic fallback chain."""
    return {"models": settings.available_models, "fallback_chain": settings.fallback_models}
