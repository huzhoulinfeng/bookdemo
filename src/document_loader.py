import json
import time
import uuid
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from PyPDF2 import PdfReader

from src.config import config


class DocumentLoader:
    """Handles loading and parsing documents from files or URLs."""

    @staticmethod
    def generate_id() -> str:
        return f"res_{uuid.uuid4().hex[:12]}"

    @staticmethod
    def get_file_extension(filename: str) -> str:
        return Path(filename).suffix.lower()

    @staticmethod
    def is_allowed_file(filename: str) -> bool:
        ext = DocumentLoader.get_file_extension(filename)
        return ext in config.allowed_extensions

    @staticmethod
    def load_file(file_path: str) -> tuple[str, int]:
        """Load text content from a file. Returns (text, page_count)."""
        ext = DocumentLoader.get_file_extension(file_path)

        if ext == ".pdf":
            return DocumentLoader._load_pdf(file_path)
        elif ext == ".docx":
            return DocumentLoader._load_docx(file_path)
        elif ext == ".txt":
            return DocumentLoader._load_txt(file_path)
        else:
            raise ValueError(f"Unsupported file format: {ext}")

    @staticmethod
    def _load_pdf(file_path: str) -> tuple[str, int]:
        reader = PdfReader(file_path)
        text_parts = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                text_parts.append(text)
        full_text = "\n\n".join(text_parts)
        return full_text, len(reader.pages)

    @staticmethod
    def _load_docx(file_path: str) -> tuple[str, int]:
        from docx import Document
        doc = Document(file_path)
        text_parts = []
        for para in doc.paragraphs:
            if para.text.strip():
                text_parts.append(para.text)
        # Also extract tables
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    text_parts.append(row_text)
        full_text = "\n\n".join(text_parts)
        return full_text, len(doc.paragraphs)

    @staticmethod
    def _load_txt(file_path: str) -> tuple[str, int]:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        lines = content.split("\n")
        return content, len(lines)

    @staticmethod
    def fetch_url(url: str) -> tuple[str, str]:
        """Fetch content from URL. Returns (title, text)."""
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
            }
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            response.encoding = response.apparent_encoding

            soup = BeautifulSoup(response.text, "html.parser")

            # Remove script and style elements
            for tag in soup(["script", "style", "nav", "footer", "header"]):
                tag.decompose()

            # Get title
            title = soup.title.string if soup.title else urlparse(url).netloc

            # Try to find main content
            main_content = None
            for tag in ["article", "main", "div[class*='content']", "div[class*='article']"]:
                main_content = soup.select_one(tag)
                if main_content:
                    break

            if not main_content:
                main_content = soup.body if soup.body else soup

            # Extract text
            text = main_content.get_text(separator="\n", strip=True)
            # Clean up multiple newlines
            import re
            text = re.sub(r"\n{3,}", "\n\n", text)

            return title, text
        except Exception as e:
            raise ValueError(f"Failed to fetch URL: {str(e)}")


class ResourceManager:
    """Manages resource metadata."""

    @staticmethod
    def load_resources() -> dict:
        with open(config.resources_file, "r", encoding="utf-8") as f:
            return json.load(f)

    @staticmethod
    def save_resources(data: dict):
        with open(config.resources_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    @staticmethod
    def get_resource(resource_id: str) -> Optional[dict]:
        data = ResourceManager.load_resources()
        for res in data.get("resources", []):
            if res["id"] == resource_id:
                return res
        return None

    @staticmethod
    def add_resource(
        name: str,
        resource_type: str,
        path: str = None,
        status: str = "processing",
        chunk_count: int = 0
    ) -> dict:
        data = ResourceManager.load_resources()
        resource_id = DocumentLoader.generate_id()

        resource = {
            "id": resource_id,
            "name": name,
            "type": resource_type,
            "path": path,
            "checked": False,
            "status": status,
            "chunk_count": chunk_count,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        }

        data["resources"].append(resource)
        ResourceManager.save_resources(data)

        return resource

    @staticmethod
    def update_resource(resource_id: str, updates: dict) -> Optional[dict]:
        data = ResourceManager.load_resources()
        for i, res in enumerate(data.get("resources", [])):
            if res["id"] == resource_id:
                data["resources"][i].update(updates)
                ResourceManager.save_resources(data)
                return data["resources"][i]
        return None

    @staticmethod
    def delete_resource(resource_id: str) -> bool:
        data = ResourceManager.load_resources()
        original_len = len(data.get("resources", []))
        data["resources"] = [r for r in data.get("resources", []) if r["id"] != resource_id]

        if len(data["resources"]) < original_len:
            ResourceManager.save_resources(data)
            # Delete file if exists
            res = next((r for r in data["resources"] if r["id"] == resource_id), None)
            if res and res.get("path"):
                try:
                    Path(res["path"]).unlink(missing_ok=True)
                except Exception:
                    pass
            return True
        return False

    @staticmethod
    def get_all_resources() -> list:
        data = ResourceManager.load_resources()
        return data.get("resources", [])

    @staticmethod
    def get_checked_resources() -> list:
        data = ResourceManager.load_resources()
        return [r for r in data.get("resources", []) if r.get("checked", False)]
