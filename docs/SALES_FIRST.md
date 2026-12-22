# Sales-first production rule (22 December 2026)

Baseline, verified via Buffer's sent history: 42 identifiable DealRadar posts sent via Buffer (5 commercial posts, representing one product; 37 shopping tips). Imported network history is separate. Sent is not evidence of an Awin sale or public URL.

Latest production run [51063536542](https://github.com/pmerich-ui/Radar/actions/runs/51063536542): 191,199 feed rows read, 13 CHF feed rows, 14 product checks, one evidenced offer; 13 rejected because no exact structured CHF in-stock product. No new product media rendered. This is a supply/evidence shortage, not a video throughput shortage.

Changes:
* Existing feed download retains a bounded runner-private rotating sample of non-CHF rows with exact authenticated Awin product IDs and images. CHF is accepted only from the actual matching live merchant offer, never by conversion. Joined active membership, publisher link, exact title and variant, stock and explicit Swiss delivery required; independent existing price and rights checks run afterwards. No added provider or paid call.
* Prefer previously unadvertised offers; preserve main-channel-first pairing and all hash locks. New content locks retain only the public hashed offer ID. Legacy keys are recognised at the currently verified price.
* No generic shopping-lesson scheduling when fewer than four distinct newly scheduled affiliate offers are present in recent 48 worker receipts per additional lesson. This does not block product discovery, images, video render, or existing delivery/reconciliation. Four schedules are not four public posts or sales. Record affiliate and guide schedules separately, never infer revenue from them.
* Existing single Buffer worker and posting budget unchanged. New product publication, actual sales, payouts, and image rights for any new product require separate live evidence.
