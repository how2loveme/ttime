"""Hot backup of the app data directory.

Runs inside the application image with /data mounted read-only and the
backup destination mounted at /backup. SQLite databases are copied through
the SQLite backup API so each snapshot is consistent while the app keeps
serving requests. Everything else (media uploads, Chroma segment files) is
copied file-by-file.
"""
import json
import os
import re
import shutil
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path(os.environ.get("BACKUP_DATA_DIR", "/data"))
BACKUP_ROOT = Path(os.environ.get("BACKUP_DIR", "/backup"))
KEEP = int(os.environ.get("BACKUP_KEEP", "3"))
SNAPSHOT_RE = re.compile(r"^\d{8}-\d{6}$")


def _backup_sqlite(source_path, dest_path):
    source = sqlite3.connect(f"file:{source_path}?mode=ro", uri=True)
    try:
        dest = sqlite3.connect(dest_path)
        try:
            source.backup(dest)
        finally:
            dest.close()
    finally:
        source.close()


def _is_journal_sidecar(path):
    # -wal/-shm/-journal files belong to a live database; the backup API
    # snapshot already includes their contents, so copying them would only
    # risk pairing a stale journal with a restored database.
    return path.name.endswith(("-wal", "-shm", "-journal"))


def _copy_entry(source, dest):
    if source.is_dir():
        dest.mkdir(parents=True, exist_ok=True)
        for child in source.iterdir():
            if not _is_journal_sidecar(child):
                _copy_entry(child, dest / child.name)
    elif _is_journal_sidecar(source):
        return
    elif source.suffix == ".sqlite3":
        dest.parent.mkdir(parents=True, exist_ok=True)
        _backup_sqlite(source, dest)
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, dest)


def _prune(root):
    snapshots = sorted(
        (p for p in root.iterdir() if p.is_dir() and SNAPSHOT_RE.match(p.name)),
        reverse=True,
    )
    for stale in snapshots[KEEP:]:
        shutil.rmtree(stale)


def main():
    stamp = time.strftime("%Y%m%d-%H%M%S")
    snapshot = BACKUP_ROOT / stamp
    snapshot.mkdir(parents=True)

    if not DATA_DIR.is_dir():
        print(f"ERROR: data dir not found: {DATA_DIR}", file=sys.stderr)
        return 1

    copied = 0
    for entry in DATA_DIR.iterdir():
        if entry.name == "backup":
            continue
        _copy_entry(entry, snapshot / entry.name)
        copied += 1
    if copied == 0:
        print(f"ERROR: nothing to back up under {DATA_DIR}", file=sys.stderr)
        return 1

    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "data_dir": str(DATA_DIR),
        "entries": sorted(p.name for p in DATA_DIR.iterdir()),
    }
    (snapshot / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2)
    )

    _prune(BACKUP_ROOT)

    total = sum(f.stat().st_size for f in snapshot.rglob("*") if f.is_file())
    print(f"backup ok: {snapshot} ({total / 1e6:.1f} MB, keep={KEEP})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
