"""SQLite persistence layer for TRUTHGRAPH investigations and challenges."""

import json
import sqlite3
from pathlib import Path
from typing import Optional

from app.config import get_settings
from app.models.schemas import Investigation, InvestigationSummary


def _get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    path = db_path or get_settings().database_path
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Optional[Path] = None) -> None:
    """Create database tables if they do not already exist."""
    with _get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS investigations (
                investigation_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                overall_verdict TEXT NOT NULL,
                input_type TEXT NOT NULL,
                is_demo INTEGER NOT NULL DEFAULT 0,
                payload_json TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS challenges (
                challenge_id TEXT PRIMARY KEY,
                investigation_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                claim_id TEXT,
                challenger_note TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                FOREIGN KEY (investigation_id) REFERENCES investigations (investigation_id)
            )
            """
        )
        conn.commit()


def save_investigation(
    investigation: Investigation, db_path: Optional[Path] = None
) -> None:
    """Insert or update an investigation record in SQLite."""
    init_db(db_path)
    payload_json = investigation.model_dump_json()
    with _get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO investigations (
                investigation_id, created_at, overall_verdict, input_type, is_demo, payload_json
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(investigation_id) DO UPDATE SET
                overall_verdict = excluded.overall_verdict,
                payload_json = excluded.payload_json
            """,
            (
                investigation.investigation_id,
                investigation.created_at,
                investigation.overall_verdict,
                investigation.input.type,
                1 if investigation.is_demo else 0,
                payload_json,
            ),
        )
        conn.commit()


def get_investigation(
    investigation_id: str, db_path: Optional[Path] = None
) -> Optional[Investigation]:
    """Fetch a persisted investigation by ID."""
    init_db(db_path)
    with _get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT payload_json FROM investigations WHERE investigation_id = ?",
            (investigation_id,),
        ).fetchone()
    if row is None:
        return None
    return Investigation.model_validate(json.loads(row["payload_json"]))


def list_investigations(
    limit: int = 20,
    offset: int = 0,
    db_path: Optional[Path] = None,
) -> tuple[list[InvestigationSummary], int]:
    """Return paginated investigation summaries ordered newest-first."""
    init_db(db_path)
    safe_limit = max(1, min(limit, 100))
    safe_offset = max(0, offset)

    with _get_connection(db_path) as conn:
        total_row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM investigations"
        ).fetchone()
        total = int(total_row["cnt"]) if total_row else 0

        rows = conn.execute(
            """
            SELECT investigation_id, created_at, overall_verdict, input_type, is_demo, payload_json
            FROM investigations
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
            """,
            (safe_limit, safe_offset),
        ).fetchall()

    summaries: list[InvestigationSummary] = []
    for row in rows:
        payload = json.loads(row["payload_json"])
        fp = payload.get("mutation_fingerprint") or {}
        versions = payload.get("versions") or []
        raw_text = (payload.get("input") or {}).get("raw_text", "")
        preview = " ".join(raw_text.split())[:110]
        if len(raw_text.strip()) > 110:
            preview += "..."
        summaries.append(
            InvestigationSummary(
                investigation_id=row["investigation_id"],
                created_at=row["created_at"],
                input_type=row["input_type"],
                overall_verdict=row["overall_verdict"],
                mutation_fingerprint=fp.get("signature", "UNKNOWN"),
                total_mutations=int(fp.get("total_mutations", 0)),
                version_count=max(1, len(versions)),
                is_demo=bool(row["is_demo"]),
                preview_text=preview,
            )
        )
    return summaries, total


def save_challenge_row(
    investigation_id: str,
    challenge_id: str,
    created_at: str,
    claim_id: Optional[str],
    challenger_note: str,
    payload_json: str,
    db_path: Optional[Path] = None,
) -> None:
    """Persist an audit row for a submitted challenge."""
    init_db(db_path)
    with _get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO challenges (
                challenge_id, investigation_id, created_at, claim_id, challenger_note, payload_json
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                challenge_id,
                investigation_id,
                created_at,
                claim_id,
                challenger_note,
                payload_json,
            ),
        )
        conn.commit()
