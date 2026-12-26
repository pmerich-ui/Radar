"""Read-only operational advice; never mutate provider state or invent metrics."""
def diagnose(media, delivery, catalog_sync, idle, sales=None):
    actions = []
    if not catalog_sync:
        actions.append("RETRY_EXISTING_CATALOG_RESEARCH_NEXT_RUN")
    if not media.get("images_rendered") and not media.get("videos_rendered"):
        actions.append("EXPAND_VERIFIED_PHOTO_PRODUCT_DISCOVERY")
    if delivery == "EXISTING_DELIVERY_LOCK_RECONCILE_ONLY":
        actions.append("KEEP_LOCK_RESEARCH_NEW_DISTINCT_OFFER")
    if delivery in ("RECONCILIATION_REQUIRED","PROVIDER_HISTORY_UNVERIFIED"):
        actions.append("READ_ONLY_PROVIDER_RECONCILIATION")
    if idle >= 6:
        actions.append("PRIORITIZE_NEW_PRODUCT_RESEARCH")
    if isinstance(sales, dict) and sales.get("status") == "AWIN_LEDGER_ENCRYPTED_SAVED":
        if sales.get("transactions_observed_180d") == 0:
            actions.append("REVIEW_PURCHASE_PATH_AND_OFFER_DIVERSITY")
    else:
        actions.append("SALES_EVIDENCE_UNAVAILABLE")
    return {"advisory_only":True,"actions":actions}
