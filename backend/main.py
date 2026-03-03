from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from config import get_settings
from routers import appointments, auth, patients, payments, reports, session_notes, config

settings = get_settings()

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.backend_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["root"])
def root():
    return RedirectResponse(url="/docs")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)


@app.get("/health", tags=["health"])
def health_check():
    return {"status": "ok"}

_BASE_DIR = Path(__file__).resolve().parent
app.mount("/app", StaticFiles(directory=str(_BASE_DIR / "frontend"), html=True), name="app")
# Route /console to the working local UI to avoid CDN/script blocking in some environments
app.mount("/console", StaticFiles(directory=str(_BASE_DIR / "frontend"), html=True), name="console")

app.include_router(auth.router)
app.include_router(patients.router)
app.include_router(appointments.router)
app.include_router(session_notes.router)
app.include_router(payments.router)
app.include_router(reports.router)
app.include_router(config.router)

