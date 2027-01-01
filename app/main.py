from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from fastapi import HTTPException
from app.db.session import engine

from fastapi import FastAPI

from app.analytics.runtime import lifespan

app = FastAPI(
    lifespan=lifespan,
    title="ICT Maintenance Management System",
    description="Intelligent Proactive ICT Maintenance Backend",
    version="1.0.0"
)


@app.get("/")
def home():
    return {
        "message": "ICT Maintenance Backend is running",
        "status": "success"
    }


@app.get("/health")
def health_check():

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

    except SQLAlchemyError:

        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )

    return {
        "status": "healthy",
        "service": "ICT Maintenance Backend",
        "database": "connected"
    }


from app.api.v1.auth import router as auth_router

app.include_router(
    auth_router,
    prefix="/api/v1"
)


from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request, exc):

    errors = [
        {
            "loc": error["loc"],
            "msg": error["msg"],
            "type": error["type"]
        }
        for error in exc.errors()
    ]

    return JSONResponse(
        status_code=422,
        content={"detail": errors}
    )


from app.api.v1.users import router as users_router

app.include_router(
    users_router,
    prefix="/api/v1"
)


from app.api.v1.assets import router as assets_router

app.include_router(
    assets_router,
    prefix="/api/v1"
)


from app.api.v1.agents import router as agents_router

app.include_router(
    agents_router,
    prefix="/api/v1"
)


from app.api.v1.telemetry import router as telemetry_router

app.include_router(
    telemetry_router,
    prefix="/api/v1"
)


from app.api.v1.incidents import router as incidents_router

app.include_router(
    incidents_router,
    prefix="/api/v1"
)


from app.api.v1.tasks import router as tasks_router

app.include_router(
    tasks_router,
    prefix="/api/v1"
)


from app.api.v1.risk import router as risk_router

app.include_router(
    risk_router,
    prefix="/api/v1"
)


from app.api.v1.reports import router as reports_router

app.include_router(
    reports_router,
    prefix="/api/v1"
)


from app.api.v1.registrations import router as registrations_router

app.include_router(
    registrations_router,
    prefix="/api/v1"
)


# Serve the compiled React application on the same origin as the API.
# Source-only development and backend tests work without the build directory.
from pathlib import Path
from fastapi.staticfiles import StaticFiles

frontend_dist = Path(__file__).resolve().parent / "web_dist"
if (frontend_dist / "index.html").is_file():
    app.mount("/app", StaticFiles(directory=frontend_dist, html=True), name="frontend")
