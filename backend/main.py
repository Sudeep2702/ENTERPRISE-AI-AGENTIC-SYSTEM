"""FastAPI application entrypoint for the SENTINEL backend."""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.database import init_db
from backend.routes import admin, decision, explainability, forecast, health, inventory, inventory_optimizer, orchestrator, supplier_risk, suppliers
from backend.services.orchestrator import OrchestratorService

logging.basicConfig(
    level=logging.DEBUG if settings.debug_enabled else logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)
orchestrator_service = OrchestratorService()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Mock backend skeleton for the SENTINEL supply chain intelligence platform.",
        debug=settings.debug_enabled,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router, prefix="/api/v1/health")
    app.include_router(decision.router, prefix="/api/v1")
    app.include_router(explainability.router, prefix="/api/v1")
    app.include_router(orchestrator.router, prefix="/api/v1")
    app.include_router(inventory_optimizer.router, prefix="/api/v1")
    app.include_router(inventory.router, prefix="/api/v1/inventory")
    app.include_router(suppliers.router, prefix="/api/v1/suppliers")
    app.include_router(supplier_risk.router, prefix="/api/v1")
    app.include_router(forecast.router, prefix="/api/v1/forecast")
    app.include_router(admin.router, prefix="/api/v1/admin")

    @app.on_event("startup")
    async def startup_event() -> None:
        import backend.models.decision_workflow  # noqa: F401

        await init_db()
        try:
            orchestrator_result = await orchestrator_service.run()
            logger.info(
                "Orchestrator startup run complete - %s decision cards generated",
                len(orchestrator_result.cards),
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Orchestrator startup warmup failed: %s", exc)
        logger.info("%s started successfully at http://127.0.0.1:8000", settings.APP_NAME)

    return app


app = create_app()
