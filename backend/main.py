import time
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from core.config import settings
from core.exceptions import WorkspaceNotFoundError, ProjectNotFoundError, InvalidProjectConfigurationError
from core.logger import logger, api_logger, set_request_id
from schemas.common import ErrorResponse
from api.router import api_router

app = FastAPI(title=settings.PROJECT_NAME)

# Setup CORS for the frontend React app (running typically on port 5173 or similar)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict this heavily!
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    """Middleware to add request ID and log all requests."""
    # Generate and set request ID
    request_id = set_request_id()

    # Log incoming request
    start_time = time.perf_counter()
    api_logger.info(
        f"Request started: {request.method} {request.url.path}",
        method=request.method,
        path=request.url.path,
        query=str(request.query_params) if request.query_params else None,
    )

    try:
        response = await call_next(request)
        duration = (time.perf_counter() - start_time) * 1000

        # Log response
        api_logger.info(
            f"Request completed: {request.method} {request.url.path}",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=round(duration, 2),
        )

        # Add request ID to response headers
        response.headers["X-Request-ID"] = request_id
        return response

    except Exception as e:
        duration = (time.perf_counter() - start_time) * 1000
        api_logger.error(
            f"Request failed: {request.method} {request.url.path}",
            exc_info=True,
            method=request.method,
            path=request.url.path,
            duration_ms=round(duration, 2),
            error=str(e),
        )
        raise


# Exception Handlers
@app.exception_handler(WorkspaceNotFoundError)
@app.exception_handler(ProjectNotFoundError)
@app.exception_handler(InvalidProjectConfigurationError)
async def domain_exception_handler(request: Request, exc: Exception):
    api_logger.warning(
        f"Domain exception: {exc.__class__.__name__}",
        error_code=exc.__class__.__name__,
        detail=exc.detail,
        path=request.url.path,
    )
    error_response = ErrorResponse(
        success=False,
        error_code=exc.__class__.__name__,
        message=exc.detail
    )
    return JSONResponse(status_code=exc.status_code, content=error_response.model_dump())


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler for unexpected errors."""
    api_logger.error(
        f"Unhandled exception: {exc.__class__.__name__}",
        exc_info=True,
        path=request.url.path,
        error=str(exc),
    )
    error_response = ErrorResponse(
        success=False,
        error_code="InternalServerError",
        message="An unexpected error occurred"
    )
    return JSONResponse(status_code=500, content=error_response.model_dump())


# Include the main router under the /api prefix
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.on_event("startup")
async def startup_event():
    """Initialize database and log application startup."""
    # Initialize database tables
    from services.database import init_db
    try:
        await init_db()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Database initialization failed: {e}", exc_info=True)

    logger.info(
        f"Starting {settings.PROJECT_NAME}",
        api_prefix=settings.API_V1_STR,
    )


@app.on_event("shutdown")
async def shutdown_event():
    """Log application shutdown."""
    logger.info(f"Shutting down {settings.PROJECT_NAME}")


@app.get("/")
def read_root():
    return {"message": "Welcome to SF Agentic Delivery OS"}
