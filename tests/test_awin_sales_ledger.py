"""Offline tests: encryption, history, replay safety, merchant ranking, failure atomicity."""
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from src.awin_sales_ledger import (
    apply_transactions, connect, encryption_key, merchant_priority,
    normalize, run, seal,
)
from src.awin_priority import rank_offers

SECRET = "long-test-only-secret-with-32-bytes-12345"
NOW = datetime(2026, 12, 11, tzinfo=timezone.utc)


def row(tx, advertiser="42", status="pending", amount="1.25", currency="CHF"):
    return {"type": "Sale", "id": tx, "advertiserId": advertiser, "commissionStatus": status,
            "commissionAmount": {"currency": currency, "amount": amount}}


class AwinLedgerTests(unittest.TestCase):
    def test_encrypted_roundtrip_and_private_contents(self):
        key = encryption_key(SECRET)
        db = connect(None, key)
        apply_transactions(db, [row("sensitive-transaction-id")], NOW.isoformat())
        ciphertext = seal(db, key)
        db.close()
        self.assertNotIn(b"sensitive-transaction-id", ciphertext)
        self.assertNotIn(b"1.25", ciphertext)
        reopened = connect(ciphertext, key)
        self.assertEqual(reopened.execute("SELECT COUNT(*) FROM transactions").fetchone()[0], 1)
        reopened.close()
        with self.assertRaises(Exception):
            connect(ciphertext, encryption_key(SECRET + "different"))

    def test_replay_then_changed_status_history(self):
        db = connect(None, encryption_key(SECRET))
        self.assertEqual(apply_transactions(db, [row("1")], NOW.isoformat())["new"], 1)
        self.assertEqual(apply_transactions(db, [row("1")], NOW.isoformat())["unchanged"], 1)
        self.assertEqual(apply_transactions(db, [row("1", status="approved")], NOW.isoformat())["updated"], 1)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM commission_history").fetchone()[0], 2)
        self.assertEqual(merchant_priority(db), [{"advertiser_id": "42", "approved_sales": 1}])
        db.close()

    def test_declined_and_non_chf_excluded_from_priority(self):
        db = connect(None, encryption_key(SECRET))
        apply_transactions(db, [row("1", status="approved", amount="2"),
                                row("2", advertiser="25", status="declined"),
                                row("3", advertiser="99", status="approved", currency="EUR")],
                           NOW.isoformat())
        self.assertEqual(merchant_priority(db), [{"advertiser_id": "42", "approved_sales": 1}])
        db.close()

    def test_live_sale_proof_reports_only_aggregated_real_api_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.enc"
            empty = run(path, SECRET, "3142204", NOW, reader=lambda *args: [])
            self.assertEqual(empty["transactions_observed_180d"], 0)
            self.assertEqual(empty["approved_chf_transactions"], 0)
            self.assertEqual(empty["sale_evidence_status"],
                             "NO_AWIN_TRANSACTIONS_OBSERVED_180D")
            sample = [row("real-only-in-fixture", status="approved", amount="2.50")]
            result = run(path, SECRET, "3142204", NOW,
                         reader=lambda *args: sample)
            self.assertEqual(result["transactions_observed_180d"], 1)
            self.assertEqual(result["ledger_total_transactions"], 1)
            self.assertEqual(result["approved_chf_transactions"], 1)
            self.assertEqual(result["sale_evidence_status"],
                             "AWIN_RECORDED_TRANSACTIONS")
            self.assertNotIn(b"real-only-in-fixture", path.read_bytes())
            replay = run(path, SECRET, "3142204", NOW,
                         reader=lambda *args: sample)
            self.assertEqual(replay["new"], 0)
            self.assertEqual(replay["unchanged"], 1)

    def test_genuine_ledger_channel_clickref_proof_requires_real_awin_row(self):
        import json
        from src.awin_clickref_attribution import reference
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.enc"
            catalogue = Path(tmp) / "offers.json"
            offer_id = "4fb77f63488af6719c948815"
            catalogue.write_text(json.dumps([{"id":offer_id,
                "affiliate_url": ("https://www.awin1.com/cread.php?awinmid=132251"
                                  "&awinaffid=3142204"
                                  "&ued=https%3A%2F%2Fai-eyewear.ch%2Feven-g2-kaufen%2F")}]))
            item = row("actual-awin-fixture", advertiser="132251", status="approved")
            item["clickRef"] = reference(offer_id, "dy3ko4nveu0o")
            item["type"] = "Sale"
            status = run(path, SECRET, "3142204", NOW,
                         reader=lambda *args: [item],
                         attribution_catalog=catalogue)
            self.assertEqual(status["attributed_chf_transactions"], 1)
            self.assertEqual(status["attributed_approved_chf_transactions"], 1)
            self.assertNotIn(b"actual-awin-fixture", path.read_bytes())
            empty = run(path, SECRET, "3142204", NOW,
                        reader=lambda *args: [], attribution_catalog=catalogue)
            self.assertEqual(empty["attributed_chf_transactions"], 0)
            self.assertEqual(empty["attributed_approved_chf_transactions"], 0)

    def test_fetch_failure_keeps_previous_ciphertext(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.enc"
            reader = lambda *args: [row("1")]
            result = run(path, SECRET, "3142204", NOW, reader=reader)
            self.assertEqual(result["new"], 1)
            before = path.read_bytes()
            def failing(*args):
                raise ValueError("SIMULATED_API_FAILURE")
            with self.assertRaises(ValueError):
                run(path, SECRET, "3142204", NOW, reader=failing)
            self.assertEqual(path.read_bytes(), before)

    def test_duplicate_or_nonfinite_rejected(self):
        db = connect(None, encryption_key(SECRET))
        with self.assertRaises(ValueError):
            apply_transactions(db, [row("1"), row("1", status="approved")], NOW.isoformat())
        self.assertEqual(db.execute("SELECT COUNT(*) FROM transactions").fetchone()[0], 0)
        db.close()
        with self.assertRaises(ValueError):
            normalize(row("1", amount="NaN"))

    def test_rank_only_verified_sales_preserves_legacy_rotation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "priority.json"
            path.write_text('[{"advertiser_id":"42","approved_sales":3}]')
            offers = [{"url": "https://example.com/a", "advertiser": {"id": "99"}},
                      {"url": "https://example.com/b", "advertiser": {"id": "42"}}]
            self.assertEqual(rank_offers(offers, {}, path)[0]["advertiser"]["id"], "42")
            path.write_text('[{"advertiser_id":"42","approved_sales":"bogus"}]')
            self.assertEqual(rank_offers(offers, {}, path), offers)


    def test_cli_key_does_not_override_transaction_reader(self):
        import os
        from unittest.mock import patch
        from src.awin_sales_ledger import main
        secret = "separate-fixed-ledger-key-is-long-enough"
        with patch("sys.argv", ["awin_sales_ledger", "--state", "/tmp/example.enc"]), \
             patch.dict(os.environ, {"AWIN_API_TOKEN": SECRET, "AWIN_LEDGER_KEY": secret}), \
             patch("src.awin_sales_ledger.run", return_value={"new": 0}) as mocked:
            self.assertEqual(main(), 0)
        self.assertEqual(len(mocked.call_args.args), 5)
        self.assertEqual(mocked.call_args.kwargs["key_secret"], secret)



if __name__ == "__main__":
    unittest.main()
