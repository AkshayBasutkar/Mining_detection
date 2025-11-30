import shutil
import uuid
from pathlib import Path
from typing import Dict

from fastapi import HTTPException

from .config import settings


class JobStorage:
    """Basic filesystem helper to organize per-job workspaces."""

    def __init__(self) -> None:
        self.root = settings.TEMP_DIR
        self.root.mkdir(parents=True, exist_ok=True)

    def create_job_dir(self, job_id: str | None = None) -> Path:
        job_id = job_id or str(uuid.uuid4())
        job_dir = self.root / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        (job_dir / "uploads").mkdir(exist_ok=True)
        (job_dir / "exports").mkdir(exist_ok=True)
        return job_dir

    def cleanup_job(self, job_id: str) -> None:
        job_dir = self.root / job_id
        if job_dir.exists():
            shutil.rmtree(job_dir, ignore_errors=True)

    def ensure_file_exists(self, file_path: Path) -> Path:
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Requested file not found")
        return file_path


storage = JobStorage()


class UploadRegistry:
    """In-memory registry that maps file IDs to metadata."""

    def __init__(self) -> None:
        self._registry: Dict[str, Dict] = {}

    def add(self, metadata: Dict) -> str:
        file_id = metadata.get("file_id") or str(uuid.uuid4())
        metadata["file_id"] = file_id
        self._registry[file_id] = metadata
        return file_id

    def get(self, file_id: str) -> Dict:
        if file_id not in self._registry:
            raise HTTPException(status_code=404, detail="Unknown file identifier")
        return self._registry[file_id]


upload_registry = UploadRegistry()

