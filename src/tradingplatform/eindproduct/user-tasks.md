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

**Taak 2 – Een strategie bouwen**
Maak een trendvolgende strategie voor Bitcoin op een 4-uurs grafiek. Gebruik data vanaf 1 januari 2022 en houd 30% van de data apart om de strategie op te controleren. Kies zelf de signalen die je logisch vindt. Geef de strategie een herkenbare naam.

**Taak 3 – Signalen controleren**
Bekijk, voordat je een test draait, waar jouw strategie in het verleden zou hebben gekocht of verkocht. Kies één signaal, kan je uitleggen waarom de strategie daar instapte?

**Taak 4 – Backtesten en beoordelen**
Test je strategie op historische data. Beantwoord daarna:
- a. Is de strategie winstgevend **na** kosten?
- b. Wat was het grootste verlies vanaf een top (in %)?
- c. Presteert de strategie op de apart gehouden data beter of slechter dan op de data waarop je hem hebt ontwikkeld?
- d. Zou je deze strategie met echt geld gebruiken? Waarom wel/niet?

**Taak 5 – Een slechte trade onderzoeken**
Zoek de trade met een grootste verlies. Bekijk deze trade in de grafiek.

**Taak 6 – Hoe gevoelig is je strategie voor kosten?**
Zoek uit hoeveel slippage je strategie kan verdragen voordat hij geen winst meer maakt.

**Taak 7 – Verbeteren en vergelijken**
Pas één instelling van je strategie aan waarvan je denkt dat die het resultaat verbetert. Test opnieuw en vergelijk het nieuwe resultaat met het vorige.

**Taak 8 – Een onbekend principe**
Maak een strategie die handelt op het tijdelijk uit elkaar lopen van de koersen van Ethereum en Bitcoin. Test deze strategie en vertel in eigen woorden wanneer deze strategie koopt en verkoopt.

**Taak 9 – Paper trading starten**
Je wilt je beste strategie laten meedraaien op live marktdata, zonder echt geld te gebruiken.  Maak voor nu een nieuwe strategie met een timeframe van 1-minuut, zodat je tijdens deze test ook echt iets ziet gebeuren. Zet daarna paper trading op.

**Taak 10 – Terugkomen**
Stel dat je een andere keer terugkomt op de pagina van StratForge. Open de strategie uit taak 2 opnieuw en vind het resultaat van je eerste backtest terug.

**Taak 11 – Paper trading volgen en stoppen**
Laat de sessie minimaal 10 minuten lopen. Bekijk daarna je lopende sessie. Vertel: wat doet de strategie nu, heeft hij posities open en wanneer kijkt hij opnieuw naar de markt? Zet de sessie daarna even op pauze en stop hem vervolgens helemaal.

---

## Deel C – Observatiepunten per taak (alleen voor facilitator)

| Taak | Verwachte route in StratForge | Waar op letten | Obeservatie|
|---|---|---|---|
| 1 | Home, hoofdmenu (Home, Strategy workspace, Paper trading, Wiki) | Begrijpt hij binnen 2 min het doel en de volgorde *strategie → backtest → paper trading*? Merkt hij de "Getting started"-uitleg en de Wiki op? Vergelijkt hij met platformen die hij kent? | Hij begreep het doel en de volgorde, StratForge is redelijk uniek in het feit that het zowel Paper- als Automated Trading aanbiedt. De wiki had hij niet gelijk opgemerkt, maar hij was dan ook vooral gefocust op de strategy workspace. |
| 2 | Workspace stap 01: principe Trend Following, BTC, 4h, startdatum, split 70/30, features via Feature library, titel | Kiest hij het juiste principe zonder hulp? Begrijpt hij *train/test split*, *In-Sample/Out-of-Sample*? Hoe gaat hij om met de Feature library (entry/exit/filters)? Begrijpt hij de parameters (ADX, Donchian, ATR)? Gebruikt hij tooltips of de Wiki? Snapt hij dat opslaan/naam nodig is? | Hij begreep zelf goed hoe de eerste instellingen en features/parameters werken, hij merkte wel op dat veel gebruikers de data split niet zullen begrijpen en dat een aanvullende regel uitleg nodig is. Hij maakte geen gebruik van de wiki, maar stelde in plaats daarvan mij vragen. Het opslaan vond hij verwarrend en hij vergat soms aanpassingen op te slaan. Ook de knoppen na de run backtest: opslaan en eerst opslaan vond hij verwarrend.
| 3 | Stap 02 Preview signals: grafiek met overlays en signalen | Vindt hij stap 02 (workflow-balk bovenaan of scrollen)? Kan hij een signaal koppelen aan de indicator? | Na het klikken op de preview werd de preview niet zichtbaar (hij moest hier eerst voor scrollen) en hij snapte dus niet dat er niks gebeurde. Hij wilde inzien wat de entry triggers zijn en hij vond het goed dat dit zichtbaar was. Ook begreep hij de signalen goed. |
| 4 | Stap 03 Run Backtest | Begrijpt hij hoe hij position allocation en sizing kan gebruiken? Begrijpt hij hoe de trading fees en hoe hij deze kan aanpassen? | Hij begreep hoe de position sizing and allocation werkte en paste dit zelf aan. Ook merkte hij weer op dat de data split misschien niet voor elke gebruiker begrijpelijk is. Daarnaast zei hij dat voor de meeste gebruikers het start kapitaal 100.000 zal zijn, doordat ze gebruik maken van een prop firm. |
| 5 | Stap 04 Review & refine → metrics, cost breakdown, equity curve | a: kijkt hij naar *Before/After costs* of alleen naar Return? b: vindt hij *Max drawdown*? c: vindt hij de vergelijking In-Sample vs Out-of-Sample? d: vertrouwt hij de resultaten, kijkt hij naar het aantal trades, de waarschuwing "Costs eat most of the return", Sharpe/profit factor? | Hij wilde graag in de overview ook de metric win rate gelijk kunnen inzien. Verder vond hij het erg inzichtelijk. Hij begreep ook dat strategiën met een lager timeframe meer kosten maken, dan met een hoger timeframe als 1 dag. |
| 6 | Stap 04 Review & refine → trade log sorteren/filteren → klik op trade → grafiek stap 02 | Ontdekt hij dat een trade klikbaar is en naar de grafiek springt? Begrijpt hij *Exit Reasons* en *Holding Time*? Kan hij de context van de trade verklaren? | Uit de trades kon hij opmaken dat de shorts verlies maakten, dus wilde hij zijn strategie opnieuw runnen, maar dan met alleen longs. Dit was nog niet mogelijk. Hij vond het duidelijk verder. |
| 7 | Strategy workspace → Edit Existing → strategie zoeken → Backtest history | Vindt hij "Edit Existing"/opgeslagen strategieën? Herkent hij zijn eerste run in de geschiedenis? | Hij vond het verwarrend toen hij van paper trading terug navigeerde naar de strategy workspace, dat zijn strategie er niet meer stond. Uitendelijk begreep hij wel dat hij op load existing kon klikken om zijn strategie terug te halen. Verder sprak het voor zich. |
| 8 | Sessie openen → Overview/Metrics/activiteit-tabs, open posities/orders → Pause → Stop | Begrijpt hij dat de strategie elke minuut bij candle close evalueert? Ziet hij evaluaties en eventuele orders binnenkomen, en kan hij ze lezen? Raakt hij in de war als er geen trade plaatsvindt? Is het verschil pauze/stop duidelijk? Schrikt hij van de bevestiging "Stop this session?" | Hij begreep de manier hoe candles geëvalueerd worden en dat de candles steeds opnieuw weergegeven worden in de grafiek. |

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

## Deel F – Overige feedback

- Bij het openen van de website moet gelijk te zien zijn dat het gaat om crypto trading, met een grafiek.
