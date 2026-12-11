import io
import unittest
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError
from src.merchant_campaign_runner import read

class RedirectTests(unittest.TestCase):
    def setUp(self):
        self.url = "https://shop.example/product"
        self.hosts = {"shop.example"}
        dns = patch("src.merchant_campaign_runner.socket.getaddrinfo", return_value=[(0,0,0,"",("8.8.8.8",443))])
        self.addCleanup(dns.stop)
        dns.start()
        opener = patch("src.merchant_campaign_runner.build_opener")
        self.addCleanup(opener.stop)
        self.opener = opener.start().return_value

    def redirect(self, target):
        return HTTPError(self.url,301,"Moved",{"Location":target},io.BytesIO())

    def test_relative_redirect(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b"product"
        self.opener.open.side_effect = [self.redirect("/new"),response]
        self.assertEqual(read(self.url,self.hosts), "product")
        self.assertEqual(self.opener.open.call_count,2)

    def test_cross_host_rejected(self):
        self.opener.open.side_effect = self.redirect("https://other.example/new")
        with self.assertRaisesRegex(ValueError,"HOST_NOT_AUTHORIZED"):
            read(self.url,self.hosts | {"other.example"})
        self.assertEqual(self.opener.open.call_count,1)

    def test_http_rejected(self):
        self.opener.open.side_effect = self.redirect("http://shop.example/new")
        with self.assertRaisesRegex(ValueError,"HOST_NOT_AUTHORIZED"):
            read(self.url,self.hosts)

    def test_loop_rejected(self):
        self.opener.open.side_effect = self.redirect(self.url)
        with self.assertRaisesRegex(ValueError,"REDIRECT_LOOP"):
            read(self.url,self.hosts)

    def test_robots_rechecked(self):
        self.opener.open.side_effect = self.redirect("/private")
        with self.assertRaisesRegex(ValueError,"ROBOTS_DISALLOWED"):
            read(self.url,self.hosts,lambda url: url == self.url)
        self.assertEqual(self.opener.open.call_count,1)

    def test_private_address_rejected(self):
        with patch("src.merchant_campaign_runner.socket.getaddrinfo",return_value=[(0,0,0,"",("127.0.0.1",443))]):
            with self.assertRaisesRegex(ValueError,"NON_PUBLIC_HOST"):
                read(self.url,self.hosts)
        self.opener.open.assert_not_called()
