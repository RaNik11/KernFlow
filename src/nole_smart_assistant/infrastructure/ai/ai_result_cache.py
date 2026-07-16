import hashlib
import json
from pathlib import Path
from typing import Any
from datetime import datetime


class AiResultCache:
    """Stores AI extraction results locally by PDF SHA-256 hash."""
    CACHE_VERSION = 1

    def __init__(self, cache_dir: Path) -> None:
        self._cache_dir = cache_dir
        self._cache_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

    def get(
            self,
            pdf_path: Path,
    ) -> dict[str, Any] | None:
        cache_path = self._cache_path(
            pdf_path,
        )

        if not cache_path.exists():
            return None

        try:
            content = cache_path.read_text(
                encoding="utf-8",
            )

            cache = json.loads(
                content,
            )

        except (
                OSError,
                json.JSONDecodeError,
        ):
            return None

        if not isinstance(
                cache,
                dict,
        ):
            return None

        if (
                cache.get("cache_version")
                != self.CACHE_VERSION
        ):
            return None

        result = cache.get(
            "result",
        )

        if not isinstance(
                result,
                dict,
        ):
            return None

        return result

    def set(
            self,
            pdf_path: Path,
            result: dict[str, Any],
    ) -> None:
        cache_path = self._cache_path(
            pdf_path,
        )

        temporary_path = cache_path.with_suffix(
            ".tmp",
        )

        cache = {
            "cache_version": self.CACHE_VERSION,
            "created_at": datetime.now().isoformat(),
            "result": result,
        }

        serialized = json.dumps(
            cache,
            ensure_ascii=False,
            indent=2,
        )

        temporary_path.write_text(
            serialized,
            encoding="utf-8",
        )

        temporary_path.replace(
            cache_path,
        )

    def _cache_path(
        self,
        pdf_path: Path,
    ) -> Path:
        fingerprint = self._calculate_sha256(
            pdf_path,
        )

        return self._cache_dir / f"{fingerprint}.json"

    @staticmethod
    def _calculate_sha256(
        pdf_path: Path,
    ) -> str:
        digest = hashlib.sha256()

        with pdf_path.open("rb") as file:
            for chunk in iter(
                lambda: file.read(1024 * 1024),
                b"",
            ):
                digest.update(chunk)

        return digest.hexdigest()


