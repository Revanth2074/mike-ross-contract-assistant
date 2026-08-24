from fastapi import APIRouter

from app.config import get_settings
from app.schemas import ModelListResponse

router = APIRouter(prefix="/api/v1/models", tags=["models"])
settings = get_settings()


@router.get("", response_model=ModelListResponse)
def list_models():
    """Backs the frontend's model dropdown. Ox Alpha is flagged as default;
    the rest are the automatic fallback chain used if the selected model
    (or Ox Alpha itself) fails mid-run."""
    return {"models": settings.available_models, "fallback_chain": settings.fallback_models}
