"""FastAPI application entrypoint."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.routers import theatres_router
from app.core.exceptions import AppError

app = FastAPI(title="Ticket Booking System API")


@app.exception_handler(AppError)
def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    """Serialize domain AppError exceptions into the standard error contract."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.to_detail()},
    )


app.include_router(theatres_router)


@app.get("/")
def main() -> dict[str, str]:
    """Health/root endpoint."""
    return {"message": "Hello World"}
