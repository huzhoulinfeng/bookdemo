import json
import shutil
import threading
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from fastapi import FastAPI, UploadFile, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse, FileResponse
from pydantic import BaseModel
from fastapi.staticfiles import StaticFiles

from src.chat import chat_manager
from src.config import config
from src.document_loader import DocumentLoader, ResourceManager
from src.vector_store import vector_store

app = FastAPI(title="toAuto API", version="1.0.0")

# Mount static files
static_path = Path(__file__).parent.parent / "static"
app.mount("/static", StaticFiles(directory=str(static_path)), name="static")


@app.get("/")
async def root():
    return FileResponse(str(static_path / "index.html"))

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request/Response models
class URLRequest(BaseModel):
    url: str


class ChatRequest(BaseModel):
    message: str
    resource_ids: Optional[list[str]] = None


class ResourceUpdate(BaseModel):
    checked: Optional[bool] = None


# Error handling
class AppError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400):
        self.code = code
        self.message = message
        self.status_code = status_code


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}}
    )


# Health check
@app.get("/api/health")
async def health_check():
    return {
        "status": "ok",
        "chroma_status": "ready" if vector_store.client else "error"
    }


# Resource APIs
@app.get("/api/resources")
async def get_resources():
    """Get all resources."""
    resources = ResourceManager.get_all_resources()
    return {"resources": resources}


@app.post("/api/resources")
async def add_resource(file: UploadFile):
    """Add a file resource."""
    # Validate file extension
    if not DocumentLoader.is_allowed_file(file.filename):
        raise AppError(
            "UNSUPPORTED_FORMAT",
            f"Unsupported file format. Allowed: {', '.join(config.allowed_extensions)}"
        )

    # Read file size
    content = await file.read()
    file_size_mb = len(content) / (1024 * 1024)

    if file_size_mb > config.max_file_size_mb:
        raise AppError(
            "FILE_TOO_LARGE",
            f"File too large. Maximum size: {config.max_file_size_mb}MB"
        )

    # Generate resource
    resource_id = DocumentLoader.generate_id()
    file_ext = DocumentLoader.get_file_extension(file.filename)
    saved_path = Path(config.upload_dir) / f"{resource_id}{file_ext}"

    # Save file
    with open(saved_path, "wb") as f:
        f.write(content)

    # Create resource
    resource = ResourceManager.add_resource(
        name=file.filename,
        resource_type="file",
        path=str(saved_path),
        status="processing"
    )

    # Process in background
    threading.Thread(
        target=_process_document,
        args=(resource["id"], str(saved_path), file_ext, file.filename)
    ).start()

    return resource


@app.post("/api/resources/url")
async def add_url_resource(request: URLRequest):
    """Add a URL resource."""
    url = request.url

    # Validate URL
    try:
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            raise ValueError("Invalid URL")
    except Exception:
        raise AppError("INVALID_URL", "Invalid URL format")

    # Fetch URL content
    try:
        title, text = DocumentLoader.fetch_url(url)
    except Exception as e:
        raise AppError("NETWORK_ERROR", f"Failed to fetch URL: {str(e)}")

    # Generate resource
    resource = ResourceManager.add_resource(
        name=title,
        resource_type="url",
        path=url,
        status="processing"
    )

    # Process in background
    threading.Thread(
        target=_process_url_content,
        args=(resource["id"], title, url, text)
    ).start()

    return resource


def _process_document(resource_id: str, file_path: str, file_ext: str, original_name: str):
    """Process uploaded document in background."""
    try:
        # Load and parse document
        text, _ = DocumentLoader.load_file(file_path)

        if not text or len(text.strip()) < 10:
            ResourceManager.update_resource(resource_id, {"status": "error"})
            return

        # Add to vector store
        resources = ResourceManager.get_all_resources()
        resource = next((r for r in resources if r["id"] == resource_id), None)

        if resource:
            chunk_count = vector_store.add_document(
                resource_id=resource_id,
                resource_name=original_name,
                resource_type="file",
                text=text,
                created_at=resource["created_at"]
            )
            ResourceManager.update_resource(resource_id, {
                "status": "ready",
                "chunk_count": chunk_count
            })
    except Exception as e:
        ResourceManager.update_resource(resource_id, {"status": "error"})
        print(f"Error processing document {resource_id}: {e}")


def _process_url_content(resource_id: str, title: str, url: str, text: str):
    """Process URL content in background."""
    try:
        if not text or len(text.strip()) < 10:
            ResourceManager.update_resource(resource_id, {"status": "error"})
            return

        # Add to vector store
        resources = ResourceManager.get_all_resources()
        resource = next((r for r in resources if r["id"] == resource_id), None)

        if resource:
            chunk_count = vector_store.add_document(
                resource_id=resource_id,
                resource_name=title,
                resource_type="url",
                text=text,
                created_at=resource["created_at"]
            )
            ResourceManager.update_resource(resource_id, {
                "status": "ready",
                "chunk_count": chunk_count
            })
    except Exception as e:
        ResourceManager.update_resource(resource_id, {"status": "error"})
        print(f"Error processing URL {resource_id}: {e}")


@app.patch("/api/resources/{resource_id}")
async def update_resource(resource_id: str, update: ResourceUpdate):
    """Update resource (e.g., checked status)."""
    resource = ResourceManager.get_resource(resource_id)
    if not resource:
        raise AppError("RESOURCE_NOT_FOUND", "Resource not found", 404)

    updates = {}
    if update.checked is not None:
        updates["checked"] = update.checked

    if updates:
        updated = ResourceManager.update_resource(resource_id, updates)
        return updated

    return resource


@app.delete("/api/resources/{resource_id}")
async def delete_resource(resource_id: str):
    """Delete a resource."""
    resource = ResourceManager.get_resource(resource_id)
    if not resource:
        raise AppError("RESOURCE_NOT_FOUND", "Resource not found", 404)

    # Delete from vector store
    vector_store.delete_by_resource_id(resource_id)

    # Delete metadata
    ResourceManager.delete_resource(resource_id)

    return {"success": True}


# Chat API
@app.post("/api/chat")
async def chat(request: ChatRequest):
    """Send a chat message and stream the response."""
    if not request.message.strip():
        raise AppError("EMPTY_MESSAGE", "Message cannot be empty")

    resource_ids = request.resource_ids

    # If no specific resource_ids, use checked resources
    if not resource_ids:
        checked_resources = ResourceManager.get_checked_resources()
        resource_ids = [r["id"] for r in checked_resources if r.get("status") == "ready"]

    async def event_generator():
        sources = []
        first_chunk = True

        try:
            for content, retrieved_sources in chat_manager.chat_stream(
                message=request.message,
                resource_ids=resource_ids
            ):
                if first_chunk and content:
                    first_chunk = False

                if not sources and retrieved_sources:
                    sources = retrieved_sources

                if content:
                    yield f"event: message\ndata: {json.dumps({'content': content})}\n\n"

            # Send sources at the end
            if sources:
                sources_data = [
                    {
                        "resource_id": s["metadata"].get("resource_id"),
                        "resource_name": s["metadata"].get("resource_name"),
                        "chunk": s["content"][:200] + "..." if len(s["content"]) > 200 else s["content"],
                        "score": round(s["score"], 4)
                    }
                    for s in sources
                ]
                yield f"event: source\ndata: {json.dumps({'sources': sources_data})}\n\n"

            yield f"event: done\ndata: {json.dumps({})}\n\n"

        except Exception as e:
            yield f"event: error\ndata: {json.dumps({'message': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )
