"""Append-only record of every delete the app attempts.

Each line in ``~/Orphanaut/audit.log`` is one JSON object, so the file can be
read with ``jq`` or loaded into a spreadsheet. Nothing secret is written: only
the cloud, account, resource identity and the outcome. Set ORPHANAUT_AUDIT_LOG
to write somewhere else.
"""

from __future__ import annotations

import getpass
import json
import os
import socket
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from orphanaut import __version__
from orphanaut.models import CloudResource

_LOCK = threading.Lock()


def audit_path() -> Path:
    override = os.environ.get("ORPHANAUT_AUDIT_LOG", "").strip()
    return Path(override) if override else Path.home() / "Orphanaut" / "audit.log"


def _local_user() -> str:
    try:
        return getpass.getuser()
    except Exception:  # noqa: BLE001 - no user name is not worth failing a delete over
        return ""


def record(event: str, resource: CloudResource, account_id: str = "",
           error: str = "", **fields: Any) -> None:
    """Write one audit line. Never raises: a full disk must not block a delete report."""
    entry = {
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "event": event,
        "app_version": __version__,
        "local_user": _local_user(),
        "host": socket.gethostname(),
        "cloud": resource.provider.value,
        "account": account_id,
        "region": resource.region,
        "service": resource.service,
        "type": resource.resource_type,
        "id": resource.resource_id,
        "name": resource.name,
        **fields,
    }
    if error:
        entry["error"] = error
    try:
        path = audit_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with _LOCK, open(path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
    except OSError:
        pass
