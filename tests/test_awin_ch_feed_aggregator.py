"""Joined Swiss Awin feeds must preserve candidates, bound calls, and hide secrets."""
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from src.awin_ch_feed_aggregator import select_ch_feeds, authorized_feed_url, enrich
from src.awin_stream_import import run


def feed_info(url, **other):
    return {"URL": url, "Membership Status": "active", "Primary Region": "CH",
            "Datafeed Format": "Awin", "Last Imported": "2026-12-11", **other}


class SwissFeedTest(unittest.TestCase):
    def test_extracts_existing_verified_download_key_without_leaking_it(self):
        from src.awin_ch_feed_aggregator import key_from_working_feed_url
        self.assertEqual(key_from_working_feed_url(
            "https://productdata.awin.com/datafeed/download/apikey/valid%2Dkey/123.csv"),
            "valid-key")
        self.assertEqual(key_from_working_feed_url(
            "https://productdata.awin.com/datafeed/download/apikey/valid-key"),
            "valid-key")
        self.assertEqual(key_from_working_feed_url(
            "https://evil.example/datafeed/download/apikey/valid-key"), "")
        self.assertEqual(key_from_working_feed_url("https://productdata.awin.com/no-key"), "")

    def test_proven_download_key_is_tried_first_and_existing_key_is_fallback(self):
        import urllib.error
        seen = []
        def fetch(key):
            seen.append(key)
            if key == "working-secret":
                return [feed_info("https://productdata.awin.com/second.csv")]
            raise urllib.error.HTTPError("https://example.invalid", 401, "Unauthorized", None, None)
        result = enrich(key="old-secret",
                        existing_url="https://productdata.awin.com/datafeed/download/apikey/working-secret/first.csv",
                        fetch_list=fetch, importer=lambda url, append: None)
        self.assertEqual(result["succeeded"], 1)
        self.assertEqual(seen, ["working-secret"])
        seen.clear()
        result = enrich(key="backup-secret",
                        existing_url="https://productdata.awin.com/datafeed/download/apikey/bad-secret/first.csv",
                        fetch_list=lambda key: seen.append(key) or (
                            [feed_info("https://productdata.awin.com/second.csv")]
                            if key == "backup-secret" else
                            (_ for _ in ()).throw(urllib.error.HTTPError(
                                "https://example.invalid", 401, "Unauthorized", None, None))),
                        importer=lambda url, append: None)
        self.assertEqual(result["succeeded"], 1)
        self.assertEqual(seen, ["bad-secret", "backup-secret"])

    def test_feedlist_swiss_only_and_allowlisted_host(self):
        rows = [
            feed_info("https://productdata.awin.com/a.csv", **{"Last Imported": "2026-12-11"}),
            feed_info("https://productdata.awin.com/b.csv", **{"Last Imported": "2026-12-10"}),
            feed_info("https://productdata.awin.com/c.csv", **{"Last Imported": "2026-12-09"}),
            feed_info("https://evil.example/creds.csv"),
            feed_info("https://productdata.awin.com/de.csv", **{"Primary Region": "DE"}),
        ]
        chosen = select_ch_feeds(rows, "https://productdata.awin.com/a.csv")
        self.assertEqual(chosen, ["https://productdata.awin.com/b.csv",
                                  "https://productdata.awin.com/c.csv"])
        self.assertFalse(authorized_feed_url("https://productdata.awin.com@evil.example/"))
        self.assertFalse(authorized_feed_url("http://productdata.awin.com/feed.csv"))

    def test_documented_legacy_feedlist_fallback_after_ui_http_error(self):
        from src.awin_ch_feed_aggregator import retrieve_feed_list
        from urllib.error import HTTPError
        from io import BytesIO
        class Response:
            def __init__(self, content):
                self.io = BytesIO(content)
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, limit): return self.io.read(limit)
        class Opener:
            def __init__(self): self.urls = []
            def __call__(self, req, timeout):
                self.urls.append(req.full_url)
                if "ui.awin.com" in req.full_url:
                    raise HTTPError(req.full_url, 403, "forbidden", None, None)
                return Response(
                    b"URL,Primary Region,Membership Status,Datafeed Format,Last Imported\n"
                    b"https://productdata.awin.com/feed.csv,CH,active,Awin,2026-12-11\n")
        opener = Opener()
        rows = retrieve_feed_list("fixture-key", opener=opener)
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(opener.urls), 2)
        self.assertEqual([u.split("/")[2] for u in opener.urls],
                         ["ui.awin.com", "productdata.awin.com"])

    def test_foreign_advertiser_swiss_feeds_and_small_market_rotation(self):
        base = "https://productdata.awin.com/"
        rows = [
            feed_info(base+"local.csv"),
            feed_info(base+"swiss.csv", **{"Primary Region":"DE", "Feed Name":"Shop Schweiz CHF"}),
            feed_info(base+"neighbor.csv", **{"Primary Region":"AT", "Language":"German", "No of products":"5000"}),
            feed_info(base+"huge.csv", **{"Primary Region":"DE", "Language":"German", "No of products":"500001"}),
            feed_info(base+"unjoined.csv", **{"Primary Region":"DE", "Feed Name":"CH", "Membership Status":"pending"}),
        ]
        chosen = select_ch_feeds(rows, limit=4)
        self.assertEqual(set(chosen), {base+"local.csv", base+"swiss.csv", base+"neighbor.csv"})
        self.assertEqual(len(select_ch_feeds(rows, limit=1)), 1)

    def test_enhanced_inventory_uses_only_active_advertised_locales(self):
        from src.awin_ch_feed_aggregator import enhanced_inventory
        rows = [feed_info("https://api.awin.com/publishers/3142204/awinfeeds/download/123-retail-de_CH.jsonl?token=fixture",
                          **{"Advertiser ID":"123", "Datafeed Format":"Google"}),
                feed_info("https://productdata.awin.com/secret", **{"Advertiser ID":"124", "Datafeed Format":"Google", "Feed Name":"Catalogue fr_CH"}),
                feed_info("https://api.awin.com/publishers/3142204/awinfeeds/download/125-retail-de_CH.jsonl", **{"Advertiser ID":"125", "Datafeed Format":"Google", "Membership Status":"pending"})]
        self.assertEqual(enhanced_inventory(rows), [{"advertiser_id":"123","locale":"de_CH"},{"advertiser_id":"124","locale":"fr_CH"}])

    def test_enrichment_is_bounded_and_fail_closed(self):
        rows = [feed_info("https://productdata.awin.com/" + str(i) + ".csv")
                for i in range(12)]
        seen = []
        def importer(url, *, append=False):
            self.assertTrue(append)
            seen.append(url)
        state = enrich(key="fixture", existing_url="", fetch_list=lambda key: rows,
                       importer=importer)
        self.assertEqual(state["attempted"], 10)
        self.assertEqual(state["succeeded"], 10)
        self.assertEqual(len(seen), 10)

    def test_import_append_projects_extra_optional_columns_to_existing_schema(self):
        import io
        class Response:
            def __init__(self, value):
                self.source = io.BytesIO(value.encode())
            def __enter__(self): return self
            def __exit__(self, *unused): return False
            def read(self, n=-1): return self.source.read(n)
        standard = ("merchant_id,aw_product_id,currency,search_price,in_stock,"
                    "merchant_deep_link,aw_deep_link,product_name,merchant_name,merchant_image_url\n"
                    "42,1,CHF,15.00,true,https://shop.example/1,https://awin1.com/pclick.php,First,Shop,\n")
        variant = ("merchant_id,aw_product_id,currency,search_price,in_stock,"
                   "merchant_deep_link,aw_deep_link,product_name,extra_attribute\n"
                   "43,2,CHF,25.00,true,https://shop.example/2,https://awin1.com/pclick.php,Second,ignored\n")
        class Opener:
            def open(self, request, timeout):
                return Response(variant if "extra.csv" in request.full_url else standard)
        with tempfile.TemporaryDirectory() as temporary, patch.dict(
                "os.environ", {"RUNNER_TEMP": temporary}), patch(
                "src.awin_stream_import.build_opener", return_value=Opener()):
            run("https://productdata.awin.com/first.csv")
            run("https://productdata.awin.com/extra.csv", append=True)
            with (Path(temporary) / "awin-products.csv").open(newline="") as fd:
                data = list(csv.DictReader(fd))
            self.assertEqual(len(data), 2)
            self.assertEqual(data[1]["merchant_id"], "43")
            self.assertEqual(data[1]["merchant_name"], "")
            self.assertEqual(data[1]["product_name"], "Second")

    def test_import_append_retains_first_feed_without_double_count(self):
        # Feed importer is run with two separately encoded source bodies.
        import io
        from urllib.request import Request
        a = ("merchant_id,aw_product_id,currency,search_price,in_stock,"
             "merchant_deep_link,aw_deep_link,product_name,merchant_name,merchant_image_url\n"
             "42,1,CHF,15.00,true,https://shop.example/a,https://www.awin1.com/pclick.php,First,Shop,\n"
             "42,2,EUR,20.00,true,https://shop.example/b,https://www.awin1.com/pclick.php,No,Shop,\n")
        b = ("merchant_id,aw_product_id,currency,search_price,in_stock,"
             "merchant_deep_link,aw_deep_link,product_name,merchant_name,merchant_image_url\n"
             "42,1,CHF,15.00,true,https://shop.example/a,https://www.awin1.com/pclick.php,First,Shop,\n"
             "43,3,CHF,29.00,true,https://shop.example/c,https://www.awin1.com/pclick.php,Second,Shop,\n")
        class Response:
            def __init__(self, data):
                self.data = data.encode()
                self.buf = io.BytesIO(self.data)
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, n=-1): return self.buf.read(n)
        class Opener:
            def open(self, req, timeout):
                return Response(a if "first.csv" in req.full_url else b)
        with tempfile.TemporaryDirectory() as temp, patch.dict("os.environ", {"RUNNER_TEMP": temp}), \
             patch("src.awin_stream_import.build_opener", return_value=Opener()):
            run("https://productdata.awin.com/first.csv")
            run("https://productdata.awin.com/second.csv", append=True)
            with (Path(temp)/"awin-products.csv").open(newline="") as source:
                rows = list(csv.DictReader(source))
            self.assertEqual([(x["merchant_id"], x["aw_product_id"]) for x in rows],
                             [("42", "1"), ("43", "3")])


if __name__ == "__main__":
    unittest.main()
