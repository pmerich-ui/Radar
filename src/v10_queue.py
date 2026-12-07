"""Portable V10 queue compatible with existing Val Town rows.

Use a private durable database path. Never commit live database rows to a
public repository. This queue is restricted to local production work; it must
not be used to retry external publication requests.
"""
import hashlib
import json
import re
import sqlite3
from pathlib import Path


LOCAL_JOB = re.compile(r"v10-(?:awin-offer-research|product-render|image-render|video-render|technical-qa)-[a-zA-Z0-9_-]+\Z")
SCHEMA = """CREATE TABLE IF NOT EXISTS v10_production_jobs (
 id TEXT PRIMARY KEY, status TEXT NOT NULL DEFAULT 'pending'
 CHECK(status IN ('pending','running','done','failed')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, lease_until TEXT,
 attempts INTEGER NOT NULL DEFAULT 0, owner TEXT)"""


def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.execute(SCHEMA)
    db.execute("CREATE TABLE IF NOT EXISTS v10_job_receipts (job_id TEXT PRIMARY KEY, evidence_sha256 TEXT NOT NULL, completed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
    db.commit()
    return db


def enqueue(db, job_id):
    if not LOCAL_JOB.fullmatch(job_id):
        raise ValueError("LOCAL_PRODUCTION_JOB_REQUIRED")
    with db:
        return db.execute("INSERT OR IGNORE INTO v10_production_jobs(id) VALUES (?)", (job_id,)).rowcount == 1


def claim(db, job_id, owner, minutes=30):
    if not LOCAL_JOB.fullmatch(job_id) or not owner or not 1 <= minutes <= 60:
        raise ValueError("INVALID_CLAIM")
    with db:
        return db.execute("""UPDATE v10_production_jobs SET status='running', owner=?,
            lease_until=datetime('now', ?), attempts=attempts+1
            WHERE id=? AND status='pending' AND attempts < 3""", (owner, f"+{minutes} minutes", job_id)).rowcount == 1


def complete(db, job_id, owner, evidence_file):
    """Commit a receipt only for a real local evidence file and valid lease.

    This proves file existence and identity, not creative/rights approval.
    """
    p = Path(evidence_file)
    if not LOCAL_JOB.fullmatch(job_id) or not p.is_file() or not p.stat().st_size:
        raise ValueError("EVIDENCE_REQUIRED")
    receipt = json.loads(p.read_text(encoding="utf-8"))
    if receipt.get("job_id") != job_id or receipt.get("status") != "COMPLETED" or not isinstance(receipt.get("evidence"), dict) or not receipt["evidence"]:
        raise ValueError("MATCHING_STRUCTURED_EVIDENCE_REQUIRED")
    evidence = receipt["evidence"]
    if job_id.startswith("v10-awin-offer-research-"):
        if not all(evidence.get(field) for field in ("product_url", "price_chf", "checked_at", "affiliate_evidence", "delivery_evidence")):
            raise ValueError("OFFER_EVIDENCE_REQUIRED")
    else:
        artifact = (p.parent / evidence.get("artifact_file", "")).resolve()
        if not artifact.is_relative_to(p.parent.resolve()) or not artifact.is_file() or not artifact.stat().st_size:
            raise ValueError("ARTIFACT_FILE_REQUIRED")
        if hashlib.sha256(artifact.read_bytes()).hexdigest() != evidence.get("artifact_sha256"):
            raise ValueError("ARTIFACT_HASH_MISMATCH")
    digest = hashlib.sha256(p.read_bytes()).hexdigest()
    with db:
        changed = db.execute("""UPDATE v10_production_jobs SET status='done', lease_until=NULL
            WHERE id=? AND status='running' AND owner=? AND lease_until > CURRENT_TIMESTAMP""", (job_id, owner)).rowcount
        if changed:
            db.execute("INSERT INTO v10_job_receipts(job_id,evidence_sha256) VALUES (?,?)", (job_id, digest))
        return changed == 1


def recover(db):
    """Only known local jobs; skip test jobs and all external publisher jobs."""
    with db:
        rows = db.execute("SELECT id FROM v10_production_jobs WHERE status='running' AND lease_until <= CURRENT_TIMESTAMP").fetchall()
        recovered = 0
        for (job_id,) in rows:
            if LOCAL_JOB.fullmatch(job_id):
                recovered += db.execute("""UPDATE v10_production_jobs SET
                    status=CASE WHEN attempts>=3 THEN 'failed' ELSE 'pending' END,
                    owner=NULL, lease_until=NULL WHERE id=? AND status='running' AND lease_until<=CURRENT_TIMESTAMP""", (job_id,)).rowcount
        return recovered


def import_snapshot(db, snapshot_path):
    data = json.loads(Path(snapshot_path).read_text(encoding="utf-8"))
    tables = [t for t in data["tables"] if t["name"] == "v10_production_jobs"]
    if len(tables) != 1:
        raise ValueError("INVALID_BACKUP")
    # Import into a new empty database only; never overwrite a live queue.
    with db:
        if db.execute("SELECT COUNT(*) FROM v10_production_jobs").fetchone()[0]:
            raise ValueError("DESTINATION_NOT_EMPTY")
        rows = tables[0]["rows"]
        db.executemany("INSERT INTO v10_production_jobs(id,status,created_at,lease_until,attempts,owner) VALUES (?,?,?,?,?,?)",
                       [(r["id"], r["status"], r["created_at"], r["lease_until"], r["attempts"], r["owner"]) for r in rows])
    return len(rows)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Restore V10 backup into a new private SQLite DB")
    parser.add_argument("snapshot")
    parser.add_argument("destination")
    args = parser.parse_args()
    with connect(args.destination) as db:
        print(json.dumps({"imported_rows": import_snapshot(db, args.snapshot), "publication_attempted": False}))
