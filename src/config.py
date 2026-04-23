import json
import os
from pathlib import Path

class Config:
    _instance = None
    _config = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_config()
        return cls._instance

    def _load_config(self):
        config_path = Path(__file__).parent.parent / "config.json"
        with open(config_path, "r", encoding="utf-8") as f:
            self._config = json.load(f)

        # Override with environment variables if set
        env_mappings = {
            "OPENAI_API_KEY": "openai_api_key",
            "OPENAI_BASE_URL": "openai_base_url",
            "OPENAI_MODEL": "openai_model",
            "EMBEDDING_MODEL": "embedding_model",
        }
        for env_key, config_key in env_mappings.items():
            if env_key in os.environ:
                self._config[config_key] = os.environ[env_key]

        # Ensure directories exist
        for dir_key in ["upload_dir", "chroma_dir", "data_dir"]:
            Path(self._config[dir_key]).mkdir(parents=True, exist_ok=True)

        # Initialize resources file if not exists
        resources_file = Path(self._config["resources_file"])
        if not resources_file.exists():
            resources_file.parent.mkdir(parents=True, exist_ok=True)
            with open(resources_file, "w", encoding="utf-8") as f:
                json.dump({"resources": []}, f, ensure_ascii=False, indent=2)

    def get(self, key: str, default=None):
        return self._config.get(key, default)

    def __getitem__(self, key: str):
        return self._config[key]

    @property
    def openai_api_key(self) -> str:
        return self._config["openai_api_key"]

    @property
    def openai_base_url(self) -> str:
        return self._config["openai_base_url"]

    @property
    def openai_model(self) -> str:
        return self._config["openai_model"]

    @property
    def embedding_model(self) -> str:
        return self._config["embedding_model"]

    @property
    def chunk_size(self) -> int:
        return self._config["chunk_size"]

    @property
    def chunk_overlap(self) -> int:
        return self._config["chunk_overlap"]

    @property
    def top_k(self) -> int:
        return self._config["top_k"]

    @property
    def max_file_size_mb(self) -> int:
        return self._config["max_file_size_mb"]

    @property
    def allowed_extensions(self) -> list:
        return self._config["allowed_extensions"]

    @property
    def upload_dir(self) -> str:
        return self._config["upload_dir"]

    @property
    def chroma_dir(self) -> str:
        return self._config["chroma_dir"]

    @property
    def resources_file(self) -> str:
        return self._config["resources_file"]


config = Config()
