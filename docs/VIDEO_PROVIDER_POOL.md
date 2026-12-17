# Video provider pool — 2026-12-17

V14.1 extension: production uses the existing offer/guide render paths and serialized Buffer worker. CHF 0 maximum additional spend. No independent publisher, no manual creative score gate added.

## Production behavior
- On every production render, inspect all 20 registry entries; the existing worker also reports the registry each run. Readiness checks **do not submit jobs**.
- Try each eligible, locally executable renderer once, in order. On a local render failure or technical QA rejection, proceed to next ready renderer. The existing FFmpeg renderer is the last fallback.
- Only complete, decoded 1080×1920 MP4 with audible audio passes the existing technical QA. Existing rights, offer, disclosure, attribution, freshness and publishing locks remain in place. Safe status and chosen renderer appear in VIDEO_PROVIDER_ROUTE (stderr) and product render receipts.
- The credit-aware abstract router allows a next attempt only with an explicit no-charge result. An ambiguous, pending, timed-out or submitted external job is not blindly retried. No credit purchase or optional paid run.
- The public repository's standard GitHub Actions runner installs MoviePy 2.2.1 in a dedicated virtual environment (bounded install, nonfatal failure); private runners do not enable this extra installation automatically. Existing scheduled workflow, no new scheduler.
- A candidate registered in the pool is not necessarily an authenticated or working API.

## Provider inventory
| Provider | Implementation / prerequisite |
|---|---|
| Remotion | Local template/CLI adapter, requires installed pinned runtime, functioning browser and confirmed commercial licence |
| MoviePy | Local renderer, dedicated Python environment |
| Blender | Local VSE renderer, Blender executable |
| Kdenlive | Local compatible MLT renderer, melt executable |
| ComfyUI + Wan | Private package, verified GPU/model/licence needed |
| LTX Video | Private package, verified GPU/model/licence needed |
| Creative Claw | Private package; authenticated zero-cost runtime adapter needed |
| InVideo | Private package; authenticated zero-cost runtime adapter needed |
| Visla | Private package; authenticated zero-cost runtime adapter needed |
| VEED | Private package; authenticated zero-cost runtime adapter needed |
| Higgsfield | Private package; authenticated zero-cost runtime adapter needed |
| fal.ai | Private package; authenticated zero-cost runtime adapter needed |
| Canva | Private package; authenticated zero-cost runtime adapter needed |
| Adobe Express | Private package; authenticated zero-cost runtime adapter needed |
| CapCut | Private package; supported automation access needed |
| Clipchamp | Private package; supported automation access needed |
| DaVinci Resolve | Private package; supported automation access needed |
| Runway | Private package; authenticated zero-cost runtime adapter needed |
| Shotstack | Private package; authenticated zero-cost runtime adapter needed |
| Creatomate | Private package; authenticated zero-cost runtime adapter needed |

The 16 handoff-only providers are reported as HANDOFF_ONLY_NO_LIVE_QUOTA_VERIFICATION and safely skipped by the unattended worker until a real cost-verifiable adapter exists. Chat connector availability is not GitHub runner authorization. No fabricated quotas, API routes or commercial usage rights. Remotion is skipped until licence and runtime prerequisites are met.

## Commands
`python -m src.video_provider_pool status` lists all provider states.
`python -m src.video_provider_pool prepare PROVIDER PRIVATE_MANIFEST PRIVATE_NEW_DIRECTORY` validates the existing product evidence and generates exact scene assets, preserved audio, time and SHA-256 manifest for an authorized external workflow. Never upload private packages to a public repository.
`python -m src.video_provider_pool accept PRIVATE_PACKAGE RETURNED_MP4 PRIVATE_RECEIPT_JSON` checks matching job id and output hash, explicit CHF 0/no charge, nonempty evidence references and technical QA. Evidence must be independently obtained; this is an external draft and **not** proof of publication authorization. Receipt needs provider, job_id, sha256, cost_chf, charged, cost_evidence, rights_evidence, product_facts_evidence and disclosure_evidence.

## Verification performed
- Real synthetic technical renders by MoviePy, Blender VSE and Kdenlive-compatible MLT engine: 1080×1920, 15s, audible audio, TECHNICAL_PASS. These are test-only files, not marketing materials.
- Remotion test could not complete due missing Chromium executable; remains disabled until environment and commercial eligibility confirmed.
- 10 local unit tests passed: inventory, deterministic switch after safe local failure, technical QA fallback, confirmed credit shortage and ambiguous-operation stop, private returned draft byte/hash and cost gates.
- Existing campaign smoke passed (real PNG/MP4, TECHNICAL_PASS, publishable=false).
- External live quota/rights/production not established for all providers. No new publication, sale, or end-to-end production success established by these tests.
