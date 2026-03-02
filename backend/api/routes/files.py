"""
File Operations API Routes (GitHub-backed)

Handles file upload, download, delete, and list operations.
All files are stored in GitHub under .conveyor/{stage}/{category}/

Frontend expects:
- POST /projects/{id}/stage/{stage}/files - Upload files
- GET /projects/{id}/stage/{stage}/{category}/{filename}/download - Download file
- DELETE /projects/{id}/stage/{stage}/{category}/{filename} - Delete file
- GET /projects/{id}/stage/{stage}/files - List files (implicit in project details)
"""

import base64
from typing import List
from fastapi import APIRouter, HTTPException, UploadFile, File, Path as FastAPIPath
from fastapi.responses import Response

from services.github import get_github_service
from schemas.common import BaseResponse

router = APIRouter()


@router.post(
    "/{project_id}/stage/{stage}/files",
    response_model=BaseResponse
)
async def upload_stage_files(
    project_id: str = FastAPIPath(..., description="Project ID"),
    stage: str = FastAPIPath(..., description="Stage name"),
    files: List[UploadFile] = File(..., description="Files to upload"),
):
    """
    Upload files to a project stage (stored in GitHub).

    Files are saved to .conveyor/{stage}/input/{filename} on the default branch.
    """
    try:
        github = await get_github_service(project_id)

        uploaded_files = []

        for file in files:
            # Read file content
            content = await file.read()

            # Determine if binary or text
            try:
                content_str = content.decode('utf-8')
            except UnicodeDecodeError:
                # Binary file - base64 encode
                content_str = base64.b64encode(content).decode('utf-8')

            # Save directly to GitHub (no DB registration needed)
            github_path = f".conveyor/{stage}/input/{file.filename}"
            await github.save_stage_artifact(
                stage=stage,
                file_name=file.filename,
                content=content_str,
                branch=github.default_branch,
                artifact_type="input"
            )

            uploaded_files.append({
                "filename": file.filename,
                "path": github_path,
                "size": len(content),
                "category": "input"
            })

        return BaseResponse(
            success=True,
            data={"files": uploaded_files},
            message=f"Uploaded {len(uploaded_files)} file(s) successfully"
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/{project_id}/stage/{stage}/{category}/{filename}/download"
)
async def download_file(
    project_id: str = FastAPIPath(..., description="Project ID"),
    stage: str = FastAPIPath(..., description="Stage name"),
    category: str = FastAPIPath(..., description="'input' or 'output'"),
    filename: str = FastAPIPath(..., description="File name"),
):
    """
    Download a file from a project stage.

    Returns the raw file content with appropriate content-type.
    """
    if category not in ["input", "output"]:
        raise HTTPException(status_code=400, detail="Category must be 'input' or 'output'")

    try:
        github = await get_github_service(project_id)

        # Construct path
        path = f".conveyor/{stage}/{category}/{filename}"

        # Get file from GitHub
        file_content = await github.get_file(path, branch=github.default_branch)

        if file_content is None:
            raise HTTPException(status_code=404, detail=f"File not found: {filename}")

        # Determine content type
        content_type = "application/octet-stream"
        if filename.endswith(".md"):
            content_type = "text/markdown"
        elif filename.endswith(".json"):
            content_type = "application/json"
        elif filename.endswith(".txt"):
            content_type = "text/plain"
        elif filename.endswith(".xml"):
            content_type = "application/xml"
        elif filename.endswith(".pdf"):
            content_type = "application/pdf"
        elif filename.endswith((".png", ".jpg", ".jpeg", ".gif")):
            content_type = f"image/{filename.split('.')[-1]}"

        # Return file content
        return Response(
            content=file_content.content.encode() if isinstance(file_content.content, str) else file_content.content,
            media_type=content_type,
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"'
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete(
    "/{project_id}/stage/{stage}/{category}/{filename}",
    response_model=BaseResponse
)
async def delete_file(
    project_id: str = FastAPIPath(..., description="Project ID"),
    stage: str = FastAPIPath(..., description="Stage name"),
    category: str = FastAPIPath(..., description="'input' or 'output'"),
    filename: str = FastAPIPath(..., description="File name"),
):
    """
    Delete a file from a project stage.
    """
    if category not in ["input", "output"]:
        raise HTTPException(status_code=400, detail="Category must be 'input' or 'output'")

    try:
        github = await get_github_service(project_id)

        # Construct path
        path = f".conveyor/{stage}/{category}/{filename}"

        # Get file SHA first (required for deletion)
        file_content = await github.get_file(path, branch=github.default_branch)

        if file_content is None:
            raise HTTPException(status_code=404, detail=f"File not found: {filename}")

        # Delete from GitHub (source of truth - no DB needed)
        await github.delete_file(
            path=path,
            message=f"[Conveyor] Delete {stage} {category}: {filename}",
            branch=github.default_branch,
            sha=file_content.sha
        )

        return BaseResponse(
            success=True,
            data={"deleted": True, "filename": filename},
            message=f"File '{filename}' deleted successfully"
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/{project_id}/stage/{stage}/files",
    response_model=BaseResponse
)
async def list_stage_files(
    project_id: str = FastAPIPath(..., description="Project ID"),
    stage: str = FastAPIPath(..., description="Stage name"),
    category: str = None,
):
    """
    List all files for a project stage.

    Returns both input and output files unless category is specified.
    """
    try:
        github = await get_github_service(project_id)

        files = []
        categories = [category] if category else ["input", "output"]

        for cat in categories:
            try:
                artifacts = await github.get_stage_artifacts(
                    stage=stage,
                    branch=github.default_branch,
                    artifact_type=cat
                )

                for artifact in artifacts:
                    # GitHub tree API returns "blob" for files, contents API returns "file"
                    if artifact.get("type") in ("file", "blob"):
                        # Handle both API formats
                        filename = artifact.get("name") or artifact.get("path", "").split("/")[-1]
                        files.append({
                            "filename": filename,
                            "path": artifact.get("path"),
                            "category": cat,
                            "size": artifact.get("size", 0),
                            "sha": artifact.get("sha")
                        })
            except Exception:
                # Folder may not exist yet
                pass

        return BaseResponse(
            success=True,
            data={"files": files},
            message=f"Found {len(files)} file(s)"
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
