"""Deprecated legacy adapter for cross-posting one asset to both TikTok accounts.

DealRadar now creates distinct channel-specific creatives and sends one staged
asset at a time through src.buffer_worker. Reusing the same ready asset for a
second account contradicts that policy, so this adapter is intentionally inert.
"""
SECONDARY = "dy3ko4nveu0o"


def run_secondary(checkout, *, now=None):
    """Never cross-post an existing asset; stage a distinct creative instead."""
    return "SECONDARY_DISTINCT_CREATIVE_REQUIRED"
