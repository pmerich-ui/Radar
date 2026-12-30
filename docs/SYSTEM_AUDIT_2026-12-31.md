# DealRadar system audit — 31 December 2026

This audit records issues confirmed from the repository, GitHub Actions logs and the durable media branch. It does not claim that every file or external integration has passed a live end-to-end test.

## Confirmed code and configuration defects

### 1. Production health counted follow-up workflows as scheduled idle runs

**Evidence:** the 30 December media-branch state stored `without_new_schedule=67`. Its latest 48 history entries contained 22 scheduled events and 21 `workflow_run` follow-ups. The implementation incremented the same idle counter for both event types and measured the schedule gap from the most recent history item rather than the previous scheduled run.

**Correction in this branch:** only `schedule` events count as scheduled idle runs; the gap is measured from `last_schedule`. The legacy counter is rebuilt from the durable 48-event history, and 24 idle scheduled runs now raise a warning rather than failing the publisher job. Missing telemetry remains fatal. Regression tests cover the migration, event separation and schedule-gap calculation.

### 2. TikTok readiness configuration did not describe the live publisher

**Evidence:** `config/tiktok_channels.json` still described Metricool, marked publication disabled, and specified the same video for both accounts. The production worker actually uses Buffer. On 30 December, the read-only Buffer/public-TikTok verification reported 2 public URLs for `@erco227` and 3 for `@dy3ko4nveu0o`, with no Buffer errors.

**Correction in this branch:** the configuration now matches the two Buffer channel IDs already used by `src/buffer_worker.py`, records the 30 December verification timestamp, identifies `@erco227` as primary, requires distinct creative variants, and reflects the existing combined five-claim rolling limit. Readiness now checks the configured IDs against the worker mapping and rejects stale evidence. This is a readiness/configuration repair, not a claim that this commit uploaded a new post.

### 3. Legacy second-channel adapter could repost the same asset

**Evidence:** `src/buffer_second_channel.py` implemented a second Buffer mutation using the exact same ready-media hash after a primary delivery. That contradicts the required channel-specific creative variants. The current production workflow does not call this adapter, but it remained callable.

**Correction in this branch:** the legacy adapter now returns `SECONDARY_DISTINCT_CREATIVE_REQUIRED` without making a provider call. Both channel variants continue to be produced by the existing `verified_product_media` flow and published one at a time by `buffer_worker`.

### 4. Buffer workflow could skip delivery when its recovery dependency was skipped

**Correction already merged:** PR #139, merge commit `72acc4601a454ce809427d9b4ba8e1fe62e047e3`. The process job now has its own concurrency group, and Buffer delivery can proceed when recovery is skipped rather than failed. Its Quality Gate passed before merge.

### 6. Configured TikTok posting times were not enforced by the Buffer worker

**Evidence:** the channel configuration defined five Europe/Zurich slots, but the live Buffer worker published with `shareNow` and never read those configured times. This meant the schedule was descriptive rather than operational.

**Correction in this branch:** scheduled and workflow-triggered Buffer runs now require the receipt's channel to be inside its configured Swiss local-time window (30-minute tolerance). A durable channel-and-slot claim prevents two different assets from consuming the same slot. Manual dispatch remains available. Regression tests cover CET, CEST, both channels, off-slot rejection and duplicate-slot prevention.

### 5. Swiss render scheduler ran all six UTC entries as full render windows

**Evidence:** `.github/workflows/three-daily-renders.yml` used one six-hour cron expression and treated any matching event as an enabled render. It did not distinguish CET from CEST, so the six UTC triggers were not reduced to the intended three Swiss local slots.

**Correction in this branch:** six separate UTC cron entries identify the seasonal slot; `src/swiss_schedule.py` maps CET and CEST to 08:00, 13:00 and 19:00 Europe/Zurich. Only the three correct seasonal entries run the expensive draft/test steps. Unit tests cover both offsets and wrong-season events.

## Confirmed production bottleneck — product evidence and media

The latest inspected production run was GitHub Actions run [52849719153](https://github.com/pmerich-ui/Radar/actions/runs/52849719153), 30 December 2026.

- Awin Offers API: 126 promotion candidates, but these are not verified products.
- Merchant campaign discovery: 0 product campaigns; 40 pages checked and 1 host authorization error.
- Independent merchant evidence: 14 checked, 1 eligible, 13 blocked because no exact structured CHF in-stock offer could be proven.
- Firecrawl: authentication succeeded, but the single permitted daily fallback attempt was rejected by the internal daily quota; no additional paid quota was used.
- Public catalog: one offer, Even G2 Smart Glasses at CHF 699; its public `image_url` is empty.
- Media result: `NO_NEW_VERIFIED_VIDEO`, 0 images, 0 videos.
- Buffer worker: `EXISTING_DELIVERY_LOCK_RECONCILE_ONLY`; it did not create a new post.
- Awin sales ledger: no approved CHF commission or attributable sale is recorded.

The current renderer requires a rights-supported product photo for the product-ad path. The one currently published offer has no approved product photo. The generator therefore has no eligible image/video input. Relaxing image rights or inventing product facts would be an unsafe workaround and would not fix the business problem.

## Operational input still missing

The same run showed `AWIN_LEDGER_KEY` absent, so the optional encrypted commission-priority import reported `AWIN_PRIORITY_LOADED=0`. The core offer checks continue, but sales-based merchant ranking cannot load until this GitHub secret is configured. No secret value is included here.


### 7. Awin feed diagnostics hid the actionable failure code

**Evidence:** the 30 December Awin audit marked the feed URL as configured, then the COO feed/selection stage returned only `error_type=ValueError`. That is insufficient to distinguish a known feed-validation error from an unexpected parser or transport failure.

**Correction in this branch:** the COO pipeline now exposes only exact, pre-approved Awin error codes. Arbitrary uppercase exception text, URLs, response bodies and credentials are returned as `UNCLASSIFIED`. A regression test verifies that even an uppercase token resembling a secret is not exposed. The underlying feed issue is not yet confirmed or repaired because the feed secret and response body must not be exposed.

### 8. Awin joined-merchant region sorting ignored the API's nested country code

**Evidence:** Awin's official Publisher API returns `primaryRegion` as an object containing `countryCode` and `name`. The fallback parser passed that object to a string cleaner, which discarded it. Consequently, the Swiss-first sort received an empty region for the normal API response.

**Correction in this branch:** the parser now extracts `primaryRegion.countryCode` (falling back to its name) and retains compatibility with string-shaped fixtures. Regression tests verify nested CH/DE regions and Swiss-first ordering. [Awin Publisher API documentation](https://help.awin.com/apidocs/get-program-information).

### 9. Channel schedule exceeded the existing Buffer rolling publication limit

**Evidence:** the operating note specified three daily posts on each channel (six total), while `src/buffer_worker.py` enforces a combined maximum of five claims per rolling 24 hours. The earlier readiness check validated only channel count and could not detect a schedule/budget mismatch.

**Correction in this branch:** the explicit Swiss schedule is now three primary-channel slots (08:00, 13:00, 19:00) and two secondary-channel slots (10:00, 15:00), exactly matching the existing five-post budget. Readiness rejects missing, malformed, duplicate or over-budget local times. The operating note now records why the 21:00 secondary slot remains disabled.

## Acceptance criteria still outstanding

1. More than one current Swiss product with exact CHF price, stock, Swiss delivery, valid Awin attribution and authorized product-photo evidence.
2. A newly rendered product-specific image/video for each channel variant.
3. A fresh Buffer schedule and public TikTok URL readback for the new media.
4. Awin transaction reconciliation showing any actual commission; clicks or Buffer sends are not sales.

## Rebuild decision

The current core is not yet proven irreparable: the existing publisher has public-post history, the media handoff and duplicate locks are present, and the Quality Gate passed for the workflow repair. The immediate blocker is mainly the absence of a sufficiently broad, photo-authorized Swiss product supply, plus the accounting/configuration defects fixed in this branch.

A complete rewrite before solving the product-source problem would reproduce the same empty-catalog outcome. Keep the existing serialized publisher and evidence gates; simplify and consolidate duplicate draft/audit workflows only after the corrected tests and a fresh production run establish the next failure point.
