"""既出案件の管理。

同じ案件を毎回Claude APIに判定させてコストをかけないよう、
一度判定した案件のURLのみをローカルJSONに記録する。
個人情報は一切保持しない。
"""
from __future__ import annotations

import json
from pathlib import Path


class SeenJobsStore:
    def __init__(self, cache_file: Path) -> None:
        self._cache_file = cache_file
        self._seen_urls: set[str] = self._load()

    def _load(self) -> set[str]:
        if not self._cache_file.exists():
            return set()
        try:
            data = json.loads(self._cache_file.read_text(encoding="utf-8"))
            return set(data.get("seen_urls", []))
        except (json.JSONDecodeError, OSError):
            return set()

    def is_seen(self, url: str) -> bool:
        return url in self._seen_urls

    def mark_seen(self, url: str) -> None:
        self._seen_urls.add(url)

    def save(self) -> None:
        self._cache_file.parent.mkdir(parents=True, exist_ok=True)
        self._cache_file.write_text(
            json.dumps({"seen_urls": sorted(self._seen_urls)}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
