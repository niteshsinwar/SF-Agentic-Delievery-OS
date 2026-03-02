from typing import Any, Generic, Optional, TypeVar
from pydantic import BaseModel

T = TypeVar("T")

class BaseResponse(BaseModel, Generic[T]):
    """Standardized API response body"""
    success: bool
    message: str
    data: Optional[T] = None
    
class ErrorResponse(BaseModel):
    """Standardized API error body"""
    success: bool = False
    error_code: str
    message: str
    details: Optional[Any] = None
