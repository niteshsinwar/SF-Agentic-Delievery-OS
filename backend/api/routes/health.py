from fastapi import APIRouter
from schemas.common import BaseResponse

router = APIRouter()

@router.get("/health", response_model=BaseResponse[str])
async def health_check():
    """
    Standard health check endpoint to verify the API is running
    """
    return BaseResponse(
        success=True,
        message="API is healthy and running",
        data="OK"
    )
