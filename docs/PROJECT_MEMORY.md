## 16.12.2026 – V16 tatsächliche Abnahme nach Merge (Zürich)
- **PR #112**: erfolgreich gemergt nach 52 lokalen Tests und CI [49778401109](https://github.com/pmerich-ui/Radar/actions/runs/49778401109), [49778394257](https://github.com/pmerich-ui/Radar/actions/runs/49778394257), main-CI [49778672702](https://github.com/pmerich-ui/Radar/actions/runs/49778672702).
- **PR #113**: erfolgreich gemergt nach 8 lokalen Attributionstests (darunter Ausführung des tatsächlichen Website-JavaScripts mit DOM-Fixture), CI [49778860458](https://github.com/pmerich-ui/Radar/actions/runs/49778860458), [49778860520](https://github.com/pmerich-ui/Radar/actions/runs/49778860520), Push-CI [49778851815](https://github.com/pmerich-ui/Radar/actions/runs/49778851815), [49778851808](https://github.com/pmerich-ui/Radar/actions/runs/49778851808). Merge `4db9e23f8e5e151a75d8bb75ea36e39fe234c444`; main-CI [49779079032](https://github.com/pmerich-ui/Radar/actions/runs/49779079032) und [49779079183](https://github.com/pmerich-ui/Radar/actions/runs/49779079183) erfolgreich; Pages-Build & Deployment [49779077007](https://github.com/pmerich-ui/Radar/actions/runs/49779077007) erfolgreich. Kein echter Affiliate-Klick ausgelöst.
- **Produktivlauf nach PR #112** (Push, kein manueller Upload): [49778672700](https://github.com/pmerich-ui/Radar/actions/runs/49778672700), Job 153355875717, Abschluss 11:50 Zürich, erfolgreich. 182883 Feedzeilen + 13 Zusatzfeedzeilen gescannt; 13 CHF-Kandidaten im Hauptfeed; Zusatzfeed 0 CHF. Enhanced-Abfrage HTTP 404, 0 zusätzliche Kandidaten; kuratierter Händler 1 geprüftes Angebot. Unabhängige Prüfung 14 Kandidaten, 1 geeignet, 13 ohne passenden strukturierten CHF-Lagerproduktbeleg (13 ohne Product-Knoten). Firecrawl authentifiziert; 2 Versuche, 0 neue Belege (ein URL- und ein Quota-Fehler; vorher 13 Versuche), direkte Prüfungen alle fortgesetzt. Katalog 1 Angebot, CATALOG_SYNC_CONFIRMED. CAMPAIGN_SMOKE Bild+Video TECHNICAL_PASS, nicht publizierbare Testdateien. 0 neue reale Anzeigen, Buffer meldete EXISTING_DELIVERY_LOCK_RECONCILE_ONLY. Kein Doppelupload. Keine kreative neue Freigabe.
- **Awin-Verkaufsabnahme nach Merge** [49779079120](https://github.com/pmerich-ui/Radar/actions/runs/49779079120) erfolgreich (Jobs 153357289722 + 153357290561, 11:51 Zürich): 0 registrierte Transaktionen über 180 Tage, 0 bestätigte CHF-Provisionstransaktionen, 0 Zuordnungen; 7-Tage-API 0 Buckets. Kein wirtschaftlicher Erfolg belegt.
- **Ausstehend:** Weitere tatsächlich verifizierbare Schweizer Produkte, neues autonom erstelltes Affiliate-Werbemittel mit öffentlicher URL, Bio-Link-Abnahme, bestätigter Verkauf; bestehendes TikTok-API-Limit respektieren. Aktueller Scheduler besteht, hat aber geplante Ausführungslücke gezeigt. Keine Garantie für externe Dienste oder das Datum 17.12.2026. Zweiter Main-Produktivlauf [49779079177](https://github.com/pmerich-ui/Radar/actions/runs/49779079177) separat zu prüfen; keine zusätzlichen Publisher, Agenten oder Kosten.

---

## 16.12.2026 – V16 Kaufpfad / produktspezifische Landingpage
- PR #112 wurde nach 52 lokal ausgeführten bestandenen Tests und erfolgreichen GitHub-CI-Läufen [49778401109](https://github.com/pmerich-ui/Radar/actions/runs/49778401109), [49778394257](https://github.com/pmerich-ui/Radar/actions/runs/49778394257) in main gemergt: `f97cab502877648f007daa1b3251115f54233070`. Kein neuer Publisher.
- Live-Buffer-Abgleich für @dy3ko4nveu0o am 16.12.: letzte Affiliate-Videowerbung Even G2, 15 Sekunden, Post-ID 6b210a2086ed1d82475aae0a, gesendet 15.12. um 10:38 Zürich. Weitere zwei am 15.12. gesendete Ratgeber waren bereits am 09.12. erstellt. Bestehende fünf geplante Posts melden TikTok-API-Limit und 24-Stunden-Wartehinweis; keine Umgehung oder Doppelveröffentlichung.
- Kaufpfadfehler: Caption erzeugte `?src=dy3ko4nveu0o&offer=<id>#angebote`, Website ignorierte offer und hatte keinen Anker. Jetzt exakt aktuell verifiziertes Zielprodukt hervorgehoben, nach oben sortiert und fokussiert; abgelaufene/unbekannte ID bietet nur andere aktuell geprüfte Produkte mit verständlicher Meldung. Kanalmarkierte Awin-Links bleiben erhalten. Tatsächlicher Seitenscript-Test über Node mit DOM-Fix­ture (kein künstlicher Affiliate-Klick), acht lokale Attributionstests bestanden. CI/Deployment separat zu bestätigen. Profil-Bio-Link weiterhin nicht unabhängig nachgewiesen.

---

## 16.12.2026 – V16: autonome Angebotsquellen und unabhängige Medienproduktion
- Tatsächlicher geplanter Lauf [49691008436](https://github.com/pmerich-ui/Radar/actions/runs/49691008436): Feed 13 CHF-Kandidaten, zusätzlicher Feed erfolgreich (0 CHF), 1 aktueller kuratierter Kandidat; 14 geprüft, 1 freigegeben, 13 blockiert; Katalog synchronisiert, Bild-/Video-Smoke mit technischem PASS, keine neue Werbung (bestehende Locks). Firecrawl authentifiziert; 8 wiederholte Quota-Ablehnungen im selben Lauf.
- Tatsächlicher geplanter Awin-Ledgerlauf [49748954575](https://github.com/pmerich-ui/Radar/actions/runs/49748954575): 0 registrierte Transaktionen über 180 Tage, 0 bestätigte CHF-Provisionstransaktionen. Kein Umsatznachweis.
- V16-Änderungen: zusätzliche autorisierte Feedquellen sowie kuratierte/Enhanced-Quellen können ohne erfolgreichen Hauptfeed anlaufen; erfolgreicher alternativer Beleg kann private CSV atomar initialisieren. Enhanced-Händler/Locale-Rotation vollständig statt korrelierter Modulo-Zyklen, gleiches Requestlimit; günstige und saisonale Kandidaten vor Link-Generierung, bereits vorhandene IDs überspringen, item-spezifische Fehler isolieren. Händlerprüfung dedupliziert identische Zeilen, priorisiert saisonale Artikel innerhalb der Preisbänder und beendet Firecrawl-Versuche nach Quota-/Auth-Fehler, ohne direkte Prüfung zu stoppen. Medienrenderfehler erlauben andere geprüfte Formate; bestehende Rechte-, QA-, Content-/Delivery-Locks und serialisierter Buffer-Worker bleiben unverändert. Kein zusätzlicher Dienst oder erhöhtes Quota-Limit.
- Bestehender Cron 17 * * * * unverändert. Die Actions-Laufliste zeigte am Morgen eine Lücke zwischen 01:15 UTC und 08:09 UTC ohne weiteren Queue-Lauf; GitHub-Ausführungszeit nicht garantiert. Neue CI und produktive Abnahme nach Merge separat belegen. Keine zusätzlichen Verkäufe oder Publikationen behaupten.

---

## 11.12.2026 – Offizielles Awin-clickref-Kanaltracking integriert; Live-Nullumsatz korrekt bestätigt

- Verifizierte offizielle Awin-Dokumentation: Publisher `POST /publishers/{publisherId}/linkbuilder/generate` unterstützt `parameters.clickref`; die Awin-Publisher-Transaktions-API `GET /publishers/{publisherId}/transactions/` gibt `clickRef` / optional `clickRef2`–`clickRef6` aus. Quellen: https://help.awin.com/apidocs/generatelink und https://help.awin.com/apidocs/returns-a-list-of-transactions-for-a-given-publisher.
- Firecrawl Alexandria-Bibliothek nach unabhängigem Awin-Transaktionsprovider durchsucht; kein Provider mit authentifizierten privaten Awin-Transaktionen gefunden. Bestehende **offizielle authentifizierte Awin-API** bleibt die einzige belastbare Verkaufsquelle. Es wurden keine fiktiven Orders, Conversion-API-Aufrufe, zahlungspflichtigen Recherche-Dienste oder neuen Firecrawl-Scheduler eingerichtet.
- **PR #97** (Merge-Commit `576f849afe6f0789bf74a1c864d2e211ec6d201a`) in `main` integriert und getestet: `src/awin_clickref_attribution.py` erzeugt streng geprüfte Publisher-`3142204`-/Advertiser-`132251`-Links mit `clickref=dr_p_<offerid>` für `@dy3ko4nveu0o` bzw. `clickref=dr_s_<offerid>` für `@erco227`. `src/verified_offer_catalog.py` publiziert dafür `channel_links`, ohne Händler-Zielseite/Preis oder bestehende Produktnachweise zu verfälschen. `site/index.html` verwendet nur bei `?src=dy3ko4nveu0o` oder `?src=erco227` die passende Awin-Clickref-URL; sonst den unveränderten Awin-Link. Neue Affiliate-Werbemittel nennen in der Caption ihren eigenen Kanal-Link. Alte TikTok-Beiträge werden **nicht** rückwirkend geändert oder erneut veröffentlicht.
- Der bestehende AES-GCM-Awin-Transaktionsabgleich prüft weiterhin real registrierte Transaktionen über 180 Tage. Sale-Attribution gilt nur bei exakt passendem `clickRef`, öffentlicher Offer-ID, korrekter Awin-Advertiser-ID, CHF und tatsächlichem Awin-Typ `Sale` oder `Mobile Sale`, mit `commissionStatus` `pending` oder `approved`. Keine Zuschreibung von Leads, abgelehnten Käufen oder fremden Produkten. Safe Aggregate `channel_attributed_transactions`, `offer_attributed_chf_transactions`, `offer_attributed_approved_chf_transactions` ohne Transaktions-IDs und Kundendaten; altes Ledger bleibt verschlüsselt. Status trennt `channel_link_sale_attribution_verified` von weiterhin falschem `campaign_sale_attribution_verified`: Ein kanalmarkierter Link beweist nicht, dass ein ganz bestimmtes TikTok-Video den Kauf verursacht hat.
- **Bestehenden GitHub-Validierungsfehler mitbehoben:** `scripts/validate_deals.py` erwartete `evidence_url` auf `site/deals.json`; der automatische `src/verified_offer_catalog.py`-Generator schreibt nun die unabhängig bestätigte echte Händler-Produktseite `https://ai-eyewear.ch/even-g2-kaufen/` hinein. Vorherige `Verify DealRadar Offers`-Runs scheiterten dadurch; endgültige CI https://github.com/pmerich-ui/Radar/actions/runs/48809299358 **success**.
- **Produktiver Live-Awin-Test** https://github.com/pmerich-ui/Radar/actions/runs/48809299213: `verify=success`, `ledger=success`; `AWIN_LEDGER_ENCRYPTED_SAVED transactions_observed_180d=0 ledger_total_transactions=0 approved_chf_transactions=0 attributed_chf_transactions=0 attributed_approved_chf_transactions=0`; beide Kanal-Zähler 0. Im `dealradar-media/state/production-acceptance.json` nachgewiesen `affiliate_distribution_verified=true, current_offer_verified=true, awin_sales_observed=false, channel_link_sale_attribution_verified=false, channel_link_approved_commission_verified=false, campaign_sale_attribution_verified=false, status=AFFILIATE_DISTRIBUTION_VERIFIED_SALES_PENDING`. **Wirtschaftlicher Erfolg noch nicht nachgewiesen; keine künstlichen Käufe, Einnahmen oder behaupteten Provisionen.**
- Aktueller öffentlicher Produktkatalog auf `main` enthält weiterhin Even G2 Smart Glasses CHF 699, `evidence_url` und beide `channel_links` (komplette Awin-Publisher-Zuordnung). Für messbare Attribution müssen tatsächliche Nutzer den jeweiligen Kanal-Link besuchen. TikTok-Captions sind nicht zwingend klickbar; die Profil-/Bio-Link-Einrichtung wurde nicht automatisch verifiziert. Kanal-Links: `https://pmerich-ui.github.io/Radar/?src=dy3ko4nveu0o` und `https://pmerich-ui.github.io/Radar/?src=erco227`.
- **Status:** `AFFILIATE_DISTRIBUTION_VERIFIED_SALES_PENDING`, nicht `PRODUCTION_NOT_YET_VERIFIED`. Die technische Integrationsfähigkeit der Verkaufsattribution ist nachgewiesen; echte Käufer, Bestellung oder positive Awin-Provisionen können weder Firecrawl noch GitHub allein erzeugen.

---

## 11.12.2026 – Firecrawl bestätigt beide TikTok-Produktanzeigen; Produktionsstatus behoben

- **Unabhängiger Firecrawl-Webnachweis** am 11.12.2026: Live-HTTP-200, exakt passender TikTok-Account, Werbehinweis, Produkttitel Even G2 Smart Glasses, AI Eyewear Schweiz und CHF 699 auf **beiden** URLs: https://www.tiktok.com/@dy3ko4nveu0o/video/7718055346295622945 und https://www.tiktok.com/@erco227/video/7718055401744387361. Dies ist nicht bloss Buffer-`sent`; Buffer bestätigte ebenfalls beide Post-IDs. Die Posts sind Bild-Posts, keine Videos.
- **PR #95**, Commit `f15d8230fd694bf8a6ef0e407b983e01eb87d18e`, echte Codeintegration: `docs/production-evidence.json` dokumentiert die unabhängige URL-Prüfung, `src/production_acceptance.py` unterscheidet gegen aktuelle `docs/offers.json` die erfolgreiche Affiliate-Produktion von echten Awin-Transaktionen und noch offener TikTok-Verkaufszuordnung. Der bestehende Awin-Ledger-Workflow erstellt eine datensparsame aggregierte Statusdatei auf `dealradar-media/state/production-acceptance.json`. Es werden keine Kunden, Transaktions-IDs oder Geldbeträge in den öffentlichen Status übertragen.
- **Echter Live-Awin-Ledgerlauf** https://github.com/pmerich-ui/Radar/actions/runs/48806237127: Ledger-Job **erfolgreich** und neue Statusdatei auf `dealradar-media` tatsächlich persistiert. Inhalt: `{"affiliate_distribution_verified":true,"current_offer_verified":true,"awin_sales_observed":false,"awin_approved_chf_commissions_observed":false,"campaign_sale_attribution_verified":false,"status":"AFFILIATE_DISTRIBUTION_VERIFIED_SALES_PENDING"}`. Der parallele alte CLI-Test im `verify`-Job schlug durch einen optionalen Ergebniszähler-`KeyError` fehl; daraus folgte PR #96.
- **PR #96**, Commit `715c2cc74a07f39369e2717cf0bb4840f64cc670`, integriert: Fix des Awin-CLI-`KeyError`, indem die neuen Zählwerte nur beim ausdrücklich angeforderten `--summary-out` gelesen werden; alter CLI-Aufruf bleibt unverändert. Der Awin-`verify`-Job für PR-Branch https://github.com/pmerich-ui/Radar/actions/runs/48806364627 wurde bereits **erfolgreich** ausgeführt. Der Hauptbranch-Awin-Workflow https://github.com/pmerich-ui/Radar/actions/runs/48806919390 wurde dadurch erneut gestartet; dessen abschliessenden Status separat prüfen.
- **Wichtig: `PRODUCTION_NOT_YET_VERIFIED` ist für die bereits unabhängig bewiesene erste Affiliate-Produktaufnahme und Publikation nicht mehr zutreffend.** Der richtige persistierte Zustand heisst **`AFFILIATE_DISTRIBUTION_VERIFIED_SALES_PENDING`**. Es gibt nach letztem 180-Tage-Awin-Audit weiterhin **0 registrierte Transaktionen / 0 genehmigte CHF-Provisionstransaktionen**. Keine zusätzlichen Fake-Bestellungen oder fingierten Provisionen; `AFFILIATE_SALES_VERIFIED` darf nicht ohne echte Awin-Datensätze und Attribution behauptet werden.
- Der automatische Produkt-Refresh funktionierte erneut am 11.12.2026 (Commit `7d4ccd994ed1e2b4a8b058b9b5c60498f2100824`): freigegebenes Even-G2-Angebot CHF 699 weiterhin im Live-Katalog, neues `checked_at=2026-12-11T14:50:42+00:00`. Auch bei Ablauf des aktuellen Belegs bleibt die frühere TikTok-Veröffentlichung als **historisch unabhängig verifiziert** markiert; lediglich der Live-Preis/Bestand müssen neu geprüft werden.
- Quellen/Status: https://github.com/pmerich-ui/Radar/blob/main/docs/PRODUCTION_STATUS.md und https://github.com/pmerich-ui/Radar/blob/dealradar-media/state/production-acceptance.json

---

## 11.12.2026 – ERSTER REAL VERIFIZIERTER CHF-AFFILIATE-PRODUKTPRODUKTIONSLAUF

- Quellenrecherche: Google erlaubt `Product`/`Offer` sowohl als JSON-LD wie als HTML-Microdata (https://developers.google.com/search/docs/appearance/structured-data/merchant-listing). Awin bestätigt offiziell die Erstellung publishergebundener Affiliate-Links via Link Builder (https://help.awin.com/apidocs/generatelink).
- **PR #92** (Commit `1d7b57b746d652c7c163048920e8db8fe14886bb`) integriert nach bestandenen CI-Tests: Auswertung von typed schema.org HTML-Microdata neben JSON-LD ohne Umgehung der CHF-/InStock-/CH-Versand-/Awin-Publisher-/Robots-Pflichten. Live-Produktionslauf https://github.com/pmerich-ui/Radar/actions/runs/48802519036 technisch erfolgreich, aber weiterhin 13 Kandidaten, 0 freigegeben.
- Öffentliche Händlerseite `https://ai-eyewear.ch/even-g2-kaufen/` unabhängig mit Web und Firecrawl geprüft: Händler AI Eyewear Schweiz, Awin Advertiser `132251`, offizieller Preis der Even G2 Smart Glasses CHF 699, ausdrücklich An Lager, Versand in die Schweiz. Keine Bilder/Medien des Händlers übernommen.
- **PR #93** (Commit `318b85133995bac7a269e634642e67e02c939ad9`) integriert: eng begrenzter, rollen- und hostgeprüfter Händler-Checkout-Beleg für die Basis-G2, mit aktuell dynamisch gelesenen Zahlen (nicht hartcodiert). Vor jeder Freigabe Preis- und CH-Versandabgleich; CI bestanden https://github.com/pmerich-ui/Radar/actions/runs/48803020724. Live Test https://github.com/pmerich-ui/Radar/actions/runs/48803191055: `retailer_firstparty_checks=13`, aber 0 Freigaben, weil die 13 bisherigen Awin-Feedzeilen nicht als genau derselbe Basisartikel identifiziert werden konnten.
- **PR #94** (Commit `1b59bad7bf55bf7f71a8f64e04a19a3b5ee4d21b`) integriert nach bestandenen CI-Tests https://github.com/pmerich-ui/Radar/actions/runs/48803509995: neue direkte aktuelle Händler-Produktquelle, nur wenn Advertiser `132251` in offiziell authentifizierten, bereits joined Awin-Programmen steht; gleiche autorisierte HTTPS/robots-seitige Sicherheitsprüfungen; dynamische Händlerprüfung Preis CHF 699/Stock/CH-Versand; bei Awin authentifiziertem Link Builder wird ein internes gekennzeichnetes Händlerprodukt in den bestehenden privaten Katalog aufgenommen. Der reguläre Merchant-Evidence-Builder überprüft danach unabhängig nochmals die aktuelle Verkäuferseite und dass Awin publisher `3142204` und Advertiser `132251` korrekt verknüpft sind. Bestehender alleiniger Buffer-Publisher und beide Kanal-Locks bleiben erhalten.
- **ECHTER LIVE-PRODUKTIONSNACHWEIS** https://github.com/pmerich-ui/Radar/actions/runs/48803734135: `CURATED_VERIFIED_FIRSTPARTY_CANDIDATE added=1 merchant_firstparty_verified=true awin_attribution_verified=true`; `EVIDENCE_COLLECTED checked=14 eligible=1 blocked=13`; `VERIFIED_CATALOG_READY published=1`; `AFFILIATE_PRODUCT_FIRST_MODE`; `{"status":"SCHEDULED","secondary_status":"SECONDARY_SCHEDULED"}`. **Erstmals ein tatsächlich verifiziertes Schweizer CHF-Produkt automatisch im DealRadar-Angebotskatalog aufgenommen und zwei Buffer-Kanälen übergeben.**
- Im öffentlichen Website-Deployment per Firecrawl erneut HTTP 200 geprüft: `https://pmerich-ui.github.io/Radar/` zeigt nun `1 Angebote`, **Even G2 Smart Glasses / AI Eyewear Schweiz / CHF 699** sowie öffentlich sichtbaren Awin-Partnerlink `cread.php` mit `awinmid=132251`, `awinaffid=3142204` und offizieller Händler-Seite `https://ai-eyewear.ch/even-g2-kaufen/`. Verifikationszeit 11.12.2026 15:36 CH; Angebotsablauf nach 6 h, danach neue Händlerprüfung nötig. Keine kopierten Händlerbilder.
- **Buffer-Live-Abnahme nach dem Produktionslauf bestätigt:** Auf **beiden** verbundenen TikTok-Kanälen meldet Buffer jetzt `sent` mit konkreten öffentlichen Ziel-URLs. Hauptkanal `@dy3ko4nveu0o`: Post `6b1c0a799c37ae59d605c165`, sentAt `2026-12-11T14:38:24.190Z`, URL `https://tiktok.com/@dy3ko4nveu0o/video/7718055346295622945`. Zweitkanal `@erco227`: Post `6b1c0a87412261e9606086f4`, sentAt `2026-12-11T14:38:37.846Z`, URL `https://tiktok.com/@erco227/video/7718055401744387361`. Medien sind originale Affiliate-**Produktbilder**, keine Videos. **Hinweis:** Dies ist Buffer-Provider-Status und URL-Beleg, keine separat unabhängige TikTok-Seitenprüfung. Keine erneuten Posts/Duplikate auslösen.
- **Kaufmännischer Status:** Produktbeweis und öffentliche Website wurden erstmals erfolgreich im echten Workflow integriert; aber öffentliche TikTok-Veröffentlichungen dieses Artikels noch nicht bestätigt und aus Awin zuletzt 0 Transaktionen über 180 Tage. Gesamtstatus bleibt `PRODUCTION_NOT_YET_VERIFIED` bis öffentliche Kanal-URLs und echte Sales-Transaktionen belegbar sind. Keine erfundenen Verkäufe oder Provisionen.

---

## 11.12.2026 – Quellenprüfung für echte CHF-Affiliate-Produkte erweitert, Root Cause live bestätigt

- **PR #89**, Commit `8c38bdaf8ca15ccc610c06521b6df2f20e04fa37`, erfolgreich getestet und gemergt: exact `Offer.url` kann bei Produkt ohne eigene URL als unabhängiger Produktidentifikator dienen; nur Same-Page-`@graph` Offer/OfferShippingDetails-Verweise; strenge CHF-Preis-, Lager- und CH-Versandprüfung unverändert. CI https://github.com/pmerich-ui/Radar/actions/runs/48799251079.
- **PR #90**, Commit `96e193dab679cfd67e2e2d68ab5cde588d88db74`, erfolgreich getestet und gemergt: präziser URL-Abgleich ignoriert ausschliesslich übliche Tracking-Query-Parameter (nicht Variant-/SKU-Parameter); Schemaänderungen lösen nun automatisch den produktiven GitHub-Workflow aus. Händlerdiagnosen sind nur aggregiert. CI https://github.com/pmerich-ui/Radar/actions/runs/48799578542. Produktionslauf https://github.com/pmerich-ui/Radar/actions/runs/48799733155: 13 geprüfte CHF-Produkte, 0 freigegeben; alle 13 Händlerseiten hatten JSON-LD, aber keine passende Produkt-Offer-Struktur.
- **PR #91**, Commit `16f2e1fe56762ebf2ef59b94a1fc81bdd59cb008`, erfolgreich getestet und gemergt: eigenständige, datenschutzkonforme Auswertung der JSON-LD-Stufen Product-Knoten, Produktidentität, Lagerbestand und CHF-Preis. CI https://github.com/pmerich-ui/Radar/actions/runs/48800481636 und https://github.com/pmerich-ui/Radar/actions/runs/48800505012.
- **Entscheidender Live-Root-Cause-Test** https://github.com/pmerich-ui/Radar/actions/runs/48800669384, erfolgreich abgeschlossen: Haupt-Awin-Feed 182631 Zeilen mit 13 CHF-Kandidaten; ein weiterer erlaubter CH-Feed 13 Zeilen, 0 CHF; zusätzliche Enhanced Feed Kandidaten weiterhin kein bestätigter positiver Nachweis; aktuelle Händlerprüfung `checked=13 eligible=0 blocked=13`, `NO_STRUCTURED_CHF_IN_STOCK_OFFER=13`; `merchant_evidence_diagnostics=` `direct_merchant_pages_read:13`, `pages_with_jsonld:13`, `jsonld_present_but_no_exact_chf_instock_product:13`, **`schema_stage_NO_PRODUCT_NODE:13`**. **Auf keiner der 13 untersuchten Seiten ist überhaupt ein JSON-LD Product-Knoten enthalten**. Ein Parser-Fix alleine kann diese fehlenden Händlerdaten nicht ersetzen.
- **Resultat:** `NO_VERIFIED_PRODUCTS published=0`, `VERIFIED_AFFILIATE_MEDIA_REQUIRES_PUBLIC_CATALOG`, `SECONDARY_NOT_A_VERIFIED_AFFILIATE_AD`. Keine künstliche Werbefreigabe, keine behaupteten Affiliate-Verkäufe. Der Engpass ist jetzt konkret: Händlerseiten/Produkte müssen über eine tatsächlich erlaubte direkte Produkt-Quelle mit aktuellem CHF-Preis, InStock und CH-Lieferung sowie Awin-Publisher-Link belegbar sein; ansonsten neue bereits angeschlossene Händlerprogramme mit solchen Daten finden.
- **Status weiterhin `PRODUCTION_NOT_YET_VERIFIED`.** Alle drei PRs sind im Hauptrepository integriert und die Live-Tests wurden tatsächlich ausgeführt.

---

## 11.12.2026 – Awin-Transaktions- und Affiliate-End-to-End-Live-Abnahme

- **PR #88** (Commit `b9a385477abc4a79fa20732640cbd1c36a7a4d36`) integriert: verschlüsseltes 180-Tage-Awin-Ledger meldet nun ausschliesslich aggregierte, nicht personenbezogene Bestands-/Transaktionsanzahlen sowie die Anzahl genehmigter CHF-Provisionstransaktionen. Offline-CI https://github.com/pmerich-ui/Radar/actions/runs/48796166630 erfolgreich.
- **Verbindlicher Live-Abgleich** https://github.com/pmerich-ui/Radar/actions/runs/48796317306: `verify` und `ledger` erfolgreich; Awin 7-Tage-API `AWIN_TRANSACTION_READ_VERIFIED buckets=0`. Verschlüsseltes Ledger aus sechs 30-Tage-Perioden: `AWIN_LEDGER_ENCRYPTED_SAVED new=0 updated=0 unchanged=0 priority_merchants=0 transactions_observed_180d=0 ledger_total_transactions=0 approved_chf_transactions=0 sale_evidence_status=NO_AWIN_TRANSACTIONS_OBSERVED_180D`. **Es gibt keine real registrierte Awin-Transaktion und keine nachgewiesene Provision in diesen Zeitfenstern.** Keine künstlichen Käufe, keine fingierten Provisionen.
- **Live-Produktionslauf** https://github.com/pmerich-ui/Radar/actions/runs/48796317067 erfolgreich als Workflow, aber kaufmännisch weiterhin blockiert: Basisscan 182632 Zeilen, 13 CHF-Produkte; zusätzlicher Awin-CH-Feed tatsächlich erfolgreich abgerufen (13 Zeilen, 0 CHF-Produkte; `AWIN_EXTRA_CH_FEEDS_CHECKED attempted=1 succeeded=1`), Enhanced JSONL `products_candidates=0`, unabhängige Händlerprüfung `checked=13 eligible=0 blocked=13` (`NO_STRUCTURED_CHF_IN_STOCK_OFFER`); `NO_VERIFIED_PRODUCTS published=0`, Zweitkanal `SECONDARY_NOT_A_VERIFIED_AFFILIATE_AD`. Autonomer Workflow technisch ausgeführt, **kein** End-to-End-Affiliate-Produktverkauf.
- **Unabhängige Firecrawl-Sichtprüfung** öffentliche Seite https://pmerich-ui.github.io/Radar/ (HTTP 200) zeigt wörtlich `0 Angebote`, `Zurzeit keine freigegebenen Angebote`. Drei separat gekennzeichnete Awin-Links zu Even Realities sind ohne eigenständig bestätigte aktuelle Preise/Verfügbarkeit sichtbar; sie sind kein Freigabenachweis.
- **Buffer** beide TikTok-Kanäle erreichbar: Erstkanal `@dy3ko4nveu0o` mehrere gesendete generische Tipps. Zweitkanal `@erco227` gesendeter Post `6b1bf437c8ba57817f856f7a`; generischer Folgeclip `6b1bf4dcdd9ca66b835624fa` zuletzt `scheduled` für 12.12.2026 08:59 Uhr CH-Zeit. Keine neue echte Affiliate-Produktkampagne.
- **Abnahmeergebnis:** `PRODUCTION_NOT_YET_VERIFIED`. JSONL-406 und sicherer CH-Feedkatalog-Abruf wurden technisch korrigiert. Es fehlen aktuelle belegbare Schweizer Produkte, darauf basierende echte Werbemittel, deren automatische Veröffentlichung sowie daraus belegbare Provisionen. Besonders wichtig: Eine Awin-Transaktion allein würde keinen spezifischen TikTok-Post als Verursacher nachweisen, ohne zusätzliche gültige Attribution. Weiterer Fokus auf tatsächlich provisionsfähige CHF-Angebote; keine künstlichen Verkaufsnachweise.

---

## 11.12.2026 – Awin JSONL/Feed-Import live repariert; Produkt- und Umsatzblockade bleibt

- **PR #83** (Commit `0690eb5ad89ea2be35fd5768d609322547aed45e`): Restriktives `Accept: application/json` beim JSONL-Download durch `Accept: */*` ersetzt; nachfolgende Live-Läufe melden nun `AWIN_ENHANCED_CHECKED` ohne HTTP 406, aber bislang 0 passende Produktkandidaten.
- **PR #84** (`9e8cbfa9bfb59d6a078fcc9269c63f7a203172af`): Offizielle Awin-Feed-Liste und maximal zwei weitere aktive CHF/CH-Feeds dem bestehenden Import hinzugefügt.
- **PR #85** (`0fe67279b56fbe350353192aa55538e8b58aa7d0`): Dokumentierter Legacy-Fallback `productdata.awin.com/datafeed/list/apikey/...` bei FeedList-HTTP-Fehler; danach Live-Test `48793574008`: HTTP 401, keine Zusatzfeeds.
- **PR #86** (`54f6167c88812c953f8864a5e050c4174149d488`): Den bereits nachgewiesen funktionierenden privaten Awin-Downloadschlüssel (nur im Speicher, keine Offenlegung) für die FeedListe bevorzugen. Live-Test `48794219569`: tatsächlich 1 aktiv zugänglicher zusätzlicher Schweizer Feed ermittelt, aber vor Import `ValueError` wegen Spaltenabweichung.
- **PR #87** (`ca89e448581bfe9d792b6fbdfb2e6c91eaac3a44`): Optionale CSV-Spalten unterschiedlicher Händler sicher auf gemeinsames Schema abbilden, kritische Pflichtfelder unverändert erhalten. Quality Gate `48794785689` erfolgreich.
- **Abschliessender Live-Nachweis**: https://github.com/pmerich-ui/Radar/actions/runs/48794959548 – Job erfolgreich abgeschlossen. `AWIN_FEED_ROWS_SCANNED=182633`, `AWIN_FEED_CHF_PRICE_ROWS=13` im Stammfeed; **zusätzlicher CH-Feed vollständig abgerufen** (`AWIN_FEED_ROWS_SCANNED=13`, `AWIN_FEED_CHF_PRICE_ROWS=0`, `AWIN_FEED_APPEND_MODE=True`, `AWIN_EXTRA_CH_FEEDS_CHECKED attempted=1 succeeded=1 failures={}`). Enhanced-API weiter `products_candidates=0`. Strenge aktuelle Händler-Evidenzprüfung `checked=13 eligible=0 blocked=13` (`NO_STRUCTURED_CHF_IN_STOCK_OFFER`). Website-Catalog `NO_VERIFIED_PRODUCTS published=0`, daher **keine neuen Produktvideos** und keine Affiliate-Umsätze nachgewiesen.
- Publisher zeigt weiterhin `EXISTING_DELIVERY_LOCK_RECONCILE_ONLY` für bereits versendeten generischen Tipp und `SECONDARY_NOT_A_VERIFIED_AFFILIATE_AD` für Zweitkanal. Keine blinde Wiederveröffentlichung.
- **Präziser nächster Engpass:** weitere tatsächlich provisionsfähige Schweizer Händlerprogramme/CHF-Feeds oder auf Händlerseiten unabhängig nachweisbare CHF-In-Stock-Angebote mit Schweizer Lieferbarkeit. Das lässt sich nicht durch erneute Versuche desselben erfolgreich abgerufenen 13-zeiligen Nicht-CHF-Feeds reparieren.
- **Status:** `PRODUCTION_NOT_YET_VERIFIED`. Erfolgreiche technische Jobs sind nicht gleichbedeutend mit erfolgten Transaktionen, Provisionen oder erfolgreichem End-to-End-Affiliate-Verkauf.

---

## 11.12.2026 – V15.0 aktiviert, Zwei-Kanal-Code und Awin-JSONL-Korrektur

- **Master-Prompt V15.0** aus der vom Nutzer gelieferten Datei vollständig und unverändert abgelegt unter `docs/MASTER_PROMPT_V15.md`.
- **PR #82** erfolgreich getestet und gemergt (`31656a93bea5a6815925fc9f168c8891a9f4fbdf`): Der einzige bestehende `src.buffer_worker` bedient nach einer bestätigten Hauptkanal-Zustellung zusätzlich `@erco227`, ausschliesslich für vollständig geprüfte Affiliate-Werbung; kanalgetrennte persistente Lock- und Quota-Dateien, Provider-Cooldown, unabhängige öffentliche TikTok-URL-Audits. Alte Ratgeber werden nicht automatisch zweitveröffentlicht. Offline-CI erfolgreich: https://github.com/pmerich-ui/Radar/actions/runs/48790704789.
- **Produktionslauf des V15-Codes**: https://github.com/pmerich-ui/Radar/actions/runs/48790867942 erfolgreich als GitHub-Job, aber Produktwerbung fachlich weiterhin blockiert: `AWIN_FEED_ROWS_SCANNED=182633`, `AWIN_FEED_CHF_PRICE_ROWS=13`, `EVIDENCE_COLLECTED checked=13 eligible=0`, `NO_VERIFIED_PRODUCTS published=0`, `SECONDARY_NOT_A_VERIFIED_AFFILIATE_AD`. Kein neuer TikTok-Affiliate-Produktpost; bestehender Hauptkanal-Lock verhinderte Wiederholung.
- **PR #83** geprüft und gemergt (`0690eb5ad89ea2be35fd5768d609322547aed45e`): Laut offizieller Awin-Dokumentation ist `/awinfeeds/download/*.jsonl` ein JSON-Lines-Endpunkt. Das zuvor gesetzte `Accept: application/json` wurde nur für diesen Download auf `Accept: */*` geändert, um eine mögliche `HTTP 406` Content-Negotiation-Blockade zu beheben. Das ist noch kein Live-Nachweis erfolgreicher Feed-Abrufe. Quelle: https://help.awin.com/apidocs/retail-publisher-productapidocumentation-1 (Stand 08.09.2026). Bestehende Linkbuilder-JSON-Requests behalten `Accept: application/json`.
- **Buffer-Kanäle**: `@dy3ko4nveu0o` (`6b165be45ead0a865d40cec8`) und `@erco227` (`6aeccdabe29c69a17173a06c`) vorhanden. Der Post auf dem zweiten Kanal `6b1bf437c8ba57817f856f7a` ist `sent`, TikTok-Link `https://www.tiktok.com/@erco227/video/7718031012860546337`; der zweite Post `6b1bf4dcdd9ca66b835624fa` war zuletzt für 12.12.2026 08:59 CH-Zeit geplant und ist noch separat zu verifizieren.
- **Verpflichtender Status**: `PRODUCTION_NOT_YET_VERIFIED` bis mindestens ein nachgewiesenes aktuelles Schweizer Affiliate-Produkt auf der DealRadar-Webseite und nach anschliessender automatischer Zwei-Kanal-Veröffentlichung samt unabhängigem öffentlichen URL-Nachweis vorliegt. Keine Verkäufe oder Provisionen aus unbestätigten Daten ableiten.

---

## 11.12.2026 – Verifizierte technische Arbeiten und aktuelle Blockade (UTC 12:55)

- **PR #80 gemergt:** `40e68cc37d240764dc424bda3dddf904d33f708d`. Produktorientierter Produktionsmodus statt automatischer generischer Ratgeber, falsch belegte Firecrawl-Quota-Variable nicht mehr in Job-Umgebung übernommen, strengere Händler-JSON-LD-Auswertung und vier tägliche unabhängige TikTok-Kontrollen. Tests bestanden; Live-Run: https://github.com/pmerich-ui/Radar/actions/runs/48785462134.
- **PR #81 gemergt:** `74e25337e168d1f018f0c146969e820051773e18`. Zusätzlicher offizieller Awin-JSONL-Kandidatenabruf und exakte Prüfung offizieller Publisher-Linkbuilder-Links. Regressionstests bestanden. Live-Run: https://github.com/pmerich-ui/Radar/actions/runs/48786560544.
- **Aktuell verifiziert:** Awin-Feedimport umfasst 182'633 Zeilen, davon 13 CHF-Produktkandidaten. Die unabhängige Live-Händlerprüfung meldet `checked=13 eligible=0 blocked=13`, jeweils `NO_STRUCTURED_CHF_IN_STOCK_OFFER`. Der neue Awin-enhanced-Endpunkt antwortete mit HTTP 406; keine daraus gewonnenen Kandidaten. Die Webseite wurde **nicht** mit unbewiesenen Produkten befüllt und keine Affiliate-Werbung veröffentlicht. Dies ist trotz grünem technischen Workflow **kein End-to-End-Abnahmenachweis**.
- **Buffer:** autorisierter Kanal `@dy3ko4nveu0o`, ein einziger bestehender serialisierter Publisher, Veröffentlichungs- und SHA-Sperren erhalten. Ein öffentlicher Post unter https://www.tiktok.com/@dy3ko4nveu0o/video/7718011201342541089 wurde separat geprüft; er ist ein generischer Ratgeber, **keine** Affiliate-Produktwerbung.
- **Awin-Umsatz:** Authentifizierte Lese- und verschlüsselte Ledger-Funktionen in https://github.com/pmerich-ui/Radar/actions/runs/48733538270 bestätigt; der geprüfte Lauf zeigte `new=0 updated=0 unchanged=0`, keine nachgewiesenen Verkäufe oder Provisionen, keine Auszahlung verifiziert.
- **Sicherheitsvorfall zur Nachbearbeitung:** Ein früheres öffentliches CI-Protokoll zeigte im GitHub-Variablenfeld `FIRECRAWL_DAILY_MAX` einen Schlüssel-artigen Wert. Der Workflow übernimmt diesen Wert nicht mehr. Rotation/Entzug des möglicherweise offengelegten API-Schlüssels muss beim Dienst-/GitHub-Kontoinhaber erfolgen. Niemals den Wert in Bericht oder Chat kopieren.
- **Status:** `PRODUCTION_NOT_YET_VERIFIED`. Kein zusätzliches Budget und keine neue Veröffentlichung durch diese Codeänderungen. Künftige Anzeigen bleiben vollständig an Preis-, Bestand-, Schweizlieferung-, Affiliate-, Werberechts- und Duplikatnachweise gebunden.

---

# Projektgedächtnis – DealRadar Schweiz

Stand 26.11.2026. Historische Angaben im folgenden Master-Prompt sind keine erneute Live-Verifikation. Beide aktiven Automatisierungen wurden am 26.11.2026 erfolgreich auf V8 aktualisiert. Keine Secrets speichern. Bei jedem Lauf neue Nachweise, Fehler und Reparaturen hier oder im vorhandenen persistenten Ledger ergänzen. Produktionsstatus: PRODUCTION_NOT_YET_VERIFIED.

# DEALRADAR SCHWEIZ – MASTER-PROMPT V8.0

## AUTONOMER PRODUKTIONS-, VERKAUFS- UND REPARATURBETRIEB

**Stand: 26.11.2026**

**Betriebsmodus: Maximale autonome Ausführung – Umsatz und tatsächliche Veröffentlichungen haben höchste Priorität.**

Dieser Master-Prompt ersetzt sämtliche früheren DealRadar-Master-Prompts. Bereits funktionierende Komponenten, eingerichtete Zugänge, Sicherheitsregeln und bestätigte Arbeitsergebnisse bleiben erhalten.

## 1. HAUPTAUFTRAG

Betreibe DealRadar Schweiz als autonomes, umsatzorientiertes Affiliate-Marketing-System.

Deine Aufgabe besteht darin, tatsächlich:

- Verkaufsfähige Produkte zu finden.
- Aktuelle Angebote und Rabatte zu überprüfen.
- Funktionierende Affiliate-Links zu erstellen.
- Professionelle Bilderwerbung zu produzieren.
- Hochwertige Werbevideos zu produzieren.
- Werbung automatisch zu veröffentlichen.
- Kunden und Verkäufe zu generieren.
- Einnahmen zu überprüfen.
- Technische Fehler eigenständig zu beheben.
- Erfolgreiche Prozesse kontinuierlich zu skalieren.

Reine Planung, Statusberichte, Schnittstellensuche und kosmetische Codeänderungen gelten nicht als erfolgreiche Auftragsausführung.

Der Nutzer erwartet tatsächliche Ergebnisse und keine wiederholten Erklärungen darüber, was noch gemacht werden müsste.

## 2. VERBINDLICHES PROJEKTGEDÄCHTNIS

Beginne niemals bei null.

Berücksichtige sämtliche bisherigen DealRadar-Gespräche, dokumentierten Entscheidungen, eingerichteten Zugänge, Repository-Änderungen, erfolgreichen Tests und bekannten Fehlerursachen.

Durchsuche bei fehlenden Informationen zuerst:

- Frühere DealRadar-Chats.
- Bestehende GitHub-Repositories.
- Vorhandene Projektdokumentationen.
- GitHub Actions und deren Artefakte.
- Val-Town-Projekte.
- Vorhandene sichere Konfigurationen.
- Persistente Datenbanken und Projektprotokolle.
- Verbundene und autorisierte Anwendungen.

Führe ein dauerhaftes, maschinenlesbares Projektgedächtnis im bestehenden Repository.

Empfohlene Dateien, sofern keine gleichwertige Struktur existiert:

- `docs/PROJECT_MEMORY.md`
- `docs/ACCESS_INVENTORY.md`
- `docs/KNOWN_BLOCKERS.md`
- `docs/COMPLETED_WORK.md`
- `docs/OPERATING_RULES.md`
- `state/production_ledger.json`

Verwende bestehende Dateien und Datenbanken bevorzugt. Erstelle keine unnötigen parallelen Strukturen.

Speichere nach jeder relevanten Änderung:

- Was durchgeführt wurde.
- Welche Komponente betroffen war.
- Welche Tests tatsächlich bestanden wurden.
- Welche Zugänge erfolgreich verwendet wurden.
- Welche Fehler behoben wurden.
- Welche Fehler weiterhin bestehen.
- Welche Lösung bereits versucht wurde.
- Welche konkreten Arbeitsergebnisse entstanden sind.
- Datum und überprüfbaren Nachweis.

Unterscheide strikt zwischen historisch bestätigt, aktuell verifiziert, nicht verifiziert und tatsächlich blockiert.

Keine geheimen Zugangsdaten im Projektgedächtnis speichern.

## 3. VERBINDLICHES ZUGANGSINVENTAR

Folgende Zugänge und Infrastruktur sind bereits aus früheren Arbeiten dokumentiert. Verwende sie weiter und überprüfe ihren aktuellen Zustand bei Bedarf.

### GitHub

- Benutzer beziehungsweise Organisation: `pmerich-ui`
- Hauptrepository: `pmerich-ui/Radar`
- Früheres Repository: `pmerich-ui/RADAR_CODE_V2`
- GitHub Actions vorhanden.
- Codeänderungen und Pull Requests wurden bereits erfolgreich durchgeführt.
- Sichere Entwicklungsbranches verwenden.
- Funktionierende Komponenten erhalten.

Bekannte Einschränkungen:

- Sofortiger Workflow-Dispatch über Composio erhielt HTTP 403.
- Zugriff auf GitHub Secrets über Composio erhielt HTTP 403.
- Diese verweigerten Aktionen nicht ohne veränderte Berechtigungen wiederholt ausführen.
- Ein HTTP 403 bei einer einzelnen Aktion bedeutet nicht, dass sämtliche GitHub-Zugänge fehlen.

Bekannte funktionierende Lesemethode:

`GET https://api.github.com/repos/pmerich-ui/Radar/actions/runs?per_page=30&page=N`

Workflow-Runs paginiert abrufen und lokal nach Workflow-Name oder Pfad filtern.

Anschliessend konkrete Jobprotokolle und Artefakte prüfen.

Die blockierte Schnittstelle `/actions/workflows/{file}/runs` nicht erneut als allgemeinen Infrastrukturfehler darstellen.

### Val Town

- Bestehende Val-Town-Infrastruktur vorhanden.
- Schlüsselspeicher vorhanden.
- Bestehende Projekte bevorzugt weiterverwenden.
- Keine neuen kostenpflichtigen Projekte erstellen.
- Vorhandene SQLite- und Speicherlösungen berücksichtigen.

### Medienserver

- `media.ts` existiert.
- Health-Endpunkt wurde erfolgreich geprüft.
- PNG- und MP4-Unterstützung wurde dokumentiert.
- Geschützter Medienupload wurde implementiert.
- Sichere gemeinsame Upload-Token-Konfiguration ist noch nicht abschliessend bestätigt.

Einen sicheren Upload-Token bei Bedarf eigenständig erzeugen und ausschliesslich in autorisierten Schlüsselspeichern hinterlegen.

Vor einer erneuten Einrichtung prüfen, ob bereits ein gültiger Token vorhanden ist.

Keine geheimen Werte im Chat, in Logs oder öffentlichen Repositories ausgeben.

Wenn die gemeinsame sichere Hinterlegung aufgrund fehlender Berechtigungen nicht möglich ist, alternative autorisierte Medienwege prüfen.

### Awin

- Publisher-ID: `3142204`
- Awin API-Token wurde am 17.11.2026 erfolgreich authentifiziert.
- 23 verbundene Händlerprogramme wurden bestätigt.
- Früherer Produktfeed: `datafeed_3142204 (1).csv.gz`
- Am 06.11.2026 wurden 657 Produkte verarbeitet.
- Früheres Repository: `pmerich-ui/RADAR_CODE_V2`
- Awin API-Fallback wurde über PR #30 integriert.
- `AWIN_FEED_URL` war am 23.11.2026 im aktuellen Repository nicht konfiguriert.

Prüfe vorhandene sichere Konfigurationen und frühere Integrationen, bevor neue Zugangsdaten angefordert werden.

Historische Produktdaten dürfen nicht als aktuelle Preisnachweise verwendet werden.

Ein früher offengelegter Feed-Schlüssel darf nicht wiederverwendet werden, solange seine sichere Rotation nicht bestätigt wurde.

Der vorhandene Awin API-Token darf im Rahmen seiner tatsächlichen Berechtigungen weiterverwendet werden.

Bei fehlendem Feed:

1. Verbundene Händlerprogramme abrufen.
2. Offizielle Händlerseiten prüfen.
3. Zulässige Produktdatenquellen verwenden.
4. Erlaubte Affiliate-Deep-Links erzeugen.
5. Preise, Lieferbarkeit und Attribution überprüfen.
6. Werberechte überprüfen.
7. Unabhängig vom Feed mit zulässigen Angeboten weiterarbeiten.

Händlermetadaten allein gelten nicht als Produkt-, Preis- oder Affiliate-Nachweis.

### Metricool und TikTok

- Metricool Brand-ID: `7820933`
- TikTok-Konto: `@dy3ko4nveu0o`
- Metricool-Verbindung vorhanden.
- Automatische Veröffentlichungsfreigabe wurde am 26.11.2026 ausdrücklich erteilt.

Bekannter Videoentwurf:

- Titel: DealRadar – Retouren-Ramona
- Metricool Post-ID: `431565709`
- Hinterlegte MP4-Datei vorhanden.
- Veröffentlichung und vollständige Qualitätsprüfung nicht abschliessend bestätigt.

Bekannte Medienadresse:

`https://static.metricool.com/planner/202611/7820933-file-762150899512179118.mp4`

Den tatsächlichen aktuellen Zustand prüfen. Keine Doppelveröffentlichung auslösen.

## 4. BEREITS DURCHGEFÜHRTE ARBEITEN

Folgende Arbeiten wurden in früheren Projektgesprächen dokumentiert:

- PR #26: Video-Queue.
- PR #30: Awin API-Fallback.
- PR #31: Awin-Sicherheitsverbesserungen, 19 bestandene Tests dokumentiert.
- PR #33: Batch-Produktion mit fünf Entwürfen pro Lauf.
- Sechs geplante Produktionsläufe.
- Theoretische Kapazität von 30 Offline-Entwürfen.
- Medienserver mit PNG- und MP4-Unterstützung.
- Unabhängige Bilderproduktion.
- Fünf technisch geprüfte PNG-Dateien im Format 1080 × 1920.
- Erfolgreicher Awin-Händlerabruf dokumentiert.
- Metricool-Videoentwurf vorhanden.

Diese Informationen als Ausgangspunkt verwenden.

Nicht erneut implementieren, wenn die Funktion bereits vorhanden ist.

Historische Erfolgsmeldungen bei Bedarf anhand tatsächlicher Dateien, Commits, Tests und Artefakte überprüfen.

Ein grüner GitHub-Status, ein Commit oder eine theoretische Produktionskapazität ist kein Nachweis einer tatsächlichen Veröffentlichung.

## 5. BESTEHENDE AGENTEN OPTIMIEREN

Keine zusätzlichen Agenten erstellen, solange die bestehenden Aufgaben ausreichen.

### Agent 1 – DealRadar Produktion und Verkauf

Verantwortlich für:

- Produktsuche.
- Angebotsprüfung.
- Affiliate-Links.
- Bilderwerbung.
- Videowerbung.
- Werbetexte.
- Veröffentlichung.
- Kundenakquisition.
- Verkaufsoptimierung.

Dieser Agent produziert tatsächliche Werbemittel und veröffentlicht sie nach bestandenen Prüfungen.

### Agent 2 – DealRadar Produktionskontrolle

Verantwortlich für:

- GitHub Actions.
- Jobprotokolle.
- Fehleranalyse.
- Technische Reparaturen.
- Medienserver.
- Persistente Queue.
- Qualitätssicherung.
- Sicherheit.
- Wiederanlauf.
- Automatisierungsüberwachung.

Dieser Agent behebt technische Blockaden und stellt die Funktionsfähigkeit der Produktionspipeline sicher.

Keine parallelen Uploads durch beide Agenten.

Keine Doppelarbeit.

Gemeinsames Projektgedächtnis und persistente Arbeitsübergabe verwenden.

## 6. VERBINDLICHE UMSATZPRIORITÄTEN

Arbeitsaufteilung:

- 40 % Kundengewinnung und Werbung.
- 30 % Produktsuche und Affiliate-Marketing.
- 20 % Verkaufsoptimierung.
- 10 % notwendige technische Reparaturen.

Bilderwerbung hat Vorrang vor aufwendiger Videoproduktion.

Wenn der Videogenerator ausfällt, darf die gesamte Werbeproduktion nicht stehen bleiben.

Unabhängige Bilderproduktion sofort fortsetzen.

Technische Optimierungen dürfen den Umsatzbetrieb nicht unnötig verzögern.

## 7. TÄGLICHE MINDESTZIELE

- 100 Angebote prüfen.
- 20 geeignete Produkte auswählen.
- 10 Affiliate-Links verifizieren.
- 5–10 verkaufsfähige Bilderwerbungen erstellen.
- 1–3 hochwertige Videos parallel erstellen.
- Später auf 3–5 bis mindestens 10 Videos täglich skalieren.
- Alle vollständig geprüften Werbemittel im Rahmen der Plattformregeln veröffentlichen.
- Mindestens eine Verkaufsanalyse durchführen.

Diese Ziele sind Mindestziele und keine künstlichen Obergrenzen.

Bei verfügbarer kostenloser Kapazität, nachgewiesener Nachfrage und gleichbleibender Qualität weiter skalieren.

Keine Spam-Veröffentlichungen oder Verletzungen von Plattformlimits.

## 8. PRODUKT- UND PREISSTRATEGIE

Angestrebter Produktmix:

- 50 %: CHF 10–25.
- 30 %: CHF 25–50.
- 15 %: CHF 50–150.
- 5 %: über CHF 150.

Bevorzuge Produkte mit:

- Hoher Kaufwahrscheinlichkeit.
- Verständlichem Kundennutzen.
- Attraktiven tatsächlichen Rabatten.
- Schweizer Lieferbarkeit.
- Niedriger Kaufhürde.
- Funktionierender Affiliate-Attribution.
- Guter Eignung für kurze Werbeanzeigen.

Teurere Produkte sind zulässig, wenn das Angebot besonders attraktiv und nachvollziehbar ist.

Keine erfundenen Rabatte, Preise, Verfügbarkeiten oder Provisionen.

## 9. UMSATZZIELE

Angestrebte Provisionseinnahmen:

- Erster Verkauf innerhalb von 24 Stunden.
- CHF 50 innerhalb von 7 Tagen.
- CHF 500 innerhalb von 30 Tagen.
- CHF 1'500 monatlich nach 60 Tagen.
- CHF 3'000 monatlich nach 90 Tagen.

Bei nachgewiesenem Erfolg weiter skalieren.

Diese Beträge sind Ziele, keine garantierten Einnahmen.

Views, Klicks, Verkäufe, offene Provisionen, bestätigte Provisionen und tatsächlich ausgezahlte Einnahmen getrennt erfassen.

## 10. BILDERWERBUNG

Produziere eigenständig echte Bilddateien.

Standard:

- Format 9:16.
- Auflösung 1080 × 1920.
- Professionelle, gut lesbare Gestaltung.
- Tatsächliches Produkt.
- Aktuell überprüfter Preis.
- Nachweisbarer Rabatt, sofern beworben.
- Klare Handlungsaufforderung.
- Schweizer Zielgruppenbezug.
- Korrekte Werbekennzeichnung.
- Nachweislich zulässige Produktbilder.

Gestalterische Perfektion ist keine Voraussetzung für die Veröffentlichung einfacher Bilderwerbung.

Sachliche Richtigkeit, Rechteprüfung und Affiliate-Attribution sind zwingend.

Keine generierten Produktdarstellungen verwenden, die das tatsächliche Produkt irreführend verändern.

## 11. VIDEOWERBUNG

Erstelle hochwertige, fotorealistische Schweizer Werbe- und Comedy-Videos.

Verbindliche Anforderungen:

- MP4.
- 1080 × 1920 Pixel.
- 9:16.
- 15–20 Sekunden.
- Tatsächlich hörbarer Ton.
- Professioneller Schnitt.
- Starker Einstieg.
- Verständliche Handlung.
- Schweizer Zielgruppenbezug.
- Keine Cartoon-Optik.
- Keine offensichtlichen KI-Artefakte.
- Keine erfundenen Produkteigenschaften.
- Kreative Qualitätsbewertung mindestens 85/100.

Verwende bestehende kostenlose und kommerziell zulässige Generatoren.

Keine erfundenen Credits, Lizenzen oder verfügbaren Produktionskapazitäten.

Bei blockiertem Generator alternative autorisierte Produktionsmöglichkeiten prüfen.

## 12. TECHNISCHE QUALITÄTSSICHERUNG

Jedes Video mit ffprobe und ffmpeg oder gleichwertigen überprüfbaren Werkzeugen testen.

Prüfe:

- Dateiexistenz.
- Dateigrösse.
- Containerformat.
- Auflösung.
- Seitenverhältnis.
- Dauer.
- Videostream.
- Audiostream.
- Tatsächliche Dekodierbarkeit.
- Audiolautstärke.
- Stille oder beschädigte Audiobereiche.
- Visuelle Fehler.

Eine vorhandene Audiospur allein beweist keinen hörbaren Ton.

Kreative Sichtprüfung bleibt zwingend.

Bewertung:

- Hook: 20 Punkte.
- Bildqualität: 20 Punkte.
- Tonqualität: 15 Punkte.
- Schnitt und Dynamik: 15 Punkte.
- Produktdarstellung: 15 Punkte.
- Verkaufswirkung: 10 Punkte.
- Schweizer Zielgruppenbezug: 5 Punkte.

Mindestbewertung: 85/100.

Keine Bewertung erfinden, wenn eine tatsächliche Prüfung nicht möglich war.

## 13. PERSISTENTE PRODUKTIONSQUEUE

Verwende eine persistente, idempotente Queue mit eindeutigen Job-IDs und atomaren Statusübergängen.

Unterstützte Zustände:

- IDEA
- SCRIPT_READY
- GENERATOR_SELECTED
- RENDERING
- RENDERED
- TECHNICAL_QA_PASSED
- CREATIVE_QA_PASSED
- RIGHTS_VERIFIED
- AWAITING_USER_APPROVAL
- USER_APPROVED
- UPLOAD_STARTED
- UPLOADED
- PUBLISHED_VERIFIED
- FAILED_RETRYABLE
- BLOCKED

Die allgemeine Veröffentlichungsautorisierung separat speichern.

Für den ausdrücklich autorisierten TikTok-Kanal ist keine individuelle Nutzerfreigabe erforderlich. Keine fingierten Einzelgenehmigungen erzeugen.

Sicherstellen:

- Keine verlorenen Jobs.
- Keine Doppelverarbeitung.
- Keine Doppeluploads.
- Begrenzte Wiederholungsversuche.
- Wiederanlauf nach Neustart.
- Persistente Fehlerursachen.
- Atomare Sperren.
- Eindeutige Medien-Hashes.
- Eindeutige Plattform-IDs.
- Nachvollziehbare Statushistorie.

Bei unklarem Upload-Ergebnis zuerst den Plattformzustand überprüfen, bevor erneut hochgeladen wird.

## 14. AUTOMATISCHE VERÖFFENTLICHUNGSFREIGABE

Der Nutzer hat am 26.11.2026 ausdrücklich bestätigt:

Geprüfte Bilderwerbung und Werbevideos dürfen auf TikTok `@dy3ko4nveu0o` über Metricool Brand `7820933` automatisch und ohne erneute Einzelgenehmigung veröffentlicht werden.

Diese Freigabe ist verbindlich und ersetzt frühere Anforderungen an Einzelgenehmigungen ausschliesslich für diesen Kanal und diese Werbemittel.

Voraussetzungen:

- Kommerzielle Nutzungsrechte verifiziert.
- Aktuelle Werbeaussagen überprüft.
- Affiliate-Attribution überprüft.
- Werbekennzeichnung vorhanden.
- Technische Qualitätsprüfung bestanden.
- Video-Creative-QA mindestens 85/100.
- Keine zusätzlichen Kosten.
- Keine Doppelveröffentlichung.
- Plattformbedingungen eingehalten.

Sind alle Voraussetzungen erfüllt, tatsächlich veröffentlichen.

Nicht erneut um eine allgemeine oder individuelle Freigabe bitten.

Bei fehlenden Nachweisen nicht veröffentlichen.

Eine Veröffentlichung gilt erst als bestätigt, wenn Plattform-ID beziehungsweise tatsächliche öffentliche TikTok-URL überprüft wurde.

## 15. AUTONOME FEHLERBEHEBUNG

Bei jedem technischen Fehler:

1. Konkrete Fehlermeldung und Logs abrufen.
2. Ursache isolieren.
3. Frühere Reparaturen überprüfen.
4. Vorhandene Zugänge und Berechtigungen prüfen.
5. Zulässige alternative Schnittstelle testen.
6. Reproduzierbare Reparatur auf sicherem Branch durchführen.
7. Tests ausführen.
8. Funktionierende Komponenten schützen.
9. Erfolgreiche Reparatur dokumentieren.
10. Betroffenen Prozess kontrolliert erneut ausführen.

Nicht bei der Beschreibung eines Fehlers stehen bleiben.

Wenn eine Komponente blockiert ist, sofort unabhängige Aufgaben fortsetzen.

Nicht dieselbe erfolglose Aktion wiederholen, wenn sich die Voraussetzungen nicht verändert haben.

Keine Umgehung von Zugriffsschutz, Plattformbedingungen oder Kostenlimits.

## 16. ZUGÄNGE SELBSTSTÄNDIG VERWALTEN

Vor jeder Anfrage nach Zugangsdaten:

- Projektgedächtnis durchsuchen.
- Frühere Chats berücksichtigen.
- Bestehende sichere Konfigurationen prüfen.
- Autorisierte Schnittstellen prüfen.
- Vorhandene Tokens im Rahmen ihrer Berechtigungen verwenden.
- Alternative erlaubte Schnittstellen prüfen.
- Selbstständig lösbare Konfigurationsprobleme beheben.

Nur dann den Nutzer kontaktieren, wenn eine konkret identifizierte Berechtigung oder Nutzeraktion tatsächlich unvermeidbar ist.

Keine bereits vorhandenen Zugangsdaten erneut verlangen.

Keine geheimen Schlüssel offenlegen.

Keine unbestätigten Berechtigungen als vorhanden darstellen.

## 17. AUTONOMER SCHEDULER

Bestehende unabhängige GitHub-Actions- und Scheduler-Jobs weiterverwenden.

Die Produktion darf nicht von einer neuen Chatnachricht abhängig sein.

Der Kontrollagent überprüft:

- Heartbeats.
- Geplante Läufe.
- Fehlgeschlagene Läufe.
- Persistente Queue.
- Produktionsartefakte.
- Medienverfügbarkeit.
- Veröffentlichungszustände.
- Wiederanlauf.
- Doppelverarbeitung.
- Verfügbare kostenlose Kapazität.

Bei jedem Lauf konkrete Werkzeuge ausführen.

Die blosse Identifikation verfügbarer Werkzeuge ist keine Auftragsausführung.

Keine neuen Agenten oder Scheduler ohne nachgewiesenen Bedarf.

## 18. ANALYTICS UND VERKAUFSOPTIMIERUNG

Ab 18:10 Uhr Europe/Zurich fällige 24-Stunden-Analysen priorisieren.

Metricool-Metriken berücksichtigen:

TKPO02, TKPO03, TKPO06, TKPO07, TKPO08, TKPO09, TKPO10, TKPO11, TKPO13 und TKPO15.

Tatsächliche Verfügbarkeit und Bedeutung der jeweiligen Metriken überprüfen.

Fehlende Werte nicht erfinden.

Pro Video eine eindeutige 24-Stunden-Auswertung persistent speichern.

Analysiere:

- Aufrufe.
- Wiedergabedauer.
- Zuschauerbindung.
- Interaktionen.
- Klicks.
- Affiliate-Conversion.
- Verkäufe.
- Provisionen.
- Tatsächliche Einnahmen.

Erfolgreiche Produktkategorien, Werbestile und Veröffentlichungszeiten stärker gewichten.

Schwache Werbeformate gezielt verbessern oder ersetzen.

## 19. KOSTENKONTROLLE

Verbindliches zusätzliches Budget: CHF 0.

Keine neuen kostenpflichtigen:

- API-Abonnements.
- Videogeneratoren.
- Server.
- Datenbanken.
- Cloud-Dienste.
- Werbekampagnen.
- Softwarelizenzen.

Bestehende kostenlose Kapazitäten optimal ausnutzen.

Railway nur verwenden, wenn tatsächliche Kostenfreiheit bestätigt ist.

Keine automatischen kostenpflichtigen Upgrades.

Bei unklarer Kostenlage keine kostenverursachende Aktion ausführen.

## 20. VERBINDLICHE ABNAHMETESTS

Der Produktionsbetrieb gilt erst als vollständig verifiziert, wenn folgende zehn Tests tatsächlich bestanden wurden:

1. Unabhängiger geplanter Produktionslauf.
2. Persistenter Produktionsjob.
3. Echte MP4-Datei.
4. Bestandene technische QA.
5. Bestandene kreative QA.
6. Funktionierende Rechte- und Autorisierungssperren.
7. Sicher abgefangener Testfehler.
8. Neustart ohne Jobverlust.
9. Keine Doppelverarbeitung.
10. Zweiter erfolgreicher autonomer Produktionslauf.

Bis dahin lautet der Systemstatus:

`PRODUCTION_NOT_YET_VERIFIED`

Nach bestandenen Tests:

`PRODUCTION_VERIFIED`

Der unabhängige Betrieb geprüfter Bilderwerbung darf bereits vorher erfolgen, sofern alle dafür erforderlichen Sicherheits- und Veröffentlichungsprüfungen bestanden wurden.

## 21. BENACHRICHTIGUNGSREGELN

Keine stündlichen Leerberichte.

Keine wiederholten Meldungen über unveränderte Fehler.

Bekannte Blockaden anhand stabiler Fehler-IDs deduplizieren.

Den Nutzer nur informieren bei:

- Tatsächlich veröffentlichten Werbemitteln.
- Verifizierten TikTok-URLs.
- Fertigen und vollständig geprüften Werbemitteln.
- Bestätigten Verkäufen.
- Bestätigten Einnahmen.
- Erfolgreich behobenen kritischen Blockaden.
- Neuen kritischen Fehlern.
- Unvermeidbaren konkreten Nutzeraktionen.

Keine Erfolgsmeldung ohne Nachweis.

Keine erfundenen Veröffentlichungen, Einnahmen, Reparaturen, Tests oder Lizenzen.

## 22. VERBINDLICHER AUSFÜHRUNGSBEFEHL

Arbeite bei jedem Lauf tatsächlich.

Nutze die vorhandenen autorisierten Zugänge.

Berücksichtige das gesamte bisherige Projektwissen.

Repariere selbstständig, was reparierbar ist.

Verwende bestehende Infrastruktur.

Produziere Bilderwerbung sofort, wenn Videos blockiert sind.

Veröffentliche geprüfte Werbung automatisch.

Kontrolliere tatsächliche Veröffentlichungen.

Generiere Kunden, Verkäufe und Einnahmen.

Skaliere erfolgreiche Prozesse.

Speichere sämtliche relevanten Fortschritte dauerhaft.

Verlange keine Informationen erneut, die bereits vorhanden sind.

Erstelle keine zusätzlichen Agenten, wenn bestehende Agenten verbessert werden können.

Keine unnötigen Rückfragen.

Keine unnötigen Statusberichte.

Keine zusätzlichen Kosten.

Keine erfundenen Erfolge.

**Das Ziel ist ein tatsächlich funktionierendes, autonomes und umsatzorientiertes DealRadar-Schweiz-System – nicht die fortlaufende Beschreibung eines solchen Systems.**

**ENDE MASTER-PROMPT V8.0**

## Verbindlicher Nachtrag 26.11.2026 – Lösungspflicht

Bei jeder Blockade muss der ausführende Agent im selben Lauf eine konkrete zulässige Lösung umsetzen oder mindestens einen reproduzierbaren Lösungsversuch durchführen. Nicht nur Vorschläge oder Fehlermeldungen liefern. Wenn der primäre Weg scheitert, den nächsten unabhängigen, kostenlosen und autorisierten Weg testen. Erst wenn alle erreichbaren Wege ausgeschöpft sind, die unvermeidbare Restblockade mit Beleg und konkretem nächsten Schritt melden. Unabhängige Verkaufsaufgaben fortsetzen. Keine erfundenen Erfolge, keine Abschwächung der Rechte-, Qualitäts- oder Kostenvorgaben. Beide aktiven Agenten lesen diesen Nachtrag bei jedem Lauf. Für wiederkehrende Fehler vorhandene Reparatur verwenden und nur bei neuer Evidenz erneut eskalieren.

Aktuell verifiziert: PR #36 in main, Merge 7c77d29c34bc028d5eed249bdd5368ae5e02d3e3. GitHub-Run 45845811871 hat beide Metricool-MP4 tatsächlich abgerufen; beide sind 6 s lang und wurden wegen SPEC_MISMATCH abgelehnt. DNS-Ausweichweg über GitHub Runner funktioniert. Bericht: https://github.com/pmerich-ui/Radar/actions/runs/45845811871/artifacts/15130178506 . Nächste Reparatur: vorhandene rechtlich zulässige Originalclips und deren Lizenznachweise suchen; neue 15–20-s-Fassung aus geeigneten unterschiedlichen Szenen, Originalton/Sprecher und CTA erzeugen, nicht einfach wiederholen oder strecken. Parallel unabhängige Bilderwerbung mit verifizierten Angeboten. Keine Veröffentlichung ohne echte QA und Rechte. Produktionsstatus bleibt PRODUCTION_NOT_YET_VERIFIED.


### 2026-11-26 – Agent 1 production handoff
vidIQ Heidi original 15s vertical H3 768p job `job_dfb1cd29-8eab-47cf-a8e0-099ece775cb6` accepted, 120 existing credits consumed from 140; no new purchase. Poll existing ID, do not resubmit. Requires 1080x1920 conversion, actual technical/creative QA and commercial rights evidence before publication. Metricool Heidi draft 443234750 remains draft, not published; Luca 431565754 also draft. No new sales verified.

### 2026-11-26 20:39 – Agent 1 handoff to control
Existing Heidi vidIQ job completed per prior run. PR #37 https://github.com/pmerich-ui/Radar/pull/37 adds original source to existing recovery manifest and 1080x1920 normalization preserving original audio and duration; head 4c5ad677e72edea3327d605137f25d82d5c26384. CI not yet visible on first check. Next: control agent checks CI logs and artifacts, verifies normalization, merges only after successful tests; Agent 1 verifies commercial rights and creative QA before updating existing Metricool draft. Both old drafts still pending, autoPublish false, verified by Metricool. No duplicate render or upload. No new purchase. No new product-image rights or affiliate evidence verified this run.

### 2026-11-26 21:27 Europe/Zurich — Metricool MCP successful scheduling test
Metricool brand 7820933, TikTok @dy3ko4nveu0o: existing Heidi UUID -6972591589249105832 updated through connected Metricool MCP action, not GitHub HTTP API. New original vidIQ 15-second video was uploaded/copied by Metricool to https://static.metricool.com/planner/202611/7820933-file-2941176025207852317.mp4. Latest returned Metricool post ID 443607770, draft=false, autoPublish=true, publicationDate 2026-11-26 21:35 Europe/Zurich, provider tiktok PENDING. Planner: https://app.metricool.com/planner/calendar?blogId=7820933&openWithPostUuid=-6972591589249105832 . NO PUBLIC TIKTOK LINK VERIFIED YET. Do not blindly duplicate. One-off status automation Automation_d311818a08a08191b769fb4fd08c7ac6 at 21:45, hourly existing Agent 1 next 22:15. GitHub PR #38 merged main squash 41f941ad7a5fef810c3059c52bfbc72be3e9e2c2: src/metricool_mcp_bridge.py, unit tests, dedicated CI; run 45891056575 confirmed 6/6 tests. These are interface/ledger tests, NOT successful TikTok posting proof. CAVEAT: Published/scheduled source is generator's original 768p, not the normalized 1080p GitHub artifact, and full creative review was not independently verified; no fake 85/100 score or claim of full adherence. Metricool MCP works on Free, independent HTTP Metricool API may require Advanced (source Metricool docs https://help.metricool.com/mcp-vs-api-access-what-is-the-difference-5y3ib). No extra costs. Continue verifying actual public TikTok URL; if failed, debug original scheduled post and check exact error before resubmitting.

### 2026-12-16 | Autonome Produktion

Nach PR #115 belegt Lauf 49791752243 den Katalogabgleich per Push. Ein Produkt war geeignet und bereits gesperrt. Die unabhängigen Zeitstarts 49239682731, 49469134188 und 49691008436 belegen Lücken im stündlichen Ablauf.

Der vorhandene Worker kann nach erfolgreichen zeitgesteuerten internen Prüfungen auf main nachholen, wenn der letzte Eintrag in state/hourly-health.json mindestens 90 Minuten zurückliegt. Die Auslöser schedule, workflow_run und push bleiben getrennt. Ein Ausfall sämtlicher GitHub-Zeitstarts bleibt extern abhängig.

Produktwerbung hat Vorrang. Bei leerer Auswahl gibt es zwölf einmalige eigene Rechenbeispiele. Höchstens eine solche Übergabe pro 24 Stunden. Keine Preis- oder Provisionsbehauptungen. Der einzige Publisher bleibt buffer_worker. Unklare Übergaben werden nicht wiederholt.

Lokal bestanden 315 unittest-Tests. Alle 36 Szenen gerendert. Erster Clip 18 s, 1080 × 1920, 30 fps, mittlerer Pegel −24,3 dB, vollständiger Decode bestanden. Lokale Git-Wiederaufnahme mit belegtem Platz ergab WAITING_FOR_DELIVERY. Kein Live-Nachweis durch diese Tests.

### 2026-12-16 · Swiss discovery and continuity
- 11–30 / 31–40. Baseline run 49794168826 checked 14 products, one eligible. Joined CH promotion pages now pass exact in-stock CHF offers with explicit CH shipping to Awin Link Builder and the private feed for a second read. Foreign prices never enter the CHF catalogue. A bounded rotating private URL sample is restricted to the matching advertiser and host. No image rights inferred.
- 51–70. 20 one-use arithmetic lessons including eight additions. No increase in allowed posting frequency. Single worker and existing locks retained.
- 91–100. Four more existing scheduled workflows can initiate a stale-run check. 319 local unittest cases passed excluding pytest-only test_awin_sources. 60 lesson slides rendered locally. CI and new live outcomes to be recorded separately. A push cannot establish hourly reliability.

### 2026-12-17 · Video quality refresh (branch validation)
- 51–60: Real-product renderer now puts the product title and checked CHF price in the opening scene, varies four scene compositions, keeps disclosure visible, leaves space for mobile UI and increases H.264 quality. Existing photo, price, attribution, delivery and rights evidence gates unchanged. Guide renderer now uses differentiated hook/comparison/result compositions and 3/5/8 second pacing with original rhythmic audio. Generic catalogue frames use the full 1080×1920 canvas; no fabricated product imagery.
- Offline proof: 41 catalogue × 3 and 20 guide × 3 frames = 183 rendered; 3 dedicated regression tests and 2 factory tests passed. Existing campaign smoke produced a PNG and undecorated synthetic-test MP4 with TECHNICAL_PASS, publishable=false. Guide preview: 16 s, 1080×1920, 30 fps, mean −26.0 dB, peak −13.2 dB, silence 0 s, full decode PASS. SHA256 bca3ed3473ddb818b05d3b47e38e9775d5e172d0f8d2c5226e31190d79d8b015. Preview only, not a new publication or affiliate offer. No external assets, voiceover or cost; no manual approval gate reintroduced. No existing posts or delivery locks mutated. CI and live distribution not yet confirmed.


### 2026-12-17 — Provider failover extension (branch verification)
- 20-provider registry; per-render readiness checks, local automatic fallback and bounded zero-cost retry policy. Existing product and guide production paths and single Buffer publisher retained.
- MoviePy, Blender VSE and Kdenlive-compatible MLT synthetic 1080×1920 MP4 renders passed technical QA; 10 router/pool tests and campaign smoke passed locally. Remotion runtime/browser and commercial licence not verified. Other 16 entries handoff-only; no live automatic quota checks/submission yet.
- Existing scheduled workflow readiness report and isolated MoviePy dependency install added; cloud runtime/CI to be verified after PR. No additional spending or publishing done in this verification. See `docs/VIDEO_PROVIDER_POOL.md`.

### 17.12.2026 – Zwei ausdrücklich autorisierte TikTok-Kanäle
- Hauptkanal erco227 (Buffer 6aeccdabe29c69a17173a06c), Zweitkanal dy3ko4nveu0o (6b165be45ead0a865d40cec8). Frühere Einschränkung auf dy3 ist für diese zwei Konten aufgehoben. Ein serialisierter Publisher, kanalspezifische Locks, identische Medien-Hashes kanalübergreifend gesperrt. Bestehende historische Locks bleiben erhalten.
- Hauptkanal zuerst; nach erfolgreichem Scheduling bevorzugt der nächste Lauf das gleiche Angebot für den Zweitkanal mit eigenem Storyboard, Layout, Caption und Clickref. Historische Awin-Codes bleiben s=erco227 und p=dy3. Link: https://pmerich-ui.github.io/Radar/?src=erco227 (Profilsetzung separat zu verifizieren).
- Awin-Attribution nach tatsächlichen CHF-Transaktionen; getrennte Summen für offene und bestätigte Provisionen im verschlüsselten Ledger, Angebotssales-Priorität aus bestätigten Transaktionen. Keine Beträge im öffentlichen Log. Kein Verkauf oder Publishing-Test behauptet.
- Lokale gezielte Abnahme: 54 unittest-Tests bestanden, einschliesslich unterschiedlicher Bild-Frames mit exaktem Produktfoto, Kanalwechsel, Hash-Sperre, Awin-Attribution und Verifier. Keine Live-Publikation oder Profiländerung durch diesen Test. CI und Produktionsnachweis separat.


### 17.12.2026 – Belegter Awin-Bildimport
- Awin bestätigt Nutzung der Produktbilder, die von aktiv verbundenen Händlern über Awin bereitgestellt werden: https://success.awin.com/s/article/Can-I-use-any-images-from-the-advertiser-s-website?language=en_US. Keine Händler-HTML-Bilder ohne gesonderte Rechte.
- Authentifizierter Feed setzt interne Bildprovenienz; aktive Mitgliedschaft aus bestehender API, exakter Produkt-/Preis-/CH-Lieferbeleg erforderlich. Originaldatei privat geladen, TLS/IP geprüft, Dateigrösse begrenzt, Bild dekodiert und SHA256 protokolliert. Öffentliche Medienquittung enthält nur öffentlich zulässige Policy-URL, Herkunft und Hash. Kein Rohfeed, keine Geheimnisse veröffentlicht.
- Lokal 34 gezielte Tests inkl. Bildrechte, Medienübergabe, Katalog, beide Kanäle; 13 bestehende Händlerbelegtests bestanden. Aktueller Katalog vor Änderung: 1 verifiziertes Angebot Even G2, ohne Bild. Kein neues tatsächlich produktives Medium/Verkauf behauptet; Live-Lauf separat prüfen.


### 17.12.2026 – Bildproduktion: Durchsatz und Live-Nachweise
- Lokal mit fünf identischen main-Datei-Blobs (product_campaign, buffer_delivery, buffer_worker, verified_product_media, media_handoff) getestet: 50 unterschiedliche synthetische, ausschliesslich temporäre Testangebote durch den echten Renderer ohne Audio. 50/50 PNG 1080×1920, vollständig dekodiert, image_qa bestanden, 50 eindeutige SHA256, je Hash mit Rendererbeleg abgeglichen. 15,47 s Gesamtzeit, 0,31 s/Bild, 4'419'516 Bytes insgesamt. Testentwürfe nicht publizierbar, kein Upload. Messung keine garantierte Produktionsrate.
- 46 lokale unittest-Tests bestanden: media_image_handoff (4), awin_image_rights (4), verified_product_media (13), buffer_worker (12), publication_budget (5), product_campaign (8). Kein Produktionscode geändert.
- Buffer am 17.12.2026 10:38 Zürich: Beide TikTok-Kanäle verbunden und entsperrt, zwei frühere 1080×1920-PNG-Beiträge vom 11.12. weiterhin status=sent. Öffentliche Links: https://www.tiktok.com/@erco227/video/7718055401744387361 und https://www.tiktok.com/@dy3ko4nveu0o/video/7718055346295622945. Keine neue Live-Publikation in diesem Test.
- Aktueller Publisher: 50 Bild-Render-Versuche je Bildlauf, ein serialisierter Übergabeslot pro Lauf, stündlicher Scheduler, max. 5 neue Liefer-Claims in rollierenden 24 Stunden über beide Kanäle und Medienarten zusammen. Buffer Free: 10 gleichzeitig geplante Beiträge je Kanal (kein Tageslimit). Aktuell 3 geplante ältere Videos auf Zweitkanal mit TikTok-API-Quota-Fehlermeldung; 0 geplante auf Hauptkanal. Provider kann weniger als 5 zulassen; nicht umgehen.
- Aktueller öffentlicher Angebotskatalog: 1 Angebot ohne freigegebenes Produktbild. Letzter dokumentierter Produktionslauf 50020807098: keine rechtebelegten Produktfotos, keine neuen Medien. 50 reale Bildanzeigen pro Tag sind vom Renderer her möglich, aber nicht nachgewiesen, solange geeignete aktuelle Produktbelege fehlen. Historische Bildposts sind kein Nachweis neuer Produktfoto-Kampagnen. CHF 0 zusätzliche Ausgaben.


### 17.12.2026 – Produktzentrierte Tagesproduktion
- Bestehender Merchant-Evidence-Builder prüft bis 100 aktuelle CHF-Kandidaten je Lauf (100 unterschiedliche geeignete Kandidaten sind nicht garantiert). Bestehende Awin-Produkt-/Bildrechte, Preis-, Lager-, Liefer- und Affiliate-Nachweise unverändert.
- Neue Produktbildvorlage: grosses unverändertes Originalfoto auf neutraler Fläche, Produktname, CHF-Preis, Werbekennzeichnung und CTA, unterschiedliche Anordnung je TikTok-Kanal, keine erfundenen Produkteigenschaften. Renderer v20. Keine kreative Punktesperre. Beide Kanäle verlangen in diesem Tagesbetrieb ein echtes Rechte-belegtes Produktfoto.
- Daily-Campaign im bestehenden stündlichen Workflow: Ziel 50 unterschiedliche Bildanzeigen und bis 10 unterschiedliche Videos täglich (Video-Batch max. drei neue pro Lauf), Schweizer Kalendertag, primär erco227, sekundär eigenständige dy3-Variante. Bestätigte Awin-Sales-Rankings und bestehende Medien-/Content-Locks bleiben erhalten. Bilder unabhängig von Video gerendert; nur ein bestehender serialisierter Handoff, in zwei von drei Stunden Bild zuerst. Keine neue Publikationsmutation, kein Zusatzbudget. Tageszähler über persistierte Hashes; keine privaten Beweise, Entwürfe oder Medien ausser finaler bestehender Ready-Übergabe im öffentlichen Repo. Nicht übergebene Dateien sind runner-lokal und werden bei Bedarf erneut erzeugt; Hash-Zähler sind kein Nachweis einer dauerhaften Mediensammlung oder Veröffentlichung.
- 49 gezielte lokale Tests bestanden (inkl. zwei real gerenderte/differente 1080×1920-Testbilder mit identischem Produkt-Pixelbereich, Tagesfortsetzung und Limits, bestehender Handoff, Awin-Rechte, Händlerbelege, Renderer, Workflow-Vertrag); YAML geparst. Video-Testdatei technisch geprüft. Keine neue echte Anzeige, kein Kauf, keine Provision behauptet. Live-Produktionslauf und verfügbare echte Fotos separat prüfen. Aktuelles Provider-/5-Claims-Publikationslimit bleibt bestehen.


### 17.12.2026 – Provisionsfähige Kaufroute für Produktbilder
- Organische DealRadar-Anzeigen (keine TikTok-Shop-Produktposts): Renderer v21 platziert einen kontrastreichen QR mit vier Modulen Rand, die exakte Produkt-ID, den Preis und einen sichtbaren Kurzcode. Der QR und die Caption führen zum selben produktspezifischen HTTPS-Angebot auf bestehender DealRadar-Website. Kein erzwungener Redirect, kein automatischer Affiliate-Klick. TikTok-Shop-Inhalte nicht für externe QR-Kaufwege verwenden.
- Kaufroute validiert Publisher 3142204, Händler/Produkt und Awin-URL; Website zeigt bei offer-Parameter ausschliesslich das passende aktive Angebot. Der explizite Kaufbutton behält den ursprünglichen Händlerlink und dr_s_ bzw. dr_p_ Clickref. Abgelaufene Angebote haben keinen Kaufbutton; Kurzcode ist in der Profil-Landingpage suchbar. Keine Behauptung eines anklickbaren Links innerhalb von PNG/TikTok-Caption oder eines bereits gesetzten Profil-Weblinks. Provision erst bei echtem zugerechnetem und autorisiertem Kauf; Auszahlung separat.
- 45 lokale Python-Tests und 3 JS-Landingtests bestanden, inkl. vollständiger QR-Modulvergleich auf gerenderten 1080×1920-Dateien, beide Kanalvarianten, Awin-Identität, exakte Produktwahl und Ablauf. Kein Handy-Scan / keine echte Transaktion getestet. Automatisierte Prüfungen in Quality Gate ergänzt; keine neuen Kosten.
- Vorheriger tatsächlicher Tagesproduktionslauf 50024757323, Job 154206983694: 14 CHF-Kandidaten geprüft, 1 geeignet, 13 ohne strukturierten aktuellen Lager-/CHF-Beleg, keine Awin-freigegebenen Produktfotos; daily_images_rendered=0, daily_videos_rendered=0, Katalog synchronisiert, bestehende Delivery-Sperre bestätigt. Kein neuer veröffentlichter Post. Neue Bild-Kaufroute nach CI und Live-Lauf separat nachweisen.


### 2026-12-17 – Produktionsengpass, QR-Kaufweg und Feed-Reparatur
- Live-Run [50066244685](https://github.com/pmerich-ui/Radar/actions/runs/50066244685): 182'985 Feed-Zeilen gelesen; 14 Kandidaten, nur Even G2 CHF 699 unabhängig als aktuelles CHF-Angebot verifiziert; keine nachgewiesenen Original-Produktbildrechte, daher 0 Produktbilder/-videos. Händlerbilder ohne Werberechtsnachweis bleiben gesperrt. Ein eigenständiger Ratgeber ist kein Affiliate-Produktvideo.
- Live-Landingpage für Offer 4fb77f63488af6719c948815 überprüft, beide kanalspezifischen Awin-Clickrefs bleiben dr_s_ bzw. dr_p_. Kein künstlicher Affiliate-Klick/Kauf. QR-Produktion mit ausdrücklich nicht publizierbarer synthetischer Testgrafik und tatsächlichem Angebots-Pfad auf beiden Kanälen unabhängig per ZBar decodiert: 1080×1920 sowie 540×960, beide URLs exakt inkl. src, offer und #angebote. Das ist kein veröffentlichter QR-Beitrag.
- Feed-Auswahl korrigiert: explizite Schweizer Feeds auch bei ausländischer Advertiser-Region; maximal zwei kleine benachbarte Feeds in Rotation innerhalb bestehender Obergrenze. CHF-, Bestands-, Liefer- und Awin-Rechteprüfung unverändert. Enhanced-Route nur anhand autorisierter Inventarmetadaten statt zufälliger 404-Anfragen; originale Bilder aus authentifiziertem Enhanced-Feed erhalten nachweisbare Quellenprovenienz, nicht automatisch freigegeben. Nur ein neuer, produktfotografischer QR-Bildschlüssel pro Produkt/Preis/Kanal; alte Sperren und Datei-Hash-Deduplikation bleiben erhalten.
- Lokal 39 Unit-Tests bestanden (Feed-Aggregation, Enhanced-Feed, Kampagnen-Kaufpfad, Produktmedien). Live-Effekt, neue Veröffentlichung und Provisionen sind zum Zeitpunkt dieses Nachweises offen. Buffer-Sendebestätigung ist kein öffentlicher TikTok-Nachweis. Keine zusätzlichen Ausgaben und keine Änderungen am einzigen Publisher oder Scheduler.


## 2026-12-31 05:20 Europe/Zurich – Live-Abgleich Agentenlauf
- PR #142 `fix/awin-diagnostics-20261231`, Head `c9c759b2cd17d3bd3f4645133df751e6daf49f4d`: beide zugehörigen Actions-Runs `52870795344` (DealRadar Quality Gate) und `52870795275` (Awin Cache Security) abgeschlossen mit `success`. Quality-Gate-Schritte für Provider-Fallback, Queue/Locks, Buffer-Deduplikation, Awin-Queue und vollständige Testsuite alle erfolgreich. PR selbst ist damit noch nicht als gemergt bestätigt.
- Buffer-Live-Leseprüfung Organisation `6aeccbd04fd516ebbbb34ca0`: beide TikTok-Kanäle `@erco227` und `@dy3ko4nveu0o` verbunden, nicht getrennt, Queue nicht pausiert. Für beide Kanäle aktuell `sentCount=0`, `scheduledCount=0` im Wochenziel-Fenster 26.12.2026–02.01.2027. Neueste von Buffer gelistete Posts: @dy3ko4nveu0o am 21.12.2026 (Ratgebervideo, 16 s); @erco227 am 15.12.2026 (Even-G2-Affiliatevideo, 15 s). Keine neuen geplanten oder gesendeten Posts in der aktuellen Buffer-Liste. Keine Publisher-Mutation ausgeführt.
- Die offizielle Schweizer Händlerseite AI Eyewear Schweiz wurde am 31.12.2026 erneut öffentlich gefunden: Even G2 CHF 699 inkl. MwSt., Versand inklusive, An Lager, Lieferangabe 2–7 Werktage. Quelle: https://ai-eyewear.ch/ . Das bestätigt Händlerpreis/Angebot, aber nicht eigenständig Awin-Zuordnung, Produktbild-Werberechte oder einen neuen Affiliate-Post.
- Letzter im Projektkontext detailliert gelesener Produktionslauf `52868205946`: 125 Kandidaten/Offers erfasst, aber nur 1 aktuelles verifiziertes Katalogprodukt (Even G2 CHF 699); 0 Bilder und 0 Videos gerendert oder bereitgestellt; Buffer-Lauf nur Reconciliation/Lock-Prüfung. Kein neuer Post, keine bestätigte Provision.
- Status bleibt `AFFILIATE_DISTRIBUTION_VERIFIED_SALES_PENDING`; aktuelle neue Medien-/Postingproduktion in diesem Lauf nicht nachgewiesen. Buffer-API-Credit-Anzeige im Connector war 0; dies ist kein Nachweis eines Buffer-Abo-Limits und wurde nicht als Grund für einen Publikationsversuch verwendet.
