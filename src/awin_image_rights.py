"""Exact product photo from an authenticated Awin feed; never scrape merchant images."""
import hashlib
import io
import http.client
import ssl
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
from urllib.parse import urlsplit
from PIL import Image

POLICY = "https://success.awin.com/s/article/Can-I-use-any-images-from-the-advertiser-s-website?language=en_US"
SOURCE = "authenticated_awin_datafeed"
MAX_BYTES = 8 * 1024 * 1024


def fetch_photo(url):
    p = urlsplit(url)
    if (p.scheme != "https" or not p.hostname or p.username or p.password
            or p.port not in (None, 443) or p.fragment):
        raise ValueError("INVALID_IMAGE_URL")
    addresses = socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("NON_PUBLIC_IMAGE_HOST")
    # Pin the globally routable connection to the checked address, while
    # preserving the original TLS hostname and certificate validation.
    class PinnedHTTPS(http.client.HTTPSConnection):
        def connect(self):
            sock = socket.create_connection((addresses[0][4][0], 443), timeout=10)
            try:
                self.sock = self._context.wrap_socket(sock, server_hostname=p.hostname)
            except BaseException:
                sock.close()
                raise
    conn = PinnedHTTPS(p.hostname, port=443, timeout=10, context=ssl.create_default_context())
    try:
        target = p.path or "/"
        if p.query:
            target += "?" + p.query
        conn.request("GET", target, headers={"Accept":"image/jpeg,image/png,image/webp", "User-Agent":"DealRadarProductResearch/1.0"})
        response = conn.getresponse()
        if response.status != 200 or response.headers.get_content_type() not in {"image/jpeg", "image/png", "image/webp"}:
            raise ValueError("IMAGE_TYPE_OR_RESPONSE_INVALID")
        data = response.read(MAX_BYTES + 1)
    finally:
        conn.close()
    if not data or len(data) > MAX_BYTES:
        raise ValueError("IMAGE_SIZE_INVALID")
    return data


def joined_ids(path):
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        if doc.get("status") != "COMPLETED":
            return set()
        return {str(m["advertiser_id"]) for m in doc["merchants"]
                if isinstance(m, dict) and re.fullmatch(r"[1-9][0-9]{0,23}", str(m.get("advertiser_id","")))
                and str(m.get("status_hint", "")).lower() == "active"}
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return set()


def bind_photo(row, root, members, reader=fetch_photo):
    """Membership + feed provenance is Awin's documented product-image grant.
    The raw image is retained privately, unmodified, with its binary hash.
    No rights inference from public retailer HTML or curated rows.
    """
    if (row.get("dealradar_image_source") != SOURCE or str(row.get("merchant_id")) not in members
            or not row.get("merchant_image_url") or not row.get("aw_product_id")):
        return None
    data = reader(row["merchant_image_url"])
    if not isinstance(data, bytes) or not data or len(data) > MAX_BYTES:
        raise ValueError("IMAGE_SIZE_INVALID")
    with Image.open(io.BytesIO(data)) as img:
        if img.format not in {"JPEG", "PNG", "WEBP"} or min(img.size) < 240 or img.width*img.height > 24_000_000 or getattr(img,"n_frames",1) != 1:
            raise ValueError("IMAGE_INTEGRITY_INVALID")
        img.verify()
    with Image.open(io.BytesIO(data)) as img:
        img.load()
    digest = hashlib.sha256(data).hexdigest()
    name = "awin-product-" + digest + ".img"
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    path = root / name
    # Runner-local directory, exclusively named by hash.
    import tempfile
    with tempfile.NamedTemporaryFile(dir=root, delete=False) as out:
        temp = Path(out.name)
        out.write(data)
    try:
        os.chmod(temp, 0o600)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return {"photo": name, "photo_sha256": digest,
            "visual_mode": "awin_feed_photo",
            "rights_evidence": "Awin joined active advertiser, exact authenticated product feed image; " + POLICY,
            "image_source": SOURCE, "rights_policy_url": POLICY}
