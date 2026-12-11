# DealRadar Schweiz – Produktions- und Verkaufsnachweis

## Awin-Verkaufszuordnung je TikTok-Kanal (neu)

DealRadar generiert für jedes unabhängig verifizierte Awin-Angebot zwei separate `clickref`-Affiliate-Links. Der offizielle Awin-Publisher-Link mit Publisher `3142204` wird dabei nicht durch einen fremden Link ersetzt. Die Produktseite nutzt den kanalbezogenen Link **nur**, wenn der Besucher die jeweilige gekennzeichnete URL aufruft:

- Erster TikTok-Kanal: `https://pmerich-ui.github.io/Radar/?src=dy3ko4nveu0o`
- Zweiter TikTok-Kanal: `https://pmerich-ui.github.io/Radar/?src=erco227`

Künftige, neu erzeugte Affiliate-Anzeigen nennen die entsprechende Kanal-URL in ihrer Bild- oder Video-Beschreibung. Die bestehenden Posts werden nicht erneut gesendet oder stillschweigend verändert. Insbesondere kann TikTok kopierbare URLs als nicht anklickbaren Captiontext behandeln; für reale Klicks müssen diese kanalspezifischen Landing-Links auch dort verlinkt sein, wo die jeweiligen TikTok-Konten externe Links tatsächlich erlauben (z. B. Profil-/Bio-Link). Die Profil-Link-Einrichtung wurde **nicht** automatisch verifiziert.

Der echte Awin-Ledger-Workflow liest `clickRef` aus **registrierten** Awin-Publisher-Transaktionen und akzeptiert eine Zuordnung nur, wenn Offer-ID, autorisierte Händler-ID, CHF-Provision und die exakt publizierte Kanalreferenz zusammenpassen. Der Bericht enthält aggregierte Zahlen, **keine** Kunden- oder Transaktionsnummern. `channel_link_sale_attribution_verified` belegt bei einer entsprechenden Transaktion den kanalmarkierten Affiliate-Link, **nicht** den kausalen Einfluss eines bestimmten TikTok-Posts. Das Feld `campaign_sale_attribution_verified` bleibt dafür unverändert `false`.

Ohne tatsächlich registrierte Awin-Transaktion bleiben Umsatz, erfolgreiche Verkäufe und Provisionen bei **0 nachgewiesenen Vorgängen**. Es werden keine Testtransaktionen an die Awin Conversion API geschickt und keine fiktiven Verkäufe erfasst.

---


Stand: 11. Dezember 2026

## Affiliate-Veröffentlichung: VERIFIZIERT

Der erste produktive End-to-End-Durchlauf wurde durchgeführt:
- Live-Händlerbeleg für **Even G2 Smart Glasses**, **CHF 699**, Lagerbestand und Schweizer Lieferung.
- Der Awin-Link wurde mit Publisher `3142204` und Händler `132251` authentifiziert.
- Der aktuelle Deal erschien auf `https://pmerich-ui.github.io/Radar/`.
- Die bestehenden Buffer-Posts wurden als `sent` bestätigt.
- Die beiden öffentlichen TikTok-Seiten wurden **zusätzlich unabhängig durch Firecrawl** per HTTP 200 mit korrektem Handle und exakt passendem Produkt-/Preis-/Werbetext geprüft:
  - `https://www.tiktok.com/@dy3ko4nveu0o/video/7718055346295622945`
  - `https://www.tiktok.com/@erco227/video/7718055401744387361`

Belege: [GitHub-Actions-Produktionslauf](https://github.com/pmerich-ui/Radar/actions/runs/48803734135) und [aktuelle Angebotserfassung](https://github.com/pmerich-ui/Radar/blob/main/docs/offers.json).

**Korrekte Feststellung:** Die Affiliate-Produktaufnahme und -Verteilung sind für dieses Produkt unabhängig belegt. `PRODUCTION_NOT_YET_VERIFIED` ist für diesen Teil der Kette zu undifferenziert.

## Awin-Verkäufe: NOCH KEIN NACHWEIS

Der [letzte abgeschlossene 180-Tage-Awin-Audit](https://github.com/pmerich-ui/Radar/actions/runs/48796317306) ergab **0 registrierte Transaktionen und 0 bestätigte CHF-Provisionstransaktionen**. Auch durch eine echte TikTok-Veröffentlichung entsteht nicht automatisch eine Bestellung.

Der neue sichere Statusbericht `state/production-acceptance.json` auf dem bestehenden `dealradar-media`-Branch wird beim Awin-Ledgerlauf aktualisiert und trennt:
- Unabhängig verifizierte Affiliate-Distribution;
- von Awin tatsächlich registrierte Transaktionen;
- von Awin genehmigte CHF-Provisionstransaktionen;
- nachgewiesene **Zuordnung** eines Verkaufs zu einer konkreten TikTok-Anzeige.

Ohne Awin-Datensatz erfolgt **keine** Behauptung eines Verkaufs oder einer Provision. Selbst eine bestätigte Awin-Provision wäre ohne transaktionsbezogene Attribution nicht automatisch einem bestimmten TikTok-Post zuzurechnen.

Sobald das veröffentlichte Angebot abläuft, muss die Händlerprüfung es vor einer erneuten Freigabe aktualisieren. Ein technisch erfolgreicher Workflow ist kein Ersatz für neue Kauf- oder Provisionsbelege.
