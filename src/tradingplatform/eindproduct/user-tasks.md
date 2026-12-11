# Gebruikerstest StratForge – Taken en observatiepunten

**Doel:** zien hoe een gebruiker met ervaring in vergelijkbare platformen (bijv. TradingView, 3Commas, Kraken Pro, Freqtrade) StratForge zelfstandig gebruikt, waar hij vastloopt en welke gebruikersondersteuning ontbreekt.

**Duur:** ca. 60–75 minuten (inclusief intro en nagesprek).

---

## Deel A – Voorbereiding

- Maak vooraf een testaccount aan, inclusief tweestapsverificatie, zodat de test niet start met het instellen van 2FA.
- Zorg dat het account **geen** strategieën, backtests of paper-trading sessies bevat.
- Controleer of de instellingen op de standaardwaarden staan.
- Start schermopname met geluid (bijv. OBS of Teams-opname) en houd een stopwatch bij.
- Laat taak 12 uitvoeren terwijl de paper-trading sessie uit taak 10 loopt, en doe taak 11 daarna. Zo heeft de sessie genoeg tijd gehad om een paar keer te evalueren.
- Leg het deelnemersblad (deel B) op papier of in een apart venster klaar. Geef per taak alleen de taaktekst, niet de observatiepunten.

### Introductietekst

> "Bedankt dat je mee wilt doen. We testen StratForge, niet jou: als iets niet lukt, ligt dat aan het platform en dat is juist waardevolle informatie. Ik ga je een aantal taken geven. Probeer ze zo zelfstandig mogelijk uit te voeren, alsof ik er niet ben. Wil je hardop denken: zeg wat je zoekt, wat je verwacht en wat je opvalt? Ik help bewust zo weinig mogelijk. Als je echt vastzit of een taak wilt overslaan, mag je dat zeggen. Heb je nog vragen voordat we beginnen?"

## Deel B – Deelnemersblad (taken)

**Taak 1 – Eerste indruk**
Je komt voor het eerst op StratForge. Kijk 2 minuten rond zonder iets aan te passen. Vertel daarna: wat kun je met dit platform, en waar zou je beginnen?

**Taak 2 – Je eigen kosten instellen**
Je handelt op een exchange waar je 0,46% betaalt voor marktorders en 0,36% voor limietorders. Je wilt met $5.000 starten. Zorg dat StratForge met deze gegevens rekent.

**Taak 3 – Een strategie bouwen**
Maak een trendvolgende strategie voor Bitcoin op een 4-uurs grafiek. Gebruik data vanaf 1 januari 2022 en houd 30% van de data apart om de strategie op te controleren. Kies zelf de signalen die je logisch vindt. Geef de strategie een herkenbare naam.

**Taak 4 – Signalen controleren**
Bekijk, voordat je een test draait, waar jouw strategie in het verleden zou hebben gekocht of verkocht. Kies één signaal, kan je uitleggen waarom de strategie daar instapte?

**Taak 5 – Backtesten en beoordelen**
Test je strategie op historische data. Beantwoord daarna:
- a. Is de strategie winstgevend **na** kosten?
- b. Wat was het grootste verlies vanaf een top (in %)?
- c. Presteert de strategie op de apart gehouden data beter of slechter dan op de data waarop je hem hebt ontwikkeld?
- d. Zou je deze strategie met echt geld gebruiken? Waarom wel/niet?

**Taak 6 – Een slechte trade onderzoeken**
Zoek de trade met een grootste verlies. Bekijk deze trade in de grafiek.

**Taak 7 – Hoe gevoelig is je strategie voor kosten?**
Zoek uit hoeveel slippage je strategie kan verdragen voordat hij geen winst meer maakt.

**Taak 8 – Verbeteren en vergelijken**
Pas één instelling van je strategie aan waarvan je denkt dat die het resultaat verbetert. Test opnieuw en vergelijk het nieuwe resultaat met het vorige.

**Taak 9 – Een onbekend principe**
Maak een strategie die handelt op het tijdelijk uit elkaar lopen van de koersen van Ethereum en Bitcoin. Test deze strategie en vertel in eigen woorden wanneer deze strategie koopt en verkoopt.

**Taak 10 – Paper trading starten**
Je wilt je beste strategie laten meedraaien op live marktdata, zonder echt geld te gebruiken.  Zet je de strategie eerst om naar een 1-minuut grafiek, zodat je tijdens deze test ook echt iets ziet gebeuren. Zet daarna paper trading op.

**Taak 11 – Terugkomen**
Stel dat je een andere keer terugkomt. Open de strategie uit taak 3 opnieuw en vind het resultaat van je eerste backtest terug.

**Taak 12 – Paper trading volgen en stoppen**
Laat de sessie minimaal 10 minuten lopen. Bekijk daarna je lopende sessie. Vertel: wat doet de strategie nu, heeft hij posities open en wanneer kijkt hij opnieuw naar de markt? Zet de sessie daarna even op pauze en stop hem vervolgens helemaal.

---

## Deel C – Observatiepunten per taak (alleen voor facilitator)

| Taak | Verwachte route in StratForge | Waar op letten |
|---|---|---|
| 0 | Inlogpagina → 2FA-code | Begrijpt hij waarom 2FA verplicht is? Bewaart hij de herstelcodes? Cookie-melding storend? |
| 1 | Home, hoofdmenu (Home, Strategy workspace, Paper trading, Wiki) | Begrijpt hij binnen 2 min het doel en de volgorde *strategie → backtest → paper trading*? Merkt hij de "Getting started"-uitleg en de Wiki op? Vergelijkt hij met platformen die hij kent? |
| 2 | Tandwiel/Settings → Exchange Taker Fee 0,26, Maker Fee 0,16, Starting Capital 5000 → Save Changes | Vindt hij de instellingen (tandwiel)? Weet hij welke fee taker/maker is (marktorder = taker)? Wat doet hij met *Global Slippage Buffer* en *Spread Source*? Ziet hij de bevestiging "Settings saved"? |
| 3 | Workspace stap 01: principe Trend Following, BTC, 4h, startdatum, split 70/30, features via Feature library, titel | Kiest hij het juiste principe zonder hulp? Begrijpt hij *train/test split*, *In-Sample/Out-of-Sample*? Hoe gaat hij om met de Feature library (entry/exit/filters)? Begrijpt hij de parameters (ADX, Donchian, ATR) of laat hij standaardwaarden staan? Gebruikt hij tooltips of de Wiki? Snapt hij dat opslaan/naam nodig is? |
| 4 | Stap 02 Preview signals: grafiek met overlays en signalen | Vindt hij stap 02 (workflow-balk bovenaan of scrollen)? Kan hij een signaal koppelen aan de indicator? Valt op dat de preview alleen in-sample is? |
| 5 | Stap 03 Run backtest → metrics, cost breakdown, equity curve | a: kijkt hij naar *Before/After costs* of alleen naar Return? b: vindt hij *Max drawdown*? c: vindt hij de vergelijking In-Sample vs Out-of-Sample? d: vertrouwt hij de resultaten, kijkt hij naar het aantal trades, de waarschuwing "Costs eat most of the return", Sharpe/profit factor? |
| 6 | Stap 04 Review & refine → trade log sorteren/filteren → klik op trade → grafiek stap 02 | Ontdekt hij dat een trade klikbaar is en naar de grafiek springt? Begrijpt hij *Exit Reasons* en *Holding Time*? Kan hij de context van de trade verklaren? |
| 7 | Slippage sensitivity (break-even slippage) | Vindt hij dit onderdeel? Begrijpt hij *bps*? Snapt hij "Not profitable" of "used up <date>"? |
| 8 | Parameter aanpassen → Rerun → Backtest history | Vindt hij Rerun en de geschiedenis van backtests? Kan hij twee runs naast elkaar beoordelen of moet hij onthouden/opschrijven? Let op overfitting: kijkt hij naar out-of-sample of alleen naar in-sample? |
| 9 | Nieuwe strategie, principe Pairs Trading, ETH + BTC | Herkent hij "uit elkaar lopen van koersen" als Pairs Trading? Zoekt hij in de Wiki? Begrijpt hij *Z-Score, cointegratie, p-value, hedge ratio*? Kan hij de logica na afloop in eigen woorden uitleggen? |
| 10 | Workspace: strategie openen, timeframe naar 1m, opslaan (eventueel opnieuw backtesten) → Paper trading → New paper-trading session → wizard: strategie kiezen, aannames checken, starten | Vindt hij waar de timeframe staat en dat hij moet opslaan voordat de sessie de wijziging overneemt? Overschrijft hij zijn 4h-strategie of maakt hij een nieuwe? Draait hij eerst een nieuwe backtest op 1m of start hij meteen? Weet hij dat dit "paper trading" heet? Leest hij stap 2 (execution assumptions, read-only) of klikt hij door? Begrijpt hij dat er geen echte orders naar Kraken gaan? Minimum order-waarschuwing? |
| 11 | Strategy workspace → Edit Existing → strategie zoeken → Backtest history | Vindt hij "Edit Existing"/opgeslagen strategieën? Herkent hij zijn eerste run in de geschiedenis? |
| 12 | Sessie openen → Overview/Metrics/activiteit-tabs, open posities/orders → Pause → Stop | Begrijpt hij dat de strategie elke minuut bij candle close evalueert? Ziet hij evaluaties en eventuele orders binnenkomen, en kan hij ze lezen? Raakt hij in de war als er geen trade plaatsvindt? Is het verschil pauze/stop duidelijk? Schrikt hij van de bevestiging "Stop this session?" |

### Algemene aandachtspunten (gedurende de hele test)

- **Navigatie:** gebruikt hij de workflow-balk (01–04) of scrollt hij? Raakt hij de weg kwijt op de lange workspace-pagina?
- **Terminologie:** welke begrippen leiden tot aarzeling of vragen (bps, taker/maker, round-trip, in-/out-of-sample, drawdown, profit factor, Sharpe, cointegratie, compounding, position sizing)?
- **Hulpmiddelen:** gebruikt hij tooltips (i-iconen), de Wiki of de "Getting started"-tekst? Wanneer wel, wanneer niet? Helpen ze echt?
- **Verwachtingen vanuit andere platformen:** wat zoekt hij dat er niet is (bijv. tekenen op de grafiek, eigen code, alerts, zoeken op naam)? Noteer letterlijke uitspraken als *"Bij TradingView zou ik..."*.
- **Vertrouwen in resultaten:** gelooft hij de cijfers? Vraagt hij naar data-bron, kosten, uitvoering?
- **Foutmeldingen en lege staten:** wat doet hij bij een foutmelding, laadtijd of lege lijst? Is duidelijk wat hij moet doen?
- **Laadtijden:** wordt hij ongeduldig bij backtests (vooral lage timeframes)? Is duidelijk dat er iets gebeurt?
- **Non-verbaal:** zuchten, fronsen, lang zoeken met de muis, herhaald klikken, terugscrollen.

---

## Deel D – Scoreformulier (per taak invullen)

| Taak | Tijd (mm:ss) | Resultaat (Z = zelfstandig, H = met hint, N = niet gelukt) | Aantal/soort hints | Gemak (1–7)* | Opvallende uitspraken / gedrag |
|---|---|---|---|---|---|
| 0 | | | | | |
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |
| 4 | | | | | |
| 5 | | | | | |
| 6 | | | | | |
| 7 | | | | | |
| 8 | | | | | |
| 9 | | | | | |
| 10 | | | | | |
| 11 | | | | | |
| 12 | | | | | |

\* Vraag na elke taak: *"Hoe makkelijk of moeilijk vond je deze taak, op een schaal van 1 (heel moeilijk) tot 7 (heel makkelijk)?"*

---

## Deel E – Nagesprek (10–15 minuten)

1. Wat is je algemene indruk van StratForge?
2. Welke taak vond je het lastigst, en waarom?
3. Op welk moment had je het liefst hulp gehad? Welke vorm van hulp had je gewild (tooltip, uitleg, voorbeeld, tutorial, video, standaardstrategie)?
4. Waren er begrippen of cijfers die je niet begreep of niet vertrouwde?
5. Wat doet StratForge beter dan platformen die je kent? Wat doen die beter?
6. Heb je de Wiki of de info-iconen gebruikt? Waarom wel/niet?
7. Zou je StratForge gebruiken om een strategie te testen voordat je met echt geld handelt? Wat ontbreekt daarvoor?
8. Als je één ding mocht veranderen, wat zou dat zijn?

---

## Deel F – Verwerking

- Zet per taak de knelpunten op een rij en geef elk knelpunt een ernst:
  - **Kritiek:** taak niet gelukt of verkeerde conclusie (bijv. denkt winstgevend terwijl het na kosten verlies is).
  - **Ernstig:** taak alleen met hint gelukt of veel tijdverlies.
  - **Klein:** aarzeling of irritatie, maar zelfstandig opgelost.
- Koppel elke hint die je moest geven aan een concrete verbetering van de gebruikersondersteuning (bijv. tooltip, betere label, onboarding-stap, link naar Wiki, standaardvoorbeeld).
- Noteer ook wat goed ging: functies die zonder hulp gevonden en begrepen werden.
