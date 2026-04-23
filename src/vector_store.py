import hashlib
import os
from typing import Optional, List

import chromadb
from chromadb.config import Settings
from langchain.docstore.document import Document as LangchainDocument
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
import requests

from src.config import config


class OpenAIEmbeddingsWrapper:
    """Simple wrapper for OpenAI embeddings using requests directly."""

    def __init__(self, model: str, api_key: str, base_url: str):
        self.model = model
        self.api_key = api_key
        self.base_url = base_url.rstrip('/')

    def _make_request(self, input_texts: List[str]) -> List[List[float]]:
        """Make embedding request using requests."""
        url = f"{self.base_url}/embeddings"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        data = {
            "model": self.model,
            "input": input_texts
        }

        response = requests.post(url, headers=headers, json=data, timeout=60)
        response.raise_for_status()
        result = response.json()
        return [item["embedding"] for item in result["data"]]

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Embed a list of documents."""
        return self._make_request(texts)

    def embed_query(self, text: str) -> List[float]:
        """Embed a single query."""
        return self._make_request([text])[0]

    def __call__(self, text: str) -> List[float]:
        """Allow usage as a callable for LangChain compatibility."""
        return self.embed_query(text)


class VectorStore:
    """Handles vector storage and retrieval using ChromaDB."""

    _instance = None
    _client = None
    _vectorstore = None
    _embeddings = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialize()
        return cls._instance

    def _initialize(self):
        self._client = chromadb.PersistentClient(
            path=config.chroma_dir,
            settings=Settings(anonymized_telemetry=False)
        )
        self._embeddings = OpenAIEmbeddingsWrapper(
            model=config.embedding_model,
            api_key=config.openai_api_key,
            base_url=config.openai_base_url
        )
        self._vectorstore = Chroma(
            client=self._client,
            collection_name="documents",
            embedding_function=self._embeddings
        )

    @property
    def vectorstore(self) -> Chroma:
        return self._vectorstore

    @property
    def client(self):
        return self._client

    def chunk_text(self, text: str) -> list[str]:
        """Split text into chunks."""
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.chunk_size,
            chunk_overlap=config.chunk_overlap,
            length_function=len,
        )
        return text_splitter.split_text(text)

    def add_document(
        self,
        resource_id: str,
        resource_name: str,
        resource_type: str,
        text: str,
        created_at: str
    ) -> int:
        """Add a document to the vector store. Returns number of chunks added."""
        chunks = self.chunk_text(text)

        docs = []
        ids = []

        for i, chunk in enumerate(chunks):
            doc = LangchainDocument(
                page_content=chunk,
                metadata={
                    "resource_id": resource_id,
                    "resource_name": resource_name,
                    "resource_type": resource_type,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "created_at": created_at
                }
            )
            docs.append(doc)
            chunk_id = f"{resource_id}_{i}_{hashlib.md5(chunk[:100].encode()).hexdigest()[:8]}"
            ids.append(chunk_id)

        if docs:
            self._vectorstore.add_documents(docs, ids=ids)

        return len(chunks)

    def delete_by_resource_id(self, resource_id: str):
        """Delete all chunks for a given resource."""
        try:
            self._client.delete_collection("documents")
            self._vectorstore = Chroma(
                client=self._client,
                collection_name="documents",
                embedding_function=self._embeddings
            )
        except Exception:
            pass

    def similarity_search(
        self,
        query: str,
        resource_ids: Optional[list[str]] = None,
        top_k: int = None
    ) -> list[dict]:
        """Search for similar documents."""
        if top_k is None:
            top_k = config.top_k

        if resource_ids:
            # Filter by resource_ids using where clause
            results = self._vectorstore.similarity_search_with_score(
                query,
                k=top_k,
                filter={"resource_id": {"$in": resource_ids}}
            )
        else:
            results = self._vectorstore.similarity_search_with_score(
                query,
                k=top_k
            )

        return [
            {
                "content": doc.page_content,
                "metadata": doc.metadata,
                "score": float(score)
            }
            for doc, score in results
        ]

    def get_collection_info(self) -> dict:
        """Get information about the collection."""
        try:
            collection = self._client.get_collection("documents")
            return {
                "name": collection.name,
                "count": collection.count()
            }
        except Exception:
            return {"name": "documents", "count": 0}


vector_store = VectorStore()
