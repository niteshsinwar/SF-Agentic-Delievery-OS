from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from core.enums import FileCategory

class FileMetadata(BaseModel):
    """
    Metadata about a single file in the workspace
    """
    filename: str = Field(..., description="The name of the file")
    category: FileCategory = Field(..., description="Whether it's an input or output file")
    size_bytes: int = Field(0, description="Size of the file in bytes")
    last_modified: Optional[datetime] = None

class FileUploadResponse(BaseModel):
    """
    Response returned after successfully uploading files
    """
    message: str
    files: List[FileMetadata]

class StageFiles(BaseModel):
    """
    All files categorized for a specific stage
    """
    inputFiles: List[FileMetadata] = Field(default_factory=list)
    outputFiles: List[FileMetadata] = Field(default_factory=list)
