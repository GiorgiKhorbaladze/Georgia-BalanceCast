"""Content-addressed local store for raw source documents with a JSON manifest.

* Documents are stored by SHA-256; identical bytes are stored once.
* Every ingest guarantees that the cached file exists AND matches its digest,
  also for "unchanged" documents (fresh clone with committed manifest, cache
  loss or corruption) - files are (re)written atomically.
* The manifest keeps, per document key, every observed content version and every
  observed URL with first/last-seen times and the source metadata seen with it.
  A URL change without a content change is recorded as `url_changed`, not as a revision.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from .http import sniff_type


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class RawStore:
    def __init__(self, root: Path, manifest: Path):
        self.root = Path(root)
        self.manifest_path = Path(manifest)
        self.manifest = json.loads(self.manifest_path.read_text()) if self.manifest_path.exists() else {"documents": {}}
        self.migrate_legacy()

    def migrate_legacy(self) -> int:
        """Backfill version-level provenance for entries written by the first (round-0) schema.

        That schema kept `url` and `meta` only at record level, overwritten on each ingest; with a single
        recorded version they are exactly the URL/metadata observed for that version, so they are copied
        and marked `provenance: "backfilled_from_record_level"`. With several versions the per-version
        URL cannot be established and is marked `"legacy_unknown"` - nothing is invented. Record-level
        fields are preserved under `legacy_record`. Idempotent."""
        n = 0
        for rec in self.manifest.get("documents", {}).values():
            versions = rec.get("versions", [])
            legacy = {k: rec[k] for k in ("url", "meta") if k in rec}
            for i, v in enumerate(versions):
                if "provenance" in v:
                    continue
                if "url" in v:  # written by the round-1 schema at observation time
                    v["provenance"] = "observed"
                    n += 1
                    continue
                if legacy and len(versions) == 1:
                    v["url"] = legacy.get("url")
                    v["meta"] = legacy.get("meta", {})
                    v["provenance"] = "backfilled_from_record_level"
                else:
                    v["provenance"] = "legacy_unknown"
                n += 1
            if legacy:
                rec["legacy_record"] = legacy
                for k in legacy:
                    del rec[k]
                rec.setdefault("current_url", legacy.get("url"))
            if rec.get("urls") is None:
                rec["urls"] = []
        return n

    def path_for(self, digest: str, ext: str) -> Path:
        return self.root / digest[:2] / f"{digest}.{ext}"

    def ensure_file(self, digest: str, ext: str, content: bytes) -> str:
        """Make sure the cache holds exactly `content` under `digest`.
        Returns 'present', 'written' or 'repaired' (existing file was corrupt)."""
        if sha256(content) != digest:
            raise ValueError("content does not match digest")
        p = self.path_for(digest, ext)
        state = "written"
        if p.exists():
            if sha256(p.read_bytes()) == digest:
                return "present"
            state = "repaired"
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".tmp-")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(content)
            os.replace(tmp, p)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        return state

    def cached_path(self, digest: str, ext: str) -> Path | None:
        p = self.path_for(digest, ext)
        return p if p.exists() and sha256(p.read_bytes()) == digest else None

    def ingest(self, key: str, url: str, content: bytes, expected: str = "pdf", meta: dict | None = None) -> dict:
        """Record a downloaded document. Returns an event with
        status new | changed | unchanged, url_changed flag and cache state.
        Raises ValueError on unexpected file type (nothing is recorded)."""
        kind = sniff_type(content)
        if kind != expected:
            raise ValueError(f"{url}: expected {expected}, got {kind}")
        digest = sha256(content)
        now = _now()
        rec = self.manifest["documents"].setdefault(key, {"versions": [], "urls": []})
        rec.setdefault("urls", [])
        versions = rec["versions"]
        if versions and versions[-1]["sha256"] == digest:
            versions[-1]["last_seen"] = now
            status = "unchanged"
        else:
            status = "changed" if versions else "new"
            versions.append({"sha256": digest, "size": len(content), "first_seen": now, "last_seen": now,
                             "url": url, "meta": meta or {}, "provenance": "observed"})
        urls = rec["urls"]
        url_changed = bool(urls) and urls[-1]["url"] != url
        if urls and not url_changed:
            urls[-1]["last_seen"] = now
        else:
            urls.append({"url": url, "first_seen": now, "last_seen": now})
        rec["current_url"] = url
        if meta:
            rec["current_meta"] = meta
        cache = self.ensure_file(digest, expected, content)
        return {"key": key, "status": status, "sha256": digest, "url_changed": url_changed, "cache": cache,
                "path": str(self.path_for(digest, expected))}

    def save(self):
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.manifest_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.manifest, ensure_ascii=False, indent=1, sort_keys=True))
        tmp.replace(self.manifest_path)
