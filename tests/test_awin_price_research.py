import copy
import unittest
from unittest.mock import patch

from src.awin_price_research import load_research


class PriceResearchTests(unittest.TestCase):
    def test_snapshot_is_private(self):
        data = load_research()
        self.assertEqual(len(data["products"]), 15)
        self.assertFalse(data["publication_allowed"])

    def test_rejects_publication_flag(self):
        data = load_research()
        data["publication_allowed"] = True
        with patch("src.awin_price_research.json.loads", return_value=data):
            with self.assertRaises(ValueError):
                load_research()

    def test_rejects_unverified_affiliate_link(self):
        data = copy.deepcopy(load_research())
        data["products"][0]["affiliate_url"] = "https://example.com/"
        with patch("src.awin_price_research.json.loads", return_value=data):
            with self.assertRaises(ValueError):
                load_research()


if __name__ == "__main__":
    unittest.main()
