"""Opt-in local evidence for rejected SQL. Never log SQL or provider/driver exceptions."""
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from datetime import datetime, timezone

import sqlglot

from app.core.config import BACKEND_DIR

PROJECT_ROOT = BACKEND_DIR.parent


def _protect_directory(directory):
    if os.name == "nt":
        identity = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"],
                                           text=True, stderr=subprocess.DEVNULL, timeout=5)
        sid = next(csv.reader(identity.splitlines()))[1]
        if not re.fullmatch(r"S-\d+(?:-\d+)+", sid):
            raise PermissionError("Cannot establish diagnostic directory owner")
        # This is a fresh empty directory: remove inherited access before creating evidence.
        subprocess.run(["icacls", str(directory), "/inheritance:r", "/grant:r",
                        "*" + sid + ":(OI)(CI)F", "*S-1-5-18:(OI)(CI)F"],
                       check=True, capture_output=True, timeout=5)
    else:
        directory.chmod(0o700)


def capture_rejection(settings, request_id, section_id, section_title, stage, sql, schema, rejection):
    if not settings.sql_rejection_diagnostics:
        return None
    secrets = sorted({getattr(settings, name).get_secret_value() for name in (
        "qwen_api_key", "app_db_password", "demo_db_password", "demo_seed_password", "mysql_admin_password"
    )} - {""}, key=len, reverse=True)

    def scrub(value):
        if isinstance(value, str):
            for secret in secrets:
                value = value.replace(secret, "<REDACTED>")
            value = re.sub(r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b",
                           "<REDACTED>", value)
            return re.sub(r"\b[a-zA-Z][a-zA-Z0-9+.-]*://[^\s'\"<>]+", "<REDACTED_URL>", value)
        if isinstance(value, dict):
            return {key: scrub(item) for key, item in value.items()}
        return value

    sanitized = scrub(sql)
    candidate = sanitized[:12000]
    payload = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "request_id": scrub(request_id), "section_id": scrub(section_id),
        "section_title": scrub(section_title), "stage": stage,
        "rejection": rejection.diagnostic, "sqlglot_version": sqlglot.__version__,
        "candidate_sql": candidate, "candidate_sql_sha256": hashlib.sha256(candidate.encode()).hexdigest(),
        "original_length": len(sql), "redacted": sanitized != sql, "truncated": len(sanitized) > 12000,
        "replay_exact": sanitized == sql and len(sql) <= 12000,
        # Names/types are sufficient for qualification replay; omit comments, questions and result rows.
        "schema": scrub({"database_name": schema.database_name,
                         "tables": {table.name: {column.name: column.data_type for column in table.columns}
                                    for table in schema.tables}}),
    }
    runtime = PROJECT_ROOT / "database" / "runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="sql-rejection-", dir=runtime))
    target = directory / "rejection.json"
    subprocess.run(["git", "check-ignore", "--quiet", "--", str(target)], cwd=PROJECT_ROOT,
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
    _protect_directory(directory)
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        json.dump(payload, output, ensure_ascii=False, indent=2)
    return target
