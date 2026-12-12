# Logboek Automated Trading: incidenten en deployment

**StratForge – Automated Trading**
**Opgesteld:** 12 december 2026
**Hoort bij:** *Haalbaarheid van het integreren van Automated Trading binnen StratForge*, RISK-27 en RISK-28 (6.5.10)

Dit logboek geldt voor de praktijktest (fase 6) op het eigen account van de ontwikkelaar. Het beschrijft wat er gebeurt bij een incident, en hoe nieuwe code wordt uitgerold. Bij Knight Capital ontbraken allebei, en maakte een ongeplande ingreep tijdens het incident de schade groter (SEC, 2013).

---

## 1. Wat is een incident?

Een incident is iedere situatie waarin StratForge mogelijk orders verstuurt of posities aanhoudt die niet kloppen met de strategie of de limieten. Voorbeelden:

| Signaal | Waar zichtbaar |
| ------- | -------------- |
| Meer orders dan de strategie verklaart, of orders op een paar zonder live sessie | Orders van de sessie, Kraken (*Orders* en *Trades*) |
| Melding "Worker down", of de banner dat de worker niet draait | Meldingen in de navigatiebalk, pagina Automated Trading |
| Melding over een verschil met Kraken, of een sessie die herhaald automatisch pauzeert | Meldingen, activiteitenlog van de sessie |
| Een onbekende order met een UUID als `cl_ord_id`; alle sessies zijn gepauzeerd (RISK-26) | Meldingen, reconciliaties |
| Banner dat de API en de worker verschillende versies draaien (RISK-27) | Pagina Automated Trading |
| Storing of onderhoud bij Kraken | status.kraken.com, activiteitenlog (`candle_skipped`) |
| Een positie bij Kraken die niet overeenkomt met de positie van de sessie | Kraken (*Balances*, *Positions*), sessiedetails |

## 2. Eerste reactie

1. **Twijfel is genoeg.** De noodstop is bedoeld om te gebruiken. Een onterechte noodstop kost hoogstens een gemist signaal; een te late noodstop kan geld kosten.
2. **Kies het niveau:**

   | Situatie | Niveau |
   | -------- | ------ |
   | Onverwachte orders, onduidelijke stand, worker of Kraken gedraagt zich vreemd, maar de posities zelf zijn in orde | **1. Stop**: geen nieuwe orders, eigen open orders worden geannuleerd, posities blijven staan |
   | De positie zelf is het probleem (te groot, verkeerde richting, een short die oploopt), of het incident duurt waarschijnlijk lang | **2. Stop en sluiten**: daarnaast sluit iedere sessie haar eigen positie (long verkopen, short terugkopen) |

   Bij twijfel eerst niveau 1. Niveau 2 kan daarna nog. Een gesloten positie kan niet meer terug.
3. **Druk op de noodstop** op de pagina Automated Trading. De noodstop vraagt geen 2FA, alleen een bevestiging (6.5.4). Hij werkt ook als de worker niet draait: de vlag staat in de database en de worker voert hem uit bij het opstarten (RISK-10).
4. **Controleer binnen een minuut** of de sessies op *emergency stopped* staan en of de open orders bij Kraken zijn geannuleerd.

## 3. Als de noodstop niet werkt

Werkt de noodstop niet, draait de worker niet, of verstuurt StratForge ondanks de noodstop orders, dan volgt deze volgorde:

1. **Op Kraken zelf:** open orders annuleren en, als dat nodig is, de positie verkopen of de short terugkopen (*Orders*, *Positions*).
2. **De worker stoppen:** `sudo systemctl stop stratforge-worker.service` op de server.
3. **Laatste middel: de API-sleutel intrekken** op Kraken (*Settings > API*). Een ingetrokken sleutel stopt StratForge altijd. De sessies pauzeren daarna met een sleutelfout (6.5.3). Er moet later een nieuwe sleutel worden gekoppeld.

## 4. Wat tijdens een incident niet wordt gedaan

- **Geen code wijzigen, terugzetten of deployen terwijl het incident loopt.** Knight haalde tijdens het incident de nieuwe code van de goede servers af, waardoor alle servers de foute code draaiden (SEC, 2013). Eerst stoppen, dan begrijpen, pas daarna wijzigen.
- **De database niet met de hand aanpassen** (statussen, posities, orders). De reconciliatie neemt de stand van Kraken over (6.4.4). Een handmatige wijziging maakt het audit log onbetrouwbaar.
- **De noodstop niet opheffen** voordat de oorzaak bekend is.
- **Geen sessie hervatten** zolang er meldingen over verschillen met Kraken openstaan.
- **`LIVE_TRADING_ENABLED` niet aanzetten** om iets te testen tijdens het incident.
- **Meldingen niet negeren of wegklikken** zonder ze te lezen. Bij Knight werden 97 waarschuwingsmails niet gelezen (SEC, 2013).

## 5. Na het incident: hervatten

1. **Oorzaak vaststellen** met het activiteitenlog van de sessie, de reconciliaties, het API-log (RISK-19) en het log van de worker (`journalctl -u stratforge-worker.service`).
2. **Vastleggen** in het logboek van de praktijktest: tijdstip, signaal, gekozen niveau, oorzaak, gevolg in geld en de maatregel.
3. **Oorzaak oplossen.** Is daar een codewijziging voor nodig, dan volgt de deployment uit hoofdstuk 6.
4. **Noodstop opheffen** op de pagina Automated Trading. Dit vraagt een recente 2FA-controle. De sessies worden *paused*, niet *running*.
5. **Per sessie controleren** of de positie overeenkomt met Kraken, en daarna **hervatten**. Hervatten start eerst een reconciliatie. Bij een verschil neemt StratForge de stand van Kraken over en blijft de sessie gepauzeerd (RISK-08). Hervatten vraagt ook een recente 2FA-controle.
6. Een sessie met een gesloten positie (niveau 2) kan worden hervat. Bij de volgende candle bepaalt de strategie opnieuw de doelpositie.

## 6. Deployment

Een deployment raakt twee processen: de API (op de laptop) en de worker (op de server). Ze moeten dezelfde code draaien (RISK-27). Beide berekenen bij het starten een versie: een vingerafdruk van de Python-bestanden van de backend. De worker schrijft die in zijn heartbeat. Bij een verschil start of hervat de API geen live sessie, en toont de pagina Automated Trading een melding.

**Vooraf**

1. Alle tests slagen: `python -m unittest discover -s tests` in `backend/`.
2. Bij een wijziging aan de Kraken Trading Client: de contracttests met `validate` (`python -m modules.live_trading.cli contract`).
3. Nooit tijdens een open order of een incident. Bij voorkeur alle live sessies eerst pauzeren.
4. **Geen nieuwe betekenis voor iets bestaands.** Een bestaande vlag, status, activiteitstype of instelling krijgt nooit een andere betekenis. Iets nieuws krijgt een nieuwe naam. Oude code die niet meer wordt gebruikt, wordt verwijderd en niet uitgeschakeld achtergelaten (SEC, 2013).

**Uitrollen** (zie ook `handoff/2026-12-11_server-layout.md`)

1. Op de laptop: committen en pushen naar `main`.
2. Op de server een back-up maken van `/opt/stratforge/app`, `git pull` in de checkout en `rsync` naar `/opt/stratforge/app`.
3. Nieuwe migraties uit `db/migrations` uitvoeren, **vóór** de herstart.
4. De worker herstarten: `sudo systemctl restart stratforge-worker.service`. De API op de laptop herstarten met dezelfde commit.

**Achteraf controleren**

1. Het log van de worker toont `Trading worker is running (live trading enabled: …, version …)`.
2. De pagina Automated Trading toont geen melding over verschillende versies. Via `GET /live-trading/worker` zijn `version` en `api_version` gelijk.
3. De gepauzeerde sessies hervatten. Hervatten start eerst de reconciliatie.

**Terugdraaien:** de back-up terugzetten en beide processen herstarten. Ook dan moeten API en worker weer dezelfde versie hebben.

## Bronnen

U.S. Securities and Exchange Commission [SEC]. (2013, 16 oktober). *In the matter of Knight Capital Americas LLC: Order instituting administrative and cease-and-desist proceedings* (Release No. 34-70694). Geraadpleegd op 10 december 2026, van https://www.sec.gov/files/litigation/admin/2013/34-70694.pdf
