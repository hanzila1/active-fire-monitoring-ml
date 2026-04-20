"""
State manager — tracks what was last ingested so every pipeline run
only processes genuinely new data (incremental loading pattern).

Persists a JSON file at STATE_FILE with:
    last_run_utc    : ISO-8601 timestamp of the most recent successful run
    ingested_files  : dict mapping source name → SHA-256 hash of last downloaded bytes
                      so we skip a re-download when the upstream file hasn't changed
"""

import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config import STATE_FILE

log = logging.getLogger(__name__)

_EMPTY_STATE: dict = {
    "last_run_utc": None,
    "ingested_files": {},
}


def load() -> dict:
    if not STATE_FILE.exists():
        log.info("No state file found — treating as first run.")
        return _EMPTY_STATE.copy()
    try:
        with STATE_FILE.open() as f:
            state = json.load(f)
        log.info("State loaded. Last run: %s", state.get("last_run_utc", "never"))
        return state
    except (json.JSONDecodeError, OSError) as exc:
        log.warning("State file unreadable (%s) — resetting.", exc)
        return _EMPTY_STATE.copy()


def save(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    state["last_run_utc"] = datetime.now(timezone.utc).isoformat()
    with STATE_FILE.open("w") as f:
        json.dump(state, f, indent=2)
    log.info("State saved. last_run_utc=%s", state["last_run_utc"])


def compute_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_new(state: dict, source_name: str, content: bytes) -> bool:
    current_hash = compute_hash(content)
    previous_hash = state.get("ingested_files", {}).get(source_name)
    if current_hash == previous_hash:
        log.info("Source '%s' unchanged (hash match) — skipping.", source_name)
        return False
    return True


def mark_ingested(state: dict, source_name: str, content: bytes) -> None:
    state.setdefault("ingested_files", {})[source_name] = compute_hash(content)
