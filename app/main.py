import logging

from fastapi import FastAPI

from app.api.wallets import router as wallets_router
from app.core.logging import configure_logging

configure_logging()

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Wallet API",
    version="1.0.0",
)

app.include_router(wallets_router)

logger.info("Wallet API initialized")


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}