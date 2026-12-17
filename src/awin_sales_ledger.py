"""Encrypted, idempotent Awin commission ledger.

The tracked media branch contains only AES-GCM ciphertext. No Awin transaction
identifiers, customer information, monetary values or tokens are logged or
committed in plaintext.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import sqlite3

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .awin_transaction_report import fetch
from .awin_clickref_attribution import real_attribution

MAGIC = b"DR-AWIN-LEDGER-v1\n"
AAD = b"pmerich-ui/Radar/awin-ledger/v1"
WINDOW_DAYS = 30
LOOKBACK_DAYS = 180


def encryption_key(secret: str) -> bytes:
    if not isinstance(secret, str) or len(secret.strip()) < 20:
        raise ValueError("LEDGER_KEY_MISSING_OR_TOO_SHORT")
    return HKDF(
        algorithm=hashes.SHA256(), length=32,
        salt=b"dealradar-awin-private-state-v1",
        info=AAD,
    ).derive(secret.encode("utf-8"))


def connect(encrypted: bytes | None, key: bytes) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    try:
        if encrypted is not None:
            if not encrypted.startswith(MAGIC) or len(encrypted) < len(MAGIC) + 29:
                raise ValueError("INVALID_LEDGER_FORMAT")
            nonce = encrypted[len(MAGIC):len(MAGIC) + 12]
            payload = encrypted[len(MAGIC) + 12:]
            plain = AESGCM(key).decrypt(nonce, payload, AAD)
            if not plain.startswith(b"SQLite format 3\x00"):
                raise ValueError("INVALID_SQLITE_PAYLOAD")
            db.deserialize(plain)
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("LEDGER_INTEGRITY_FAILED")
        db.execute("""CREATE TABLE IF NOT EXISTS transactions (
            transaction_id TEXT PRIMARY KEY,
            advertiser_id TEXT NOT NULL,
            commission_status TEXT NOT NULL,
            commission_currency TEXT NOT NULL,
            commission_amount TEXT NOT NULL,
            first_seen TEXT NOT NULL,
            last_seen TEXT NOT NULL
        )""")
        db.execute("CREATE TABLE IF NOT EXISTS sale_ids (id TEXT PRIMARY KEY)")
        db.execute("CREATE TABLE IF NOT EXISTS attribution_links (id TEXT PRIMARY KEY, url TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS attribution_summary (id INTEGER PRIMARY KEY CHECK(id=1), summary TEXT NOT NULL)")
        db.execute("""CREATE TABLE IF NOT EXISTS commission_history (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_id TEXT NOT NULL,
            observed_at TEXT NOT NULL,
            commission_status TEXT NOT NULL,
            commission_currency TEXT NOT NULL,
            commission_amount TEXT NOT NULL,
            FOREIGN KEY (transaction_id) REFERENCES transactions(transaction_id)
        )""")
        db.commit()
        return db
    except Exception:
        db.close()
        raise


def seal(db: sqlite3.Connection, key: bytes) -> bytes:
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("LEDGER_INTEGRITY_FAILED")
    nonce = os.urandom(12)
    return MAGIC + nonce + AESGCM(key).encrypt(nonce, db.serialize(), AAD)


def normalize(row: dict) -> tuple[str, str, str, str, str]:
    if not isinstance(row, dict):
        raise ValueError("INVALID_TRANSACTION")
    tx_id = str(row.get("id") or "").strip()
    advertiser = str(row.get("advertiserId") or "").strip()
    status = str(row.get("commissionStatus") or "").strip().lower()
    amount = row.get("commissionAmount")
    if (not tx_id or len(tx_id) > 100 or not tx_id.isascii()
            or len(advertiser) > 30 or (advertiser and not advertiser.isdigit())
            or not status or len(status) > 40 or not status.isascii()
            or not isinstance(amount, dict)):
        raise ValueError("INVALID_TRANSACTION_FIELDS")
    currency = amount.get("currency")
    if not isinstance(currency, str) or len(currency) != 3 or not currency.isascii() or not currency.isalpha():
        raise ValueError("INVALID_COMMISSION_CURRENCY")
    try:
        number = Decimal(str(amount["amount"]))
    except (KeyError, ValueError, TypeError, InvalidOperation):
        raise ValueError("INVALID_COMMISSION_AMOUNT") from None
    if not number.is_finite():
        raise ValueError("INVALID_COMMISSION_AMOUNT")
    return tx_id, advertiser, status, currency.upper(), str(number)


def apply_transactions(db: sqlite3.Connection, rows: list[dict], observed_at: str) -> dict:
    """Commit changed commission states once, preserving first seen and history."""
    if not isinstance(rows, list) or len(rows) > 200000:
        raise ValueError("INVALID_TRANSACTION_BATCH")
    unique: dict[str, tuple] = {}
    sales = {}
    for row in rows:
        entry = normalize(row)
        if entry[0] in unique and unique[entry[0]] != entry:
            raise ValueError("CONFLICTING_DUPLICATE_TRANSACTION")
        sale = str(row.get("type", "")).lower() in {"sale", "mobile sale"}
        if sales.setdefault(entry[0], sale) != sale:
            raise ValueError("CONFLICTING_DUPLICATE_TRANSACTION")
        unique[entry[0]] = entry
    inserted = changed = 0
    with db:
        for tx_id, advertiser, status, currency, amount in unique.values():
            if sales[tx_id]:
                db.execute("INSERT OR IGNORE INTO sale_ids VALUES (?)", (tx_id,))
            else:
                db.execute("DELETE FROM sale_ids WHERE id=?", (tx_id,))
            previous = db.execute(
                "SELECT advertiser_id, commission_status, commission_currency, commission_amount "
                "FROM transactions WHERE transaction_id=?", (tx_id,)
            ).fetchone()
            state = (advertiser, status, currency, amount)
            if previous is None:
                db.execute("INSERT INTO transactions VALUES (?,?,?,?,?,?,?)",
                           (tx_id, advertiser, status, currency, amount, observed_at, observed_at))
                inserted += 1
            elif tuple(previous) != state:
                db.execute(
                    "UPDATE transactions SET advertiser_id=?, commission_status=?, "
                    "commission_currency=?, commission_amount=?, last_seen=? WHERE transaction_id=?",
                    (*state, observed_at, tx_id))
                changed += 1
            else:
                continue
            db.execute(
                "INSERT INTO commission_history "
                "(transaction_id, observed_at, commission_status, commission_currency, commission_amount) "
                "VALUES (?,?,?,?,?)", (tx_id, observed_at, status, currency, amount))
    return {"new": inserted, "updated": changed, "unchanged": len(unique) - inserted - changed}


def merchant_priority(db: sqlite3.Connection) -> list[dict]:
    """Only approved CHF commissions affect ranking; never mix currencies."""
    results: dict[str, dict] = {}
    for advertiser, currency, amount in db.execute(
        "SELECT advertiser_id, commission_currency, commission_amount "
        "FROM transactions WHERE transaction_id IN (SELECT id FROM sale_ids) AND CAST(commission_amount AS REAL)>0 AND commission_status='approved'"):
        if not advertiser or not advertiser.isdigit() or currency != "CHF":
            continue
        item = results.setdefault(advertiser, {"advertiser_id": advertiser, "approved_sales": 0, "approved_commission_chf": Decimal(0)})
        item["approved_sales"] += 1
        item["approved_commission_chf"] += Decimal(amount)
    ordered = sorted(results.values(), key=lambda x: (-x["approved_sales"], -x["approved_commission_chf"], x["advertiser_id"]))
    # Private, runner-local file. Never send amounts or transaction IDs to public logs.
    ranking = [{"advertiser_id": x["advertiser_id"], "approved_sales": x["approved_sales"]} for x in ordered]
    summary = db.execute("SELECT summary FROM attribution_summary WHERE id=1").fetchone()
    if ranking and summary:
        ranking[0]["offer_priority"] = json.loads(summary[0]).get("offer_attributed_approved_chf_transactions", {})
    return ranking


def run(state_path: Path, token: str, publisher: str, now: datetime,
        priority_path: Path | None = None, reader=fetch, key_secret: str | None = None,
        attribution_catalog: Path | None = None) -> dict:
    if not token or not publisher.isdigit():
        raise ValueError("AWIN_CONFIGURATION_MISSING")
    key = encryption_key(key_secret if key_secret is not None else token)
    previous = state_path.read_bytes() if state_path.is_file() else None
    db = connect(previous, key)
    try:
        rows = []
        for offset in range(0, LOOKBACK_DAYS, WINDOW_DAYS):
            start = now - timedelta(days=offset + WINDOW_DAYS)
            end = now - timedelta(days=offset)
            result = reader(publisher, token, start, end)
            if not isinstance(result, list):
                raise ValueError("UNEXPECTED_TRANSACTION_RESPONSE")
            rows.extend(result)
        # Attribution requires recorded Awin transactions, not traffic estimates.
        # The public product catalog contains only approved publisher links.
        attribution = None
        if attribution_catalog is not None:
            catalog = json.loads(Path(attribution_catalog).read_text(encoding="utf-8"))
            if not isinstance(catalog, list):
                raise ValueError("INVALID_ATTRIBUTION_SOURCE")
            with db:
                for item in catalog:
                    if isinstance(item, dict) and item.get("id") and item.get("affiliate_url"):
                        db.execute("INSERT OR REPLACE INTO attribution_links VALUES (?,?)",
                                   (item["id"], item["affiliate_url"]))
            history = [{"id": i, "affiliate_url": url} for i, url in
                       db.execute("SELECT id,url FROM attribution_links")]
            attribution = real_attribution(rows, history)
            with db:
                db.execute("INSERT OR REPLACE INTO attribution_summary VALUES (1,?)", (json.dumps(attribution),))
        outcome = apply_transactions(db, rows, now.astimezone(timezone.utc).isoformat())
        # Counts are safe to disclose; transaction IDs, values and individual
        # merchant information remain encrypted and are never logged.
        observed_180d = len({str(row["id"]) for row in rows if str(row.get("type", "")).lower() in {"sale", "mobile sale"}})
        ledger_transactions = db.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        approved_chf = len({normalize(row)[0] for row in rows
                            if str(row.get("type", "")).lower() in {"sale", "mobile sale"}
                            and str(row.get("commissionStatus", "")).lower() == "approved"
                            and row["commissionAmount"]["currency"] == "CHF"
                            and Decimal(str(row["commissionAmount"]["amount"])) > 0})
        encrypted = seal(db, key)
        priorities = merchant_priority(db)
    finally:
        db.close()
    # Do not alter an existing ledger until ALL API windows, validation and
    # SQLite checks have succeeded.
    state_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = state_path.with_suffix(".tmp")
    try:
        temporary.write_bytes(encrypted)
        os.chmod(temporary, 0o600)
        temporary.replace(state_path)
        if priority_path is not None:
            priority_path.parent.mkdir(parents=True, exist_ok=True)
            priority_path.write_text(json.dumps(priorities), encoding="utf-8")
            os.chmod(priority_path, 0o600)
    finally:
        temporary.unlink(missing_ok=True)
    return {**outcome, "priority_merchants": len(priorities),
            "transactions_observed_180d": observed_180d,
            "ledger_total_transactions": ledger_transactions,
            "approved_chf_transactions": approved_chf,
            "sale_evidence_status": ("AWIN_RECORDED_TRANSACTIONS" if observed_180d
                                     else "NO_AWIN_TRANSACTIONS_OBSERVED_180D"),
            **(attribution if attribution is not None else {})}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True)
    parser.add_argument("--priority-out")
    parser.add_argument("--summary-out")
    parser.add_argument("--attribution-catalog")
    args = parser.parse_args()
    try:
        options = {"key_secret": os.getenv("AWIN_LEDGER_KEY") or None}
        if args.attribution_catalog:
            options["attribution_catalog"] = Path(args.attribution_catalog)
        result = run(
            Path(args.state), os.getenv("AWIN_API_TOKEN", "").strip(),
            os.getenv("AWIN_PUBLISHER_ID", "3142204").strip(),
            datetime.now(timezone.utc),
            Path(args.priority_out) if args.priority_out else None,
            **options,
        )
        if args.summary_out:
            # The optional status export is produced only when requested.
            # Legacy CLI uses and mocked test runners need no extra fields.
            public_aggregate = {"status": "AWIN_LEDGER_ENCRYPTED_SAVED",
                                "transactions_observed_180d": result["transactions_observed_180d"],
                                "approved_chf_transactions": result["approved_chf_transactions"],
                                "attributed_chf_transactions": result.get("attributed_chf_transactions", 0),
                                "attributed_approved_chf_transactions": result.get("attributed_approved_chf_transactions", 0),
                                "channel_attributed_transactions": result.get("channel_attributed_transactions", {}),
                                "channel_approved_transactions": result.get("channel_approved_transactions", {}),
                                "offer_attributed_chf_transactions": result.get("offer_attributed_chf_transactions", {}),
                                "offer_attributed_approved_chf_transactions": result.get("offer_attributed_approved_chf_transactions", {})}
            destination = Path(args.summary_out)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(json.dumps(public_aggregate) + "\n", encoding="utf-8")
        print(json.dumps({"status": "AWIN_LEDGER_ENCRYPTED_SAVED", **{k: v for k, v in result.items() if k != "channel_commission_chf"}}))
        return 0
    except Exception as exc:
        # In particular, do not disclose paths, tokens, raw records or HTTP bodies.
        print(json.dumps({"status": "AWIN_LEDGER_FAILED", "error_type": type(exc).__name__}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
