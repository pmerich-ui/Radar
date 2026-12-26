import unittest
from unittest.mock import patch
from datetime import datetime, timezone
from src.awin_ch_feed_aggregator import select_ch_feeds
from src.sales_first import CHECK_LIMIT

class ExpansionTest(unittest.TestCase):
    def test_rotation(self):
        rows=[{"URL":f"https://productdata.awin.com/feed/{i}","Membership Status":"active","Primary Region":"CH","Datafeed Format":"awin"} for i in range(12)]
        with patch("src.awin_ch_feed_aggregator.datetime") as clock:
            clock.now.return_value=datetime(2026,12,26,12,tzinfo=timezone.utc)
            first=select_ch_feeds(rows)
            clock.now.return_value=datetime(2026,12,26,13,tzinfo=timezone.utc)
            second=select_ch_feeds(rows)
        self.assertEqual(len(first),10)
        self.assertNotEqual(set(first),set(second))
        self.assertEqual(CHECK_LIMIT,45)
