"""Caché de respuestas en disco, indexada por MD5 de todo lo que determina la salida."""

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path


def cache_key(*parts) -> str:
    payload = json.dumps(parts, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.md5(payload.encode("utf-8")).hexdigest()


class ResponseCache:
    def __init__(self, cache_dir: Path, enabled: bool, ttl_s: int = 0):
        self.cache_dir = cache_dir
        self.enabled = enabled
        self.ttl_s = ttl_s  # 0 = sin vencimiento; si no, edad máxima de la entrada (fecha del archivo)

    def _path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json"

    def get(self, key: str) -> dict | None:
        if not self.enabled:
            return None
        path = self._path(key)
        try:
            if self.ttl_s > 0 and time.time() - path.stat().st_mtime > self.ttl_s:
                return None
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return value if isinstance(value, dict) else None

    def set(self, key: str, value: dict) -> None:
        if not self.enabled:
            return
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        # Escritura atómica: un lector concurrente nunca ve un archivo a medio escribir.
        fd, tmp = tempfile.mkstemp(dir=self.cache_dir, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False)
        os.replace(tmp, self._path(key))
