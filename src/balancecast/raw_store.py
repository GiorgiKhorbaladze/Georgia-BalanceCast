"""Content-addressed local store for raw source documents with a JSON manifest.

* Documents are stored by SHA-256; identical bytes are never stored twice.
* The manifest records every observed (url -> hash) version with timestamps, so
  that changed and newly published documents are detected, and older versions
  are retained.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from .http import sniff_type


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class RawStore:
    def __init__(self, root: Path, manifest: Path):
        self.root = Path(root)
        self.manifest_path = Path(manifest)
        self.manifest = json.loads(self.manifest_path.read_text()) if self.manifest_path.exists() else {"documents": {}}

    def path_for(self, digest: str, ext: str) -> Path:
        return self.root / digest[:2] / f"{digest}.{ext}"

    def ingest(self, key: str, url: str, content: bytes, expected: str = "pdf", meta: dict | None = None) -> dict:
        """Record a downloaded document. Returns an event dict with status
        new | changed | unchanged. Raises ValueError on unexpected file type."""
        kind = sniff_type(content)
        if kind != expected:
            raise ValueError(f"{url}: expected {expected}, got {kind}")
        digest = sha256(content)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        rec = self.manifest["documents"].setdefault(key, {"url": url, "versions": []})
        versions = rec["versions"]
        if versions and versions[-1]["sha256"] == digest:
            versions[-1]["last_seen"] = now
            status = "unchanged"
        else:
            status = "changed" if versions else "new"
            versions.append({"sha256": digest, "size": len(content), "first_seen": now, "last_seen": now})
            p = self.path_for(digest, expected)
            if not p.exists():
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(content)
        rec["url"] = url
        if meta:
            rec["meta"] = meta
        return {"key": key, "status": status, "sha256": digest}

    def save(self):
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.manifest_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.manifest, ensure_ascii=False, indent=1, sort_keys=True))
        tmp.replace(self.manifest_path)
