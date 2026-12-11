# DealRadar Schweiz – Produktions- und Verkaufsnachweis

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
