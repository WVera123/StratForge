# Merkidentiteit StratForge: waar het merk voor staat, en welke typografie en kleur daaruit volgen

Dit document legt vast waar StratForge voor staat. Daarna worden daar ontwerpprincipes uit afgeleid, en op basis hiervan worden typografie en kleur gekozen. Iedere keuze is terug te voeren op het merk, op hoe het product gebruikt wordt, of op onderzoek. Waar een bewering over waarneming of gedrag gaat, staat de bron erbij. Waar een getal uit een eigen meting komt (contrast, kleurverschil, letterbreedte), staat in hoofdstuk 10 hoe het gemeten is.

Toegankelijkheid voor mensen met een visuele beperking is daarbij geen los hoofdstuk achteraf, maar een eis aan iedere keuze. Hoofdstuk 8 werkt dat uit; de kleuren in hoofdstuk 7 zijn al op die toetsing aangepast.

## 1. Wat StratForge is

StratForge is een platform waarop mensen zonder te programmeren cryptotradingstrategieën bouwen, die testen op historische data, ze draaien op live data zonder geld (paper trading), en uiteindelijk dezelfde strategie met echt geld laten handelen op hun eigen Kraken-account (automated trading).

Het product is een ladder, en iedere trede moet verdiend worden:

| Stap               | Wat er gebeurt                                                                                           | Wat er op het spel staat                |
| ------------------ | -------------------------------------------------------------------------------------------------------- | --------------------------------------- |
| 01 Build           | Een principe kiezen (trend following, mean reversion, pairs trading, rule-based) en parameters instellen | Niets                                   |
| 02 Preview         | De signalen op de grafiek zien                                                                           | Niets                                   |
| 03 Backtest        | De strategie op historische data draaien, inclusief fees, slippage en positiegrootte                     | Niets, maar het resultaat kan misleiden |
| 04 Review & refine | Resultaten lezen, vergelijken, aanpassen                                                                 | Risico op overfitting                   |
| Paper trading      | Dezelfde strategie, live data, geen geld                                                                 | Tijd                                    |
| Automated trading  | Dezelfde strategiecode, echt geld                                                                        | Geld                                    |

Twee feiten bepalen het merk meer dan al het andere. Ten eerste is de strategiecode die met echt geld draait dezelfde code die getest is; er wordt tussendoor niets herschreven. Ten tweede toont het product kosten, slippage, minimale ordergroottes en drawdowns openlijk. In het expertinterview voor het paper-tradingonderzoek staat waarom: een model dat zonder transactiekosten winst maakt, doet dat met transactiekosten lang niet altijd, en overfitting en lookahead bias zorgen ervoor dat backtests vaak resultaten opleveren die te mooi zijn om waar te zijn (expertinterview, zie [interviewpt.md](./interviewpt.md)).

## 2. De naam

**Strat** is de strategie: een set regels op basis waarvan wordt gehandeld en die een onderbuikgevoel vervangt.

**Forge** is de smederij: de plek waar ruw materiaal een gereedschap wordt. Metaal wordt verhit, gevormd, gehamerd, afgeschrikt en ontlaten, en iedere ronde test of de vorm standhoudt. Dat is precies de werkwijze van het product: bouwen, testen onder historische druk, verfijnen, opnieuw testen onder live omstandigheden, en pas dan echt gebruiken.

De naam zegt ook wat StratForge niet is. De vergelijking hieronder tussen de mijn en de smederij komt uit een gesprek met Claude, een AI-taalmodel van Anthropic (Anthropic, 2026). Crypto zit vol beelden van winning: mining, goud, "to the moon", de toevalstreffer. Een mijn is de plek waar je hoopt waarde te vinden. Een smederij is de plek waar je waarde maakt, door herhaling en testen. StratForge hoort bij die tweede wereld. Dat verschil komt in iedere ontwerpbeslissing hieronder terug: het merk beloont het proces, niet geluk.

## 3. Voor wie het is

De gebruiker van StratForge is een **systematische particuliere trader**: iemand die met eigen geld handelt en impulsen wil vervangen door geteste regels. Deze groep loopt van:

- **De beginnende trader**, die weet wat een moving average is maar nog nooit een backtest heeft gedaan. Die heeft de wiki, begeleide stappen en uitleg bij iedere maatstaf nodig.
- **De ervaren trader**, die handmatig heeft gehandeld en wil vastleggen wat hij of zij doet. Die heeft dichtheid, snelheid en exacte getallen nodig.

Binnen beide groepen zitten mensen met een visuele beperking: kleurenblindheid, verminderde contrastgevoeligheid, slechtziendheid. Zij zijn geen aparte doelgroep, maar een deel van iedere doelgroep (zie hoofdstuk 8).

Wat alle gebruikers gemeen hebben, weegt zwaarder dan wat ze scheidt:

- **Er zijn geld en emotie mee gemoeid.** Verlies weegt psychologisch ongeveer twee keer zo zwaar als een even grote winst (Kahneman & Tversky, 1979). Hoe een interface verlies toont, beïnvloedt beslissingen: in acht experimenten met 1.451 deelnemers verminderde het tonen van financiële data in rood in plaats van zwart de bereidheid om risico te nemen met ongeveer 15 tot 30 %, en hield het pessimistische verwachtingen na een koersdaling langer vast (Bazley et al., 2021).
- **Ze lezen meer getallen dan tekst.** Rendement, drawdown, win rate, fees, prijzen tot acht decimalen.
- **Ze zijn sceptisch over hype.** Wie zich een tijd in de cryptowereld heeft bewogen, kent de neondashboards, de afteltimers en de beloftes.
- **Ze werken lang achter elkaar.** Strategieën bouwen en vergelijken is analytisch werk, geen snelle blik op een koers.

## 4. Waar StratForge voor staat

### 4.1 Belofte

> **Bouw een strategie, bewijs dat hij werkt, en vertrouw hem pas daarna je geld toe.**

### 4.2 Kernwaarden

| Waarde                          | Betekenis                                                                                         | Waar het in het product zichtbaar is                                                                               |
| ------------------------------- | ------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| **Eerst getest, dan vertrouwd** | Niets gaat naar echt geld zonder de stappen ervoor te doorlopen                                   | De ladder Build → Backtest → Paper → Automated; dezelfde strategiecode in iedere stap                              |
| **Eerlijke getallen**           | Het product toont ook de onflatteuze getallen, en op dezelfde manier als de flatteuze             | Fees, slippage, spread, waarschuwingen voor minimale ordergrootte, drawdown, profit factor; kostenopbouw per trade |
| **Begeleid, niet afgeschermd**  | Bij iedere stap is uitleg beschikbaar, maar een ervaren gebruiker wordt nooit afgeremd            | De ontwerprichting "Modular & Guided", de wiki, uitleg in de interface                                             |
| **Rustige controle**            | De gebruiker heeft de regie, juist als er iets misgaat                                            | Noodstop, bevestigingsstappen bij echt geld, meldingen in de app in plaats van alarmerende e-mails                 |
| **Voor iedereen leesbaar**      | Of je nu kleurenblind bent, slecht contrast ziet of inzoomt: elk getal en elke status is te lezen | De toegankelijkheidseisen in hoofdstuk 8                                                                           |

### 4.3 Persoonlijkheid

| StratForge is     | StratForge is niet                                       |
| ----------------- | -------------------------------------------------------- |
| Precies           | Kil of bureaucratisch                                    |
| Rustig            | Opwindend, dringend of feestelijk                        |
| Uitleggend        | Betuttelend                                              |
| Doordacht gebouwd | Technisch om het technische ("alleen voor programmeurs") |
| Eerlijk           | Promotioneel                                             |
| Een werkplaats    | Een casino, en ook geen bank                             |

### 4.4 Positie in de markt

Het visuele landschap rond StratForge valt in vier groepen uiteen. Ieder daarvan zendt een boodschap uit die StratForge niet wil uitzenden:

| Groep                         | Typische visuele taal                                                          | De boodschap                         | Waarom het niet bij StratForge past                                                                                                                                                                                         |
| ----------------------------- | ------------------------------------------------------------------------------ | ------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Crypto-exchanges              | Zwarte achtergronden, neongroen en -rood, oranje accenten, knipperende tickers | Snelheid, spanning, altijd aan       | StratForge draait om langzaam nadenken, niet om snel reageren                                                                                                                                                               |
| Gegamificeerde brokers        | Fel groen, speelse letters, feestanimaties                                     | Handelen is leuk en makkelijk        | Robinhood haalde op 31 maart 2021 zijn confetti-animatie weg, nadat politici en toezichthouders kritiek hadden geuit op het gamificeren van beleggen (CNBC, 2021). StratForge wil geen trade belonen, alleen een goed geteste strategie |
| Professionele terminals       | Zeer compact, monospace, donker, veel panelen                                  | Alleen voor professionals            | Het sluit de beginnende trader buiten                                                                                                                                                                                       |
| Banken en vermogensbeheerders | Marineblauw, schreefletters, foto's van mensen                                 | Autoriteit, "wij beheren het voor u" | StratForge beheert geen geld; de gebruiker bouwt en beslist. Institutionele autoriteit claimen zou ook misleidend zijn (zie de MiCA-analyse in het onderzoek naar automated trading)                                        |

StratForge zit in de open ruimte daartussen: **een rustige, lichte werkplaats die getallen serieus neemt.**

## 5. Van merk naar ontwerpprincipes

Deze principes zijn de maatstaf voor iedere keuze in typografie en kleur hieronder.

1. **Getallen zijn de hoofdinhoud.** Een lettertype wordt eerst gekozen op hoe goed het cijfers zet, en pas daarna op tekst.
2. **Kleur draagt betekenis, nooit sfeer.** Iedere kleurtoon heeft precies één taak. Decoratie krijgt geen eigen kleur.
3. **Rustig bij verlies.** Verlies is een normale uitkomst van een strategie, geen noodgeval. De interface meldt het, maar slaat geen alarm.
4. **Gemaakt voor lang lezen.** Leesbaarheid gaat boven sfeer.
5. **Eén accent.** Het accent betekent "hier kun je iets doen" of "hier ben je", en verder niets.
6. **Nooit alleen kleur.** Iedere betekenis die kleur draagt, wordt ook gedragen door een teken, icoon, woord of vorm (WCAG 1.4.1).
7. **Getoetst op beperkingen.** Iedere kleur en iedere tekstgrootte wordt gecontroleerd op contrast en met een simulatie van kleurenblindheid voordat hij in het product komt.

## 6. Typografie

### 6.1 Wat het merk van een lettertype vraagt

Uit de principes hierboven volgt dat het lettertype:

- cijfers goed moet zetten: tabulaire cijfers (cijfers van gelijke breedte), zodat kolommen met getallen netjes onder elkaar staan en een veranderende koers de regel niet laat verspringen;
- een zo groot mogelijke x-hoogte moet hebben, omdat de x-hoogte bepaalt hoe groot tekst voor het oog is (Legge & Bigelow, 2011);
- **gebouwd** moet aanvoelen, alsof het ontworpen is, zonder op code te lijken;
- neutraal genoeg moet zijn om de getallen niet in de weg te zitten;
- een breed bereik aan gewichten moet hebben, zodat hiërarchie uit gewicht kan komen in plaats van uit grootte (dat houdt volle schermen compact);
- vrij gelicentieerd en op het web beschikbaar moet zijn.

### 6.2 Keuze: Manrope

Manrope (Mikhail Sharanda, 2018; open source onder de OFL) is een grotesk met een geometrische opbouw. De lettervormen zijn opgebouwd uit consequente geometrische vormen met een gelijkmatige lijndikte. Dat geeft het "doordacht gebouwde" karakter van gesmeed gereedschap; dat is een merkkeuze.

De technische eigenschappen zijn gemeten in de fontbestanden zelf (zie hoofdstuk 10):

| Lettertype                            | x-hoogte (em) | Gemiddelde breedte a–z, 0–9 (em) | Gewichten | Tabulaire cijfers | Gemarkeerde nul |
| ------------------------------------- | ------------- | -------------------------------- | --------- | ----------------- | --------------- |
| **Manrope**                           | 0,540         | 0,533                            | 200–800   | Ja                | Nee             |
| Inter                                 | 0,546         | 0,552                            | 100–900   | Ja                | Optioneel       |
| Arial (metrisch gelijk aan Helvetica) | 0,519         | 0,508                            | 2         | Nee               | Nee             |
| Atkinson Hyperlegible Next            | 0,496         | 0,510                            | 200–800   | Ja                | Ja              |

Wat daaruit volgt:

- **Een grote x-hoogte.** Manrope heeft een x-hoogte van 0,540 em, 4 % groter dan Arial en 9 % groter dan Atkinson Hyperlegible Next. Bij dezelfde lettergrootte is Manrope-tekst dus voor het oog groter. Dat weegt zwaar bij kleine tabeltekst (zie 6.5).
- **Tabulaire cijfers en hoofdlettervormen.** Het fontbestand bevat de OpenType-features `tnum` (tabulaire cijfers) en `case` (leestekens aangepast aan hoofdletters). `tnum` is nodig voor iedere kolom met getallen, `case` voor labels in hoofdletters zoals "WIN RATE (%)".
- **Gewichten van 200 tot 800.** Daarmee is een volledige hiërarchie mogelijk binnen één familie.
- **Breedte.** Manrope is 3,5 % smaller dan Inter, maar 5 % breder dan Arial en Atkinson Hyperlegible Next. Smalheid is dus geen argument voor Manrope.

**Overwogen alternatieven:**

| Lettertype                             | Afweging                                                                                                                                                                                                                                                                                                                                                                                                                            |
| -------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Atkinson Hyperlegible Next             | Het sterkste alternatief. Ontworpen door het Braille Institute voor lezers met een visuele beperking, met lettervormen die bewust van elkaar verschillen (zoals I, l en 1, en 0 en O), sinds 2025 in zeven gewichten en met tabulaire cijfers (Braille Institute, 2025; eigen meting). Het nadeel ten opzichte van Manrope is een 9 % kleinere x-hoogte, wat bij de kleine tabeltekst van StratForge zwaar weegt. Wordt het merk later herzien, dan is dit de eerste kandidaat |
| Inter                                  | Technisch vrijwel gelijk aan Manrope (x-hoogte, cijfers). De keuze tegen Inter is een merkkeuze: Manrope geeft StratForge een eigen gezicht                                                                                                                                                                                                                                                                                         |
| IBM Plex Sans                          | De huisletter van IBM; een product dat het gebruikt, leent die identiteit                                                                                                                                                                                                                                                                                                                                                           |
| Een schreefletter (bijv. Source Serif) | Een merkkeuze: schreefletters horen bij de redactionele en bankachtige uitstraling die StratForge in 4.4 juist niet zoekt                                                                                                                                                                                                                                                                                                           |
| Overal monospace                       | Een merkkeuze: monospace is de taal van terminals en code, terwijl de strategie builder juist bestaat zodat er geen code nodig is. Monospace blijft wel in gebruik voor machinestrings (6.4)                                                                                                                                                                                                                                        |

### 6.3 Cijfers

Omdat getallen de hoofdinhoud zijn, krijgen ze eigen regels:

- **Tabulaire cijfers overal waar getallen vergeleken worden**: tabellen, KPI-tegels, koersen, winst en verlies. Zet `font-variant-numeric: tabular-nums` op die elementen. Nu staat dat in slechts twee stylesheets.
- **Rechts uitgelijnd, met een vast aantal decimalen per kolom**, zodat de decimale punten onder elkaar staan.
- **Altijd het teken tonen**: `+4,2 %` en `−4,2 %`, met het echte minteken (U+2212), niet met het koppelteken (U+002D). In Manrope is het minteken 1080 eenheden breed, bijna gelijk aan het plusteken (1160), terwijl het koppelteken maar 840 eenheden breed is. Positieve en negatieve getallen lijnen daardoor beter uit. Het teken draagt winst en verlies onafhankelijk van kleur (principe 6).
- **Eenheden en valuta in een lichter gewicht of lichtere kleur** dan het getal (`1.250,00` in 600, `EUR` in 400 en de grijze tekstkleur), zodat het getal de nadruk krijgt.
- **Kerngetallen in gewicht 700**, niet zwaarder. Vetter dan nodig helpt het lezen niet: in onderzoek naar letterdikte verbeterde vette tekst de leessnelheid niet, en bij de dikste en de dunste varianten daalde de leessnelheid juist met ongeveer een vijfde (Bernard et al., 2013).

### 6.4 Monospace: alleen voor machinestrings

Manrope heeft een nul zonder streep of punt (het glyph bestaat uit twee contouren), waardoor `0` en `O` alleen in breedte verschillen. Bij strings die een gebruiker teken voor teken moet kopiëren of controleren is dat een risico. Monospace wordt daarom **alleen** gebruikt voor:

- order-ID's, transactie-ID's en delen van API-sleutels;
- regelexpressies in de rule-based builder, als ze als formule getoond worden;
- technische logregels.

De systeemstack (`ui-monospace, "Cascadia Mono", Consolas, monospace`) volstaat: die hoeft niet gedownload te worden. Cascadia Mono en Consolas hebben allebei een gemarkeerde nul (drie contouren in plaats van twee; eigen meting). Koersen en winst/verlies blijven in Manrope met tabulaire cijfers, omdat mensen ze lezen en niet kopiëren.

### 6.5 Typeschaal

De CSS bevat nu meer dan twintig verschillende lettergroottes, en de meestgebruikte zijn 11 px (115 keer), 10 px (93 keer) en 9 px (15 keer).

Om te beoordelen of dat klein is, helpt een omrekening naar de hoek die een letter in het oog maakt. Volgens de CSS-specificatie komt één CSS-pixel op armlengte overeen met ongeveer 0,0213° (W3C, 2024). Lezen gaat vlot zolang de x-hoogte tussen ongeveer 0,2° en 2° ligt; daaronder neemt de leessnelheid af (Legge & Bigelow, 2011). Voor Manrope (x-hoogte 0,540 em) geeft dat:

| Lettergrootte | x-hoogte in het oog |
| ------------- | ------------------- |
| 9 px          | 0,10°               |
| 11 px         | 0,13°               |
| 12 px         | 0,14°               |
| 14 px         | 0,16°               |
| 16 px         | 0,18°               |
| 18 px         | 0,21°               |

Ook 16 px ligt dus nog net onder de 0,2°. Voor slechtziende lezers ligt de grens waaronder het lezen vertraagt hoger (Legge et al., 1985). De huidige 9 tot 11 px ligt ver onder die grens. De schaal hieronder zet lopende tekst daarom op 16 px en de interface op 14 px, en houdt 12 px als ondergrens voor labels en tabelkoppen. Dat blijft een compromis voor volle tabellen; daarom moeten inzoomen en een grotere standaardletter altijd werken (regels 13 en 14 in 8.4).

| Token               | Grootte / regelhoogte                                 | Gewicht | Gebruik                                      |
| ------------------- | ----------------------------------------------------- | ------- | -------------------------------------------- |
| `--sf-text-display` | 3.5rem (56 px) / 1.07, letter-spacing −0.04em         | 800     | Alleen de hero op de homepage                |
| `--sf-text-h1`      | 2rem (32 px) / 1.2, −0.03em                           | 700     | Paginatitel                                  |
| `--sf-text-h2`      | 1.5rem (24 px) / 1.25, −0.02em                        | 700     | Sectietitel                                  |
| `--sf-text-h3`      | 1.125rem (18 px) / 1.33, −0.01em                      | 700     | Titel van een kaart                          |
| `--sf-text-metric`  | 1.5rem (24 px) / 1.17, tabulair                       | 700     | KPI-waarde in een tegel                      |
| `--sf-text-body-lg` | 1rem (16 px) / 1.6                                    | 400     | Wiki, homepage, uitleg                       |
| `--sf-text-body`    | 0.875rem (14 px) / 1.55                               | 400–500 | Interface van de app, formulieren            |
| `--sf-text-table`   | 0.8125rem (13 px) / 1.4, tabulair                     | 500     | Tabelcellen                                  |
| `--sf-text-label`   | 0.75rem (12 px) / 1.33, hoofdletters, +0.06em, `case` | 600     | Kolomkoppen, labels bij maatstaven, staptags |

Regels die hieruit volgen:

- **12 px is het minimum.**
- **Groottes in `rem`, niet in `px`.** Een `rem` schaalt mee met de standaardlettergrootte die de gebruiker in de browser instelt; `px` doet dat niet. Bij de bezoekers van het Internet Archive had ongeveer 3 % een andere standaardlettergrootte ingesteld, vrijwel altijd groter (Minto, 2018). Nu staat alles in `px`, dus deze gebruikers krijgen geen grotere tekst.
- **Korte labels in hoofdletters zijn toegestaan.** Bij kleine lettergroottes worden hoofdletters juist sneller gelezen dan gemengde tekst, ook door slechtziende lezers; bij grotere lettergroottes verdwijnt dat verschil (Arditi & Cho, 2007, met vier slechtziende deelnemers). Hoofdletters krijgen extra letterafstand, volgens de typografische regel om reeksen hoofdletters altijd te spatiëren (Bringhurst, 2012).
- **Lopende tekst nooit in hoofdletters.** De dyslexiestijlgids van de British Dyslexia Association raadt hoofdletters af voor doorlopende tekst, omdat kleine letters makkelijker te lezen zijn (British Dyslexia Association, 2023).
- **Grote koppen krijgen negatieve letterafstand.** Dit is een stijlkeuze voor een compacter koppenbeeld en geen leesbaarheidsmaatregel; het geldt alleen vanaf 18 px.
- **Wikitekst op maximaal 80 tekens per regel**, de grens die WCAG 1.4.8 (niveau AAA) stelt voor lezers met een visuele of leesbeperking. Langere regels worden op een scherm niet per se langzamer gelezen (Dyson & Kipping, 1998), maar de WCAG-grens is leidend, omdat die specifiek voor deze lezers is opgesteld. In CSS: `max-width: 68ch`, wat ruim onder de 80 tekens blijft.

### 6.6 Rollen van gewichten

| Gewicht | Rol                                                 |
| ------- | --------------------------------------------------- |
| 400     | Lopende tekst                                       |
| 500     | Interfacetekst, tabelcellen, waarden in formulieren |
| 600     | Labels, knoppen, navigatie                          |
| 700     | Koppen, benadrukte getallen, kerngetallen           |
| 800     | Alleen de hero-tekst op de homepage                 |

Gewichten 200 en 300 worden niet voor tekst gebruikt. De dunste letters gaven in onderzoek naar letterdikte een lagere leessnelheid dan normale letters (Bernard et al., 2013). Zwaardere gewichten dan nodig helpen evenmin (zie 6.3); daarom is 800 alleen voor de grote hero-tekst.

## 7. Kleur

### 7.1 Methode: eerst de betekenissen verdelen, dan pas de merkkleur

De meeste merken kiezen een merkkleur en bouwen daar een palet omheen. Bij StratForge is de volgorde omgedraaid, omdat in een tradingproduct een aantal kleuren al iets **betekent** voordat het merk iets zegt:

- **groen en rood** betekenen in westerse markten omhoog en omlaag: van een koers, en van het geld van de gebruiker;
- **geel** betekent voorzichtig: in veiligheidssignalering is geel de kleur voor waarschuwing (ISO, 2011);
- **donkerrood** betekent dat er iets misging.

Dat zijn conventies die de gebruiker zelf meeneemt. Als de merkkleur botst met een ervan, gaat de merkkleur iets onbedoelds zeggen. Een groen merk laat iedere knop op winst lijken; een geel merk laat het hele product op een waarschuwing lijken; een oranje merk leent de kleur van het Bitcoin-logo. De merkkleur moet daarom **zo ver mogelijk** af liggen van de kleuren die al bezet zijn.

Daarna komt een tweede toets: blijven de kleuren van elkaar te onderscheiden voor mensen die kleuren anders zien? Die toets (hoofdstuk 8) heeft de kleuren voor winst en verlies veranderd ten opzichte van de huidige app.

### 7.2 Een lichte basis, geen donkere

De meeste tradingplatforms zijn donker. StratForge is bewust licht, om twee redenen:

1. **Leesprestatie.** Donkere tekst op een lichte achtergrond (positieve polariteit) geeft betere lees- en correctieprestaties dan lichte tekst op donker, bij zowel jongere als oudere volwassenen (Piepenbrock et al., 2013). Een vervolgonderzoek vond bij positieve polariteit ook kleinere pupillen; de verklaring is dat een kleinere pupil een scherper netvliesbeeld geeft (Piepenbrock et al., 2014). StratForge vraagt gebruikers rapporten te lezen, tabellen te vergelijken en uitleg te bestuderen: precies dat soort taken.
2. **Merkpositie.** Het donkere scherm is de taal van exchanges en terminals: de markt die nooit slaapt, haast, spanning. Een licht oppervlak zegt "werkplaats" en "notitieboek": een plek waar je gaat zitten om na te denken. Dit beeld van de werkplaats en het notitieboek komt uit een gesprek met Claude, een AI-taalmodel van Anthropic (Anthropic, 2026).

Er is één belangrijke uitzondering. Slechtziende lezers met troebele oogmedia, zoals bij staar, lazen in onderzoek juist sneller met witte tekst op een zwarte achtergrond; een groot licht vlak geeft in een troebel oog strooilicht (Legge et al., 1985). Daarom krijgt StratForge in hoofdstuk 8 een donker thema als optie, dat de systeeminstelling van de gebruiker volgt. Licht blijft de standaard.

De merkvariant op donker (marineblauwe achtergrond `#20283F` met het indigo accent) wordt daarnaast gebruikt voor merkmomenten zoals logo-animaties in video's.

### 7.3 Inkt en neutrale kleuren: marineblauw in plaats van zwart, koel in plaats van warm

- **Tekst is marineblauw `#20283F`, niet zwart.** Dit is een merkkeuze: marineblauw sluit aan bij het indigo accent. Het kost nauwelijks leesbaarheid: marineblauw haalt 14,6:1 op wit, ruim boven de strengste WCAG-eis van 7:1 (WCAG 1.4.6).
- **Alle neutrale kleuren neigen naar het accent.** De grijzen en achtergronden hebben een kleurtoon van ongeveer 222–225°, dicht bij de 239° van het accent. Daardoor oogt het palet als één geheel. Dit is een merkkeuze.
- **Koel, niet warm.** Warme grijzen (beige, crème) passen bij papier en tijdschriften; koele grijzen sluiten aan bij het accent. Ook dit is een merkkeuze.
- **Lopende tekst in inkt, niet in grijs.** De leessnelheid hangt af van het contrast van de tekst. Bij normaal zicht blijft lezen vlot tot het contrast flink daalt, maar bij slechtziende lezers daalt de leessnelheid al bij een kleinere afname van contrast (Legge et al., 1987; Rubin & Legge, 1989). Om vlot te lezen moet het contrast van tekst bovendien een veelvoud zijn van het kleinste contrast dat iemand nog kan waarnemen (Whittaker & Lovie-Kitchin, 1993). De contrastgevoeligheid neemt daarnaast vanaf ongeveer 40 tot 50 jaar af (Owsley et al., 1983). Grijze tekst (4,93:1) blijft daarom voor korte bijzaken, zoals labels en tijdstempels. Lange teksten, zoals in de wiki, staan in inkt (13,5:1).
- **Hiërarchie door achtergrondstappen, ondersteund door randen.** Pagina `#F4F6FD`, kaart `#FFFFFF`, verzonken vlakken `#F0F2F9`. Het verschil in helderheid tussen pagina en kaart is een Weber-contrast van 8,4 %. Op de Pelli-Robson-kaart, de standaardtest voor contrastgevoeligheid, komt 8,4 % overeen met een score van 1,07 (Pelli et al., 1988): wie een lagere score heeft, ziet de rand van de kaart niet. Omdat vlot werken een contrast vraagt dat een veelvoud is van de drempel (Whittaker & Lovie-Kitchin, 1993), geldt dat in de praktijk ook voor mensen met een iets betere score. De Pelli-Robson-kaart meet letters en geen randen; de vergelijking geeft daarom een indicatie, geen exacte grens. Kaarten krijgen daarom altijd een rand (`#DDE2F0`, Weber-contrast 31,5 % op wit, overeenkomend met een Pelli-Robson-score van 0,50) en een kop. De rand is daardoor voor een veel grotere groep zichtbaar.

### 7.4 Het accent: indigo `#5D5FEF`

Het accent is om drie redenen gekozen, in volgorde van gewicht.

**1. De grootst mogelijke afstand tot de bezette kleuren.** Op de kleurencirkel (kleurtoon in HSL) ligt indigo (239°) 71° van het winstgroen (168°), 138° van het verliesrood (17°) en 169° van het waarschuwingsgeel (48°). Een sterk verzadigde kleurtoon die van alle drie tegelijk zo ver af ligt, is er niet. Ook bij rood-groenkleurenblindheid blijft indigo ver van de betekeniskleuren (zie 8.3).

**2. Buiten de clichés van de markt.** Oranje is de kleur van het Bitcoin-logo en neongroen die van veel exchanges en gegamificeerde brokers (zie 4.4). Indigo hoort bij geen van beide.

**3. Een grens aan de andere kant.** Kraken, de exchange waarop StratForge handelt, gebruikt sinds zijn rebranding een paarse merkkleur (Kraken, z.d.). Als het accent van StratForge richting paars zou schuiven, zou het product kunnen ogen als een onderdeel van Kraken of als officiële partner. Het accent blijft daarom aan de blauwe kant van indigo.

**Regels voor gebruik:**

- Het accent beslaat niet meer dan ongeveer 5 % van een scherm: primaire knoppen, de actieve stap, links, focusringen, het geselecteerde item.
- Er is **één** primaire knop (in accentkleur) per weergave.
- Het accent komt in een grafiek nooit voor als winst of verlies, en wordt niet voor decoratie gebruikt.
- Witte tekst op `#5D5FEF` haalt 4,83:1 (voldoet aan WCAG AA). Voor **tekst** in accentkleur op een lichte achtergrond geldt `#4C4EE0` (5,6:1 op de paginaachtergrond), omdat `#5D5FEF` zelf op `#F4F6FD` net onder 4,5:1 blijft.
- Links zijn naast de kleur ook onderstreept, omdat kleur alleen niet als onderscheid mag dienen (WCAG 1.4.1).

### 7.5 Winst en verlies: groen en rood, bewust ingetogen

Groen en rood blijven gereserveerd voor winst en verlies, omdat dat in westerse markten de conventie is. Binnen die conventie maakt StratForge vijf bewuste keuzes.

**1. Een groen dat naar blauw neigt en een rood dat naar oranje neigt.** De huidige app gebruikt `#159B70` en `#D94F60`. Bij rood-groenkleurenblindheid liggen die twee bijna op elkaar (zie 8.3: kleurverschil 16–17 tegen bijna 100 bij normaal zicht). Door het groen naar blauw te verschuiven (`#12876F`) en het rood naar oranje (vermiljoen, `#C2410C`), wordt het verschil bij protanopie en deuteranopie twee tot drie keer zo groot (40 en 55), terwijl de kleuren groen en rood blijven. Het palet van Okabe en Ito (2008), dat ontworpen is om voor alle vormen van kleurenblindheid onderscheidbaar te zijn, gebruikt dezelfde combinatie van blauwgroen en vermiljoen.

**2. Gelijk gewicht.** Groen en rood hebben ongeveer dezelfde helderheid en verzadiging, zodat geen van beide meer aandacht vraagt dan de ander. Rood in financiële data maakt mensen risicomijdender en houdt pessimisme na een daling langer vast (Bazley et al., 2021), en verlies weegt al zwaarder dan winst (Kahneman & Tversky, 1979). Een fel, alarmerend verliesrood zou de gebruiker dus verder in die richting duwen, bijvoorbeeld tot het aanpassen van een strategie direct na één verliezende trade. Herhaald aanpassen op dezelfde data leidt tot overfitting (expertinterview, zie [interviewpt.md](./interviewpt.md)). Het gevolg van gelijke helderheid is dat de twee in grijstinten niet te onderscheiden zijn; daarom is punt 4 verplicht.

**3. Gereserveerd.** Groen en rood worden alleen gebruikt voor winst en verlies, en voor de richting van een koers (stijgende en dalende candles). Nooit voor "gelukt", "online" of "verwijderen".

**4. Nooit alleen kleur.** Winst en verlies worden altijd gedragen door het teken (`+` / `−`) en in tegels door een pijl (▲ / ▼). In grafieken zijn stijgende candles hol en dalende gevuld. Zo is de betekenis te lezen bij iedere vorm van kleurenblindheid, in grijstinten en in Windows-contrastthema's. Bovendien is de kleurconventie niet overal gelijk: op de beurzen van Shanghai en Shenzhen betekent rood juist een stijging en groen een daling (Bloomberg, 2018). Ook voor gebruikers die die conventie gewend zijn, is het teken leidend.

**5. Geen feest.** Een winstgevende backtest krijgt geen animatie, confetti of extra felle kleur. Een winstgevend resultaat is informatie, geen beloning (zie ook 4.4).

**Verlies en fout.** Verlies (`#C2410C`, vermiljoen) is een normale uitkomst van een strategie. Een fout (`#B42323`, diep rood) betekent dat het systeem of een invoer faalde. Bij rood-groenkleurenblindheid liggen deze twee dicht bij elkaar (zie 8.3), daarom verschillen ze ook in vorm: verlies is alleen een getal met een minteken; een fout heeft altijd een icoon, een rand en een zin die zegt wat er moet gebeuren.

**Waarschuwingen: geel als vlak, niet als tekst.** Een waarschuwing (bijvoorbeeld bij een order onder de minimale ordergrootte) vraagt om aandacht, maar is geen fout en geen verlies. Waarschuwingen krijgen geel `#FACC15`, de kleur die in veiligheidssignalering voor waarschuwing staat (ISO, 2011). Om de kleur te kiezen zijn 120.000 willekeurige kleuren getoetst op hun afstand tot alle andere betekenis- en stapkleuren, bij normaal zicht en de drie vormen van kleurenblindheid. Kleuren die als tekst bruikbaar zijn (4,5:1), kwamen daarbij niet verder dan ΔE 13 van de foutkleur (warme tinten, donker olijfgroen) of lagen in het paars van Kraken. Fel geel werkt wel, maar alleen als vlak:

- Geel verschilt van iedere andere kleur in het palet minstens ΔE 23,8, bij normaal zicht, bij alle drie vormen van kleurenblindheid en in grijstinten. Door zijn grote helderheid is het de enige betekeniskleur die ook zonder kleurwaarneming opvalt.
- Geel op wit haalt maar 1,53:1 en is dus nooit tekstkleur. Een waarschuwing is een omkaderd vlak met een lichtgele achtergrond (`#FFF8D6`), een gele balk links, een waarschuwingsdriehoek in geel met een inktkleurig uitroepteken en rand, en een kop en zin in inkt (13,7:1 op de lichtgele achtergrond, 9,5:1 op geel). De vorm (driehoek, kader) en de tekst dragen de betekenis; het geel versterkt die (WCAG 1.4.1 en 1.4.11).

### 7.6 Kleuren van de werkstappen: herkenning en oriëntatie

De vier stappen van de strategiewerkplaats hebben ieder een eigen kleur: 01 Build indigo, 02 Preview teal, 03 Backtest amber, 04 Review & refine roze. Die kleuren blijven.

**Waarom vier kleuren.** Gebruikers verbinden een kleur met een stap. Wie eenmaal weet dat Backtest amber is, vindt de Backtest-stap terug zonder het label te lezen, ook na scrollen of als de stap alleen als tag of tint verschijnt. Dat helpt vooral beginnende en nieuwe gebruikers, die de werkplaats nog leren kennen en het meest baat hebben bij een vast herkenningspunt per stap. Onderzoek naar kleurcodering in beeldschermen ondersteunt dit: kleur is vooral effectief bij zoeken en terugvinden, als de gebruiker weet welke kleur bij het doel hoort (Christ, 1975).

**Toetsing.** Een stapkleur mag niet verward worden met een kleur die al iets betekent (principe 2), ook niet bij kleurenblindheid (principe 7). Gemeten als kleinste kleurverschil (ΔE) tot de betekeniskleuren, bij normaal zicht en de drie vormen van kleurenblindheid:

| Stap               | Kleur     | Dichtstbijzijnde betekeniskleur | Kleinste ΔE | Contrast op pagina |
| ------------------ | --------- | ------------------------------- | ----------- | ------------------ |
| 01 Build           | `#5D5FEF` | Accent (identiek)               | 0,0         | 4,47               |
| 02 Preview         | `#267E7A` | Winst (tritanopie)              | 3,7         | 4,47               |
| 03 Backtest        | `#A57329` | Verlies (deuteranopie)          | 9,7         | 3,83               |
| 04 Review & refine | `#E85DAF` | Winst (deuteranopie)            | 19,0        | 2,94               |

Om te bepalen of er een geschiktere set van vier kleuren bestaat, zijn 60.000 willekeurige kleuren getoetst op vier eisen: bruikbaar als tekst (minstens 4,5:1 op de pagina), verzadigd genoeg om als kleur herkend te worden, buiten de paarse kleurtoon van Kraken (250–295°), en bij normaal zicht en bij alle drie vormen van kleurenblindheid minstens ΔE 25 van alle betekeniskleuren. Uit de kandidaten die overbleven zijn 150.000 sets van vier getoetst op het kleinste onderlinge verschil.

- Met alle vier eisen bleven 270 kandidaten over, allemaal magenta en violet (kleurtoon 295–310°). De beste set van vier verschilt onderling maar ΔE 9 à 11: niet van elkaar te onderscheiden.
- Als de afstand tot de betekeniskleuren alleen bij normaal zicht hoeft te gelden, is de beste set onderling wel goed te onderscheiden (minstens ΔE 35). Maar dan valt bij deuteranopie een van de vier samen met het verliesrood (ΔE 6,3), en bij tritanopie een met het accent (ΔE 7,7) en een andere met het verliesrood (ΔE 7,1). De set bestaat bovendien uit felblauw, olijfgroen, violet en framboos: kleuren zonder samenhang met het merk.

Er bestaat dus geen set van vier stapkleuren die tegelijk onderling verschilt, buiten de betekeniskleuren blijft en bij kleurenblindheid werkt. Een andere set zou de overlappen niet oplossen, maar wel de herkenning kosten die gebruikers al hebben opgebouwd. De huidige vier kleuren blijven daarom, en de overlappen worden opgelost door vorm en plaats.

**Regels voor de stapkleuren:**

- **Altijd met nummer en naam.** De stapkleur verschijnt nooit zonder "02 Preview" of het stapnummer. Bij kleurenblindheid vallen sommige stapkleuren samen (zie 8.3); het nummer houdt de oriëntatie overeind. Dat sluit aan bij de richtlijn van het W3C voor processen in meerdere stappen: toon de stap ook in tekst en maak de voortgang zichtbaar in een stappenoverzicht (W3C, z.d.-d).
- **Alleen in de stappenbalk, staptags en de kop van een stap.** Een stapkleur verschijnt nooit in een getal, een knop, een melding of een grafiek. Daardoor komen stapkleuren en betekeniskleuren nooit in dezelfde rol voor.
- **Zachte tinten voor vlakken, de volle kleur alleen voor kleine markeringen** (stapnummer, tag, dunne lijn).
- **Tekst in de donkere variant.** Tekst in een stapkleur gebruikt de tekstvariant uit 7.7, zodat ook teal, amber en roze 4,5:1 halen.
- **De huidige stap wordt ook door vorm aangegeven**: een gevuld bolletje en een vet label, met `aria-current="step"`. Andere stappen tonen hun kleur als rand van een open bolletje. Zo blijft zichtbaar welke stap actief is, ook voor Build, waarvan de kleur gelijk is aan het accent (principe 5).
- **Paper Trading en Automated Trading krijgen geen eigen stapkleur** maar gebruiken marineblauw. Ze zijn geen stap in het bouwen van een strategie, maar de uitkomst ervan.

**Bekende overlappen, opgelost door vorm:**

- *Build en accent.* Build heeft dezelfde indigo als het accent. In de stappenbalk wordt de actieve stap aangegeven door het gevulde bolletje en het vette label, niet door de kleur alleen.
- *Amber en verliesrood.* Bij deuteranopie liggen Backtest-amber en het verliesrood dicht bij elkaar (ΔE 9,7). De stapkleur verschijnt nooit in een getal, en verlies verschijnt nooit zonder minteken.
- *Amber en waarschuwingsgeel.* Backtest-amber en waarschuwingsgeel verschillen bij iedere vorm van kleurenblindheid minstens ΔE 31. Een waarschuwing is bovendien altijd een omkaderd vlak met een driehoek en een zin.
- *Teal en winstgroen.* Preview-teal en winstgroen liggen dicht bij elkaar. De stapkleur verschijnt nooit in een getal, en winst verschijnt nooit zonder plusteken.
- *Roze en winstgroen.* Bij deuteranopie liggen roze en winstgroen dichter bij elkaar (ΔE 19,0). Ook hier scheidt de rol: roze verschijnt alleen als stapmarkering.

### 7.7 Contrastcontrole van de huidige kleuren

WCAG 2.1 vraagt 4,5:1 voor normale tekst en 3:1 voor grote tekst en voor niet-tekstuele elementen zoals iconen, invoervelden en grafieklijnen (W3C, 2018). De huidige tokens, gemeten tegen de paginaachtergrond `#F4F6FD`:

| Token                 | Huidig                | Contrast op pagina | Tekst OK?          | Voorstel                                          | Contrast op pagina |
| --------------------- | --------------------- | ------------------ | ------------------ | ------------------------------------------------- | ------------------ |
| Inkt (marineblauw)    | `#20283F`             | 13,5               | Ja                 | (ongewijzigd)                                     | 13,5               |
| Grijze tekst          | `#6F7890`             | 4,08               | **Nee**            | `#626B82`                                         | 4,93               |
| Gedempt grijs         | `#929AAF`             | 2,61               | **Nee**            | Niet voor tekst; gebruik `#626B82`                | 4,93               |
| Subtiel grijs         | `#AAB1C2`             | 1,99               | **Nee**            | Alleen voor uitgeschakelde elementen en decoratie | –                  |
| Accent (indigo)       | `#5D5FEF`             | 4,47               | Net niet           | Tekst in `#4C4EE0`                                | 5,60               |
| Winst                 | `#159B70`             | 3,27               | **Nee**            | Nieuwe kleur `#12876F`, tekst `#0D7A65`           | 4,88               |
| Verlies               | `#D94F60`             | 3,71               | **Nee**            | Nieuwe kleur `#C2410C`                            | 4,80               |
| Fout                  | `#B42323`             | 6,07               | Ja                 | (ongewijzigd)                                     | 6,07               |
| Amber (Backtest)      | `#A9792E` / `#A57329` | 3,56 / 3,83        | **Nee**            | Eén waarde `#A57329`, tekst in `#8C631D`          | 4,96               |
| Waarschuwing          | `#A9792E` / `#A66A13` | 3,56 / 4,14        | **Nee**            | Nieuwe kleur `#FACC15`, alleen als vlak; tekst in inkt | 9,54 (inkt op geel) |
| Teal (Preview)        | `#438D91` / `#267E7A` | 3,56 / 4,47        | **Nee**            | Eén waarde `#267E7A`, tekst in `#22746F`          | 5,12               |
| Roze (Review)         | `#E85DAF`             | 2,94               | **Nee**            | Tekst in `#B83A82`                                | 4,90               |
| Rand van invoervelden | `#DDE2F0`             | 1,30 op wit        | **Nee** (moet 3:1) | `#858EA4`                                         | 3,04               |

Ook tekst op de eigen zachte tint is gecontroleerd en haalt overal minstens 4,5:1: accent op `#F0F0FF` 5,36, teal op `#EAF4F3` 4,94, amber op `#F8F1E6` 4,78, roze op `#FDE8F2` 4,54, fout op `#FDECEC` 5,74, verlies op `#FDECEC` 4,53, inkt op de lichtgele waarschuwingsachtergrond `#FFF8D6` 13,68.

Het principe is **één kleurtoon, twee sterktes**: de helderdere waarde blijft voor vlakken, grafieklijnen, iconen en tags (waar 3:1 genoeg is), en een donkerdere variant met dezelfde kleurtoon wordt gebruikt zodra de kleur tekst is.

De controle laat ook dubbele tokens zien: `--sf-muted`, `--sf-border`, teal en amber hebben ieder twee verschillende waarden in verschillende stylesheets. Ieder token hoort één waarde te hebben.

### 7.8 Verhoudingen

Een typisch StratForge-scherm is ongeveer:

- **85–90 % neutraal**: paginaachtergrond, witte kaarten, marineblauwe en grijze tekst;
- **5–10 % betekeniskleur**: winst, verlies, waarschuwing, fout, stapmarkeringen;
- **hooguit ongeveer 5 % accent**: de ene primaire handeling en de huidige plek.

Dit zijn ontwerprichtlijnen die volgen uit principe 2 en 5: als een scherm duidelijk kleuriger is, wordt kleur voor decoratie gebruikt.

### 7.9 Grafieken

- **Candles** gebruiken de winstkleur `#12876F` (`--sf-gain`) voor stijgend en de verlieskleur `#C2410C` (`--sf-loss`) voor dalend. Dat geldt voor alle grafieken: de preview in de strategy workspace, paper trading, automated trading en de grafiek op de homepage. Daarnaast verschillen ze in vorm: stijgende candles hol (alleen een rand), dalende candles gevuld. Zijn beide candles gevuld, dan zijn ze alleen op kleur te onderscheiden. Dat mag niet (principe 6, WCAG 1.4.1), en bij rood-groenkleurenblindheid vallen ze dan samen. Lightweight Charts ondersteunt dit door bij stijgende candles alleen de rand- en lontkleur te zetten en de vulling transparant te maken. De grafieken lezen de kleuren uit de tokens (`helpers/pnlColors.js`), zodat het kleurenblindpalet (`data-pnl-colors="cvd"`) ook voor de grafieken geldt.
- **Het groen en rood dat eerder in de grafieken stond, `#16a34a` en `#dc2626`, is te licht.** `#16a34a` haalt 3,30:1 op wit en 3,05:1 op de pagina (`#F4F6FD`): genoeg voor een candlerand (3:1), niet voor tekst (4,5:1). `#dc2626` haalt 4,83:1 op wit maar 4,47:1 op de pagina. Beide waarden stonden ook los van de tokens, waardoor het kleurenblindpalet (8.5) de grafieken niet bereikte.
- **Winst en verlies in grafieken met tekst.** Ook `#12876F` haalt als tekst op wit net geen 4,5:1 (4,45:1). Alles in een grafiek waar tekst bij hoort (markers met "Long", "Buy", labels van prijslijnen, de legenda) gebruikt daarom `#0D7A65` (`--sf-gain-text`, 5,26:1 op wit, 4,88:1 op de pagina). De verlieskleur `#C2410C` haalt 5,18:1 op wit en 4,80:1 op de pagina en wordt voor vlak en tekst gebruikt.
- **Strategielijnen** (equity curve, indicatoren) gebruiken marineblauw en het accent. Of er winst of verlies is, blijkt uit de stand van de lijn ten opzichte van een gestippelde lijn op het startkapitaal, niet uit de kleur.
- **Meerdere lijnen in één grafiek** verschillen ook in lijnstijl (doorgetrokken, gestreept, gestippeld) en krijgen een label aan het einde van de lijn, zodat ze niet alleen op kleur te onderscheiden zijn (WCAG 1.4.1).
- **Koop- en verkoopsignalen** gebruiken vorm (driehoek omhoog / driehoek omlaag) plus een label, volgens principe 6.
- **Rasterlijnen** gebruiken `#E9ECF5`. Rasterlijnen zijn niet nodig om de grafiek te begrijpen en vallen daarom niet onder de 3:1-eis; de aslabels wel (in `#626B82`) (W3C, z.d.-a).

## 8. Toegankelijkheid voor mensen met een visuele beperking

### 8.1 Om wie het gaat

| Beperking                        | Wat er anders is                                                                          | Hoe vaak                                                                                                                  | Gevolg voor StratForge                                                                       |
| -------------------------------- | ----------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| Deuteranomalie / deuteranopie    | Groen wordt minder of niet waargenomen; rood, oranje, geel en groen lijken op elkaar      | Ongeveer 6 % van de mannen van Noord-Europese afkomst (Birch, 2012)                                                       | Winst, verlies en fout lopen in elkaar over                                                  |
| Protanomalie / protanopie        | Rood wordt minder of niet waargenomen en lijkt donkerder                                  | Ongeveer 2 % van de mannen van Noord-Europese afkomst (Birch, 2012)                                                       | Idem                                                                                         |
| Tritanopie                       | Blauw en geel worden verward                                                              | Minder dan 1 op 10.000 mensen, mannen en vrouwen gelijk (MedlinePlus, z.d.-b)                                             | Accent en winstgroen liggen dichter bij elkaar (ΔE 24,5)                                     |
| Achromatopsie                    | Geen kleur, alleen helderheid                                                             | Ongeveer 1 op 30.000 mensen (MedlinePlus, z.d.-a)                                                                         | Alleen helderheid en vorm dragen betekenis                                                   |
| Verminderde contrastgevoeligheid | Contrastverschillen moeten groter zijn om gezien te worden                                | Neemt af vanaf ongeveer 40 tot 50 jaar (Owsley et al., 1983) en bij slechtziendheid (Rubin & Legge, 1989)                 | Grijze tekst, lichte randen en lichte vlakken vallen weg                                     |
| Slechtziendheid                  | Tekst moet groter, of wordt met vergroting gelezen                                        | Wereldwijd minstens 2,2 miljard mensen met een visuele beperking; komt vaker voor naarmate mensen ouder worden (WHO, 2019) | Inzoomen en een grotere standaardletter moeten werken                                        |
| Troebele oogmedia (zoals staar)  | Strooilicht in het oog; een groot licht vlak verblindt                                    | Komt vaker voor met de leeftijd (WHO, 2019)                                                                               | Donker thema als optie (Legge et al., 1985)                                                  |
| Astigmatisme                     | Het oog breekt licht niet in alle richtingen gelijk, waardoor beelden minder scherp zijn | Ongeveer 40 % van de volwassenen (Hashemi et al., 2018)                                                                   | Lichte basis: een kleinere pupil geeft een scherper netvliesbeeld (Piepenbrock et al., 2014) |

Rood-groenkleurenblindheid komt in totaal bij ongeveer 8 % van de mannen van Noord-Europese afkomst voor, en bij ongeveer 0,4 % van de vrouwen (Birch, 2012). Cryptobezitters in Nederland zijn vooral mannen (AFM, 2022). Van iedere twaalf mannelijke gebruikers kan er dus gemiddeld één de huidige kleuren voor winst en verlies nauwelijks uit elkaar houden.

### 8.2 Methode van toetsing

Iedere kleur in het palet is op twee manieren getoetst:

1. **Contrast** volgens WCAG 2.1: 4,5:1 voor normale tekst, 3:1 voor grote tekst en niet-tekstuele elementen (zie 7.7).
2. **Onderscheidbaarheid bij kleurenblindheid.** Ieder kleurpaar dat iets anders betekent, is omgerekend naar hoe het eruitziet bij protanopie, deuteranopie en tritanopie (volledige sterkte, volgens het model van Machado, Oliveira en Fernandes, 2009) en bij achromatopsie (alleen relatieve luminantie). Daarna is het kleurverschil gemeten als ΔE (CIE76) in de CIELAB-kleurruimte. Bij normaal zicht liggen de paren in dit palet rond de 60 tot 120. Voor dit document geldt een verschil onder de 20 als "valt samen". Die grens is een eigen werkgrens, geen norm: ze is bewust ruim gekozen, omdat de kleuren hier op kleine elementen staan, zoals een getal in een tabel.

### 8.3 Resultaten

| Kleurpaar                              | Betekenis              | Normaal | Protanopie | Deuteranopie | Tritanopie | Alleen helderheid | Oordeel                                                       |
| -------------------------------------- | ---------------------- | ------- | ---------- | ------------ | ---------- | ----------------- | ------------------------------------------------------------- |
| `#159B70` / `#D94F60` (huidig)         | Winst / verlies        | 99,6    | **17,5**   | **16,0**     | 117,4      | **3,7**           | Valt samen bij de meest voorkomende vormen: vervangen         |
| `#12876F` / `#C2410C` (nieuw)          | Winst / verlies        | 99,2    | 40,2       | 54,9         | 116,3      | **4,2**           | Duidelijk beter; in grijstinten alleen via teken en pijl      |
| `#1F6FB5` / `#B45309` (optie, zie 8.5) | Winst / verlies        | 103,5   | 92,5       | 102,4        | 104,9      | **1,2**           | Het best onderscheidbaar bij alle vormen van kleurenblindheid |
| `#C2410C` / `#B42323`                  | Verlies / fout         | 18,7    | 22,8       | **15,0**     | **8,2**    | **6,4**           | Valt samen: verschil door vorm                                |
| `#C2410C` / `#FACC15`                  | Verlies / waarschuwing | 67,3    | 61,1       | 42,5         | 56,5       | 37,7              | Goed bij iedere vorm, ook in grijstinten                      |
| `#B42323` / `#FACC15`                  | Fout / waarschuwing    | 83,2    | 82,2       | 55,7         | 64,4       | 44,1              | Goed bij iedere vorm, ook in grijstinten                      |
| `#C2410C` / `#A57329`                  | Verlies / Backtest     | 38,1    | **11,0**   | **10,1**     | 43,2       | **6,3**           | Valt samen bij rood-groen: nooit in dezelfde rol (7.6)        |
| `#5D5FEF` / `#12876F`                  | Accent (indigo) / winst | 109,4   | 82,0       | 78,2         | 24,5       | **2,3**           | Goed, behalve in grijstinten: teken en pijl                   |
| `#12876F` / `#267E7A`                  | Winst / Preview        | 14,0    | **11,1**   | **9,6**      | **5,0**    | **2,3**           | Valt samen: nooit in dezelfde rol (7.6)                       |
| `#5D5FEF` / `#267E7A`                  | Build / Preview        | 95,5    | 71,2       | 68,8         | 21,0       | **0,0**           | Goed, behalve in grijstinten: nummer en naam                  |
| `#267E7A` / `#E85DAF`                  | Preview / Review       | 89,9    | 27,0       | **17,2**     | 100,9      | **12,0**          | Zwak bij deuteranopie: nummer en naam                         |
| `#5D5FEF` / `#20283F`                  | Accent (indigo) / inkt (marineblauw) | 75,2    | 66,5       | 67,5         | 41,1       | 31,5              | Goed bij iedere vorm                                          |

Wat hieruit volgt:

- **Kleur alleen kan het nooit dragen.** Ook met de beste keuze vallen bij rood-groenkleurenblindheid verlies en fout dicht bij elkaar, en in grijstinten zijn bijna alle betekeniskleuren even helder; alleen het waarschuwingsgeel valt door zijn helderheid op. Iedere betekenis heeft daarom een tweede drager: een teken, pijl, icoon, nummer, label of vorm (principe 6).
- **Kleur kan het wel makkelijker maken.** Het nieuwe winst- en verliespaar verdubbelt tot verdrievoudigt het verschil voor de grootste groep kleurenblinde gebruikers.
- **Het accent en de inkt zijn robuust.** Het indigo accent (`#5D5FEF`) en de marineblauwe inkt (`#20283F`) blijven bij iedere vorm van kleurenblindheid van elkaar te onderscheiden.
- **De stapkleuren leunen op nummer en naam.** Voor de meeste gebruikers zijn de vier stapkleuren een snel herkenningspunt; voor kleurenblinde gebruikers vallen sommige samen, en dan dragen het stapnummer en de naam de oriëntatie (7.6).

### 8.4 Regels

**Kleur en vorm**

1. **Iedere betekenis heeft twee dragers** (WCAG 1.4.1). Winst/verlies: teken en pijl. Status: icoon en woord. Stap: nummer en naam, en voor de huidige stap een gevuld bolletje. Grafieklijnen: lijnstijl en label. Geselecteerd item: rand of vinkje, niet alleen een gekleurde achtergrond. Fouten in formulieren: icoon, rode rand en een zin, niet alleen een rode rand.
2. **Links zijn onderstreept**, niet alleen gekleurd (WCAG 1.4.1).
3. **Grafieken zijn te lezen zonder kleur**: holle en gevulde candles, driehoeken voor signalen, gestreepte en gestippelde lijnen, labels aan de lijnen.

**Kleurcombinaties die vermeden worden**

4. **Nooit gekleurde tekst op een verzadigde kleur.** Roze op indigo haalt bijvoorbeeld maar 1,52:1. Verzadigd rood en blauw naast elkaar geven bovendien chromostereopsis: doordat de lens van het oog rood en blauw licht verschillend breekt, lijken ze op een verschillende diepte te liggen (Thompson et al., 1993). Op een gekleurd vlak staat alleen wit of inkt.
5. **Geen rood en groen als enige verschil**, bijvoorbeeld twee knoppen "Kopen" en "Verkopen" die alleen in kleur verschillen. Het label is leidend (WCAG 1.4.1).
6. **Tekst op een zachte tint gebruikt de donkere tekstvariant** van die kleur (zie 7.7), zodat 4,5:1 gehaald wordt.
7. **Geen tekst op een afbeelding of over een grafiek** zonder een egale achtergrond eronder; het contrast is anders niet te garanderen (WCAG 1.4.3).
8. **Placeholdertekst is geen label.** Ieder invoerveld heeft een zichtbaar label erboven (WCAG 3.3.2).

**Contrast**

9. **Tekst minimaal 4,5:1 (WCAG 1.4.3), lopende tekst bij voorkeur 7:1 (WCAG 1.4.6)**: inkt haalt 13,5:1, dus lange teksten staan in inkt (zie 7.3).
10. **Randen van invoervelden, checkboxen en schakelaars minimaal 3:1** (WCAG 1.4.11). Die eis bestaat omdat iemand die de grens van een invoerveld niet ziet, het veld niet als veld herkent (W3C, z.d.-a). De huidige rand `#DDE2F0` haalt 1,3:1. Invoervelden krijgen `#858EA4` (3,04:1); decoratieve randen van kaarten vallen niet onder deze eis.
11. **Een zichtbare focusring** op ieder bedienbaar element (WCAG 2.4.7): 2 px indigo met 2 px witte ruimte tussen ring en element.
12. **Uitgeschakelde elementen** vallen niet onder de contrasteisen (WCAG 1.4.3), maar krijgen wel een uitleg waarom de knop niet beschikbaar is.

**Grootte en inzoomen**

13. **Minimaal 12 px, in `rem`**, zodat de lettergrootte-instelling van de browser werkt (zie 6.5).
14. **Inzoomen tot 200 % zonder verlies van inhoud** (WCAG 1.4.4), en bij een breedte van 320 CSS-pixels (400 % zoom) geen horizontaal scrollen, behalve in tabellen en grafieken (WCAG 1.4.10).
15. **Ruimere tekstafstand mag niets breken** (WCAG 1.4.12): als een gebruiker regelhoogte of letterafstand vergroot, mogen knoppen en labels niet afgekapt worden. Geen vaste hoogtes op elementen met tekst.
16. **Klikdoelen minimaal 24 × 24 px** (WCAG 2.5.8). Grotere doelen helpen ook slechtziende gebruikers, die het doel dan beter zien (W3C, z.d.-c).

**Systeeminstellingen volgen**

17. **`prefers-contrast: more`**: alle grijze tekst wordt inkt, randen worden `#626B82`, zachte tinten achter tekst worden wit.
18. **`forced-colors: active`** (Windows-contrastthema's): de browser vervangt alle kleuren door die van het thema. Alles wat alleen met een achtergrondkleur werkt (een geselecteerde tab, een actieve stap) verdwijnt dan. Daarom krijgen die elementen ook een rand of onderstreping. De grafieken van Lightweight Charts worden op een canvas getekend en houden hun eigen kleuren; daar zorgen de vormregels (regel 3) voor leesbaarheid.
19. **`prefers-color-scheme: dark`**: een donker thema voor gebruikers met troebele oogmedia (zie 7.2 en 8.5).
20. **`prefers-reduced-motion: reduce`**: animaties, zoals die van de scroll story op de homepage, worden vervangen door een statische weergave. Bewegende interfaces kunnen bij mensen met vestibulaire aandoeningen duizeligheid en misselijkheid veroorzaken (W3C, z.d.-b).

### 8.5 Instellingen voor de gebruiker

Niet iedere beperking is met één palet op te lossen. Daarom krijgt de gebruiker in Account → Weergave twee keuzes.

**Kleuren voor winst en verlies**

| Optie                   | Winst                       | Verlies   | Voor wie                                           |
| ----------------------- | --------------------------- | --------- | -------------------------------------------------- |
| Standaard               | `#12876F` (tekst `#0D7A65`) | `#C2410C` | Iedereen; al beter voor rood-groenkleurenblindheid |
| Kleurenblindvriendelijk | `#1F6FB5`                   | `#B45309` | Gebruikers met protanopie of deuteranopie          |

Blauw en oranje blijven bij iedere vorm van kleurenblindheid ver uit elkaar (ΔE boven de 90, zie 8.3), en beide halen als tekst 4,5:1 (4,86 en 4,65 op de paginaachtergrond). Het blauw ligt dichter bij het accent; dat is acceptabel omdat het accent nooit als getal verschijnt en winst nooit zonder plusteken. Deze optie is niet de standaard, omdat groen/rood in westerse markten de conventie is (zie 7.5).

**Thema**

| Optie               | Omschrijving                                                                                                                                        |
| ------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| Systeem (standaard) | Volgt `prefers-color-scheme` en `prefers-contrast` van het besturingssysteem                                                                        |
| Licht               | Het palet uit hoofdstuk 7                                                                                                                           |
| Donker              | Marineblauwe vlakken (`#20283F` en donkerder), tekst in `#E9ECF5`, winst- en verlieskleuren opnieuw getoetst op 4,5:1 tegen de donkere achtergrond |
| Hoog contrast       | Alle tekst in inkt, randen van 3:1 of meer op alle kaarten, geen zachte tinten achter tekst                                                         |

Het donkere thema volgt dezelfde principes (één accent, ingetogen winst en verlies, geen neon).

### 8.6 Testen

Voor iedere nieuwe pagina of component:

1. **Contrast meten** met de contrastcontrole in Chrome DevTools of met axe DevTools.
2. **Kleurenblindheid simuleren** in Chrome DevTools: Rendering → Emulate vision deficiencies (protanopia, deuteranopia, tritanopia, achromatopsia, blurred vision). Controleer of winst/verlies, statussen en stappen nog te lezen zijn.
3. **Grijstinten-test**: zet het scherm in grijstinten en kijk of iedere betekenis nog te vinden is.
4. **Inzoomen tot 200 % en 400 %**, en de standaardlettergrootte van de browser op "Zeer groot" zetten.
5. **Windows-contrastthema** aanzetten en controleren of geselecteerde en actieve elementen zichtbaar blijven.
6. **Met het toetsenbord** door de pagina gaan en op iedere stap de focusring zoeken.
7. **Testen met echte gebruikers**: neem in de volgende gebruikerstest minstens één deelnemer met een kleurenzienstoornis of verminderd zicht op.

## 9. Overzicht van tokens

```css
:root {
  --sf-font: "Manrope", sans-serif;
  --sf-font-mono: ui-monospace, "Cascadia Mono", Consolas, monospace;

  --sf-text-display: 3.5rem;
  --sf-text-h1: 2rem;
  --sf-text-h2: 1.5rem;
  --sf-text-h3: 1.125rem;
  --sf-text-metric: 1.5rem;
  --sf-text-body-lg: 1rem;
  --sf-text-body: 0.875rem;
  --sf-text-table: 0.8125rem;
  --sf-text-label: 0.75rem;

  --sf-ink: #20283F;
  --sf-body: #626B82;
  --sf-subtle: #AAB1C2;

  --sf-page: #F4F6FD;
  --sf-surface: #FFFFFF;
  --sf-surface-soft: #F7F8FC;
  --sf-surface-muted: #F0F2F9;
  --sf-border: #DDE2F0;
  --sf-border-soft: #E9ECF5;
  --sf-border-input: #858EA4;

  --sf-accent: #5D5FEF;
  --sf-accent-text: #4C4EE0;
  --sf-accent-hover: #4D4FD8;
  --sf-accent-soft: #F0F0FF;
  --sf-focus-ring: 0 0 0 2px #FFFFFF, 0 0 0 4px #5D5FEF;

  --sf-gain: #12876F;
  --sf-gain-text: #0D7A65;
  --sf-loss: #C2410C;
  --sf-loss-text: #C2410C;
  --sf-error: #B42323;
  --sf-error-soft: #FDECEC;
  --sf-warning: #FACC15;
  --sf-warning-soft: #FFF8D6;

  --sf-step-build: #5D5FEF;
  --sf-step-build-text: #4C4EE0;
  --sf-step-build-soft: #F0F0FF;
  --sf-step-preview: #267E7A;
  --sf-step-preview-text: #22746F;
  --sf-step-preview-soft: #EAF4F3;
  --sf-step-backtest: #A57329;
  --sf-step-backtest-text: #8C631D;
  --sf-step-backtest-soft: #F8F1E6;
  --sf-step-review: #E85DAF;
  --sf-step-review-text: #B83A82;
  --sf-step-review-soft: #FDE8F2;
}

:root[data-pnl-colors="cvd"] {
  --sf-gain: #1F6FB5;
  --sf-gain-text: #1F6FB5;
  --sf-loss: #B45309;
  --sf-loss-text: #B45309;
}

@media (prefers-contrast: more) {
  :root {
    --sf-body: #20283F;
    --sf-border: #626B82;
    --sf-border-input: #626B82;
  }
}
```

## 10. Bronnen

### Onderzoek

- Arditi, A., & Cho, J. (2007). Letter case and text legibility in normal and low vision. *Vision Research, 47*(19), 2499–2505. https://pmc.ncbi.nlm.nih.gov/articles/PMC2016788/
- Bazley, W. J., Cronqvist, H., & Mormann, M. (2021). Visual finance: The pervasive effects of red on investor behavior. *Management Science, 67*(9), 5616–5641. https://doi.org/10.1287/mnsc.2020.3747
- Bernard, J.-B., Kumar, G., Junge, J., & Chung, S. T. L. (2013). The effect of letter-stroke boldness on reading speed in central and peripheral vision. *Vision Research, 84*. https://doi.org/10.1016/j.visres.2013.03.005
- Birch, J. (2012). Worldwide prevalence of red-green color deficiency. *Journal of the Optical Society of America A, 29*(3), 313–320.
- Christ, R. E. (1975). Review and analysis of color coding research for visual displays. *Human Factors, 17*(6), 542–570. https://doi.org/10.1177/001872087501700602
- Dyson, M. C., & Kipping, G. J. (1998). The effects of line length and method of movement on patterns of reading from screen. *Visible Language, 32*(2), 150–181. https://journals.uc.edu/index.php/vl/article/view/5671
- Hashemi, H., Fotouhi, A., Yekta, A., Pakzad, R., Ostadimoghaddam, H., & Khabazkhoob, M. (2018). Global and regional estimates of prevalence of refractive errors: Systematic review and meta-analysis. *Journal of Current Ophthalmology, 30*(1), 3–22. https://pubmed.ncbi.nlm.nih.gov/29564404/
- Kahneman, D., & Tversky, A. (1979). Prospect theory: An analysis of decision under risk. *Econometrica, 47*(2), 263–291.
- Legge, G. E., & Bigelow, C. A. (2011). Does print size matter for reading? A review of findings from vision science and typography. *Journal of Vision, 11*(5), 8. https://pmc.ncbi.nlm.nih.gov/articles/PMC3428264/
- Legge, G. E., Rubin, G. S., & Luebker, A. (1987). Psychophysics of reading. V. The role of contrast in normal vision. *Vision Research, 27*(7), 1165–1177.
- Legge, G. E., Rubin, G. S., Pelli, D. G., & Schleske, M. M. (1985). Psychophysics of reading. II. Low vision. *Vision Research, 25*(2), 253–266.
- Machado, G. M., Oliveira, M. M., & Fernandes, L. A. F. (2009). A physiologically-based model for simulation of color vision deficiency. *IEEE Transactions on Visualization and Computer Graphics, 15*(6), 1291–1298.
- Owsley, C., Sekuler, R., & Siemsen, D. (1983). Contrast sensitivity throughout adulthood. *Vision Research, 23*(7), 689–699. https://doi.org/10.1016/0042-6989(83)90210-9
- Pelli, D. G., Robson, J. G., & Wilkins, A. J. (1988). The design of a new letter chart for measuring contrast sensitivity. *Clinical Vision Sciences, 2*(3), 187–199.
- Piepenbrock, C., Mayr, S., Mund, I., & Buchner, A. (2013). Positive display polarity is advantageous for both younger and older adults. *Ergonomics, 56*(7), 1116–1124.
- Piepenbrock, C., Mayr, S., & Buchner, A. (2014). Smaller pupil size and better proofreading performance with positive than with negative polarity displays. *Ergonomics, 57*(11). https://doi.org/10.1080/00140139.2014.948496
- Rubin, G. S., & Legge, G. E. (1989). Psychophysics of reading. VI. The role of contrast in low vision. *Vision Research, 29*(1), 79–91.
- Thompson, P., May, K., & Stone, R. (1993). Chromostereopsis: A multicomponent depth effect? *Displays, 14*(4), 227–234. https://www-users.york.ac.uk/~pt2/ThompsonMayStone1993.pdf
- Whittaker, S. G., & Lovie-Kitchin, J. (1993). Visual requirements for reading. *Optometry and Vision Science, 70*(1), 54–65. https://doi.org/10.1097/00006324-199301000-00010

### Richtlijnen en specificaties

- British Dyslexia Association. (2023). *Dyslexia style guide 2023*. https://www.bdadyslexia.org.uk/advice/employers/creating-a-dyslexia-friendly-workplace/dyslexia-friendly-style-guide
- Bringhurst, R. (2012). *The elements of typographic style* (4e druk). Hartley & Marks.
- ISO. (2011). *ISO 3864-1:2011. Graphical symbols — Safety colours and safety signs — Part 1: Design principles for safety signs and safety markings*. International Organization for Standardization.
- Okabe, M., & Ito, K. (2008). *Color universal design (CUD): How to make figures and presentations that are friendly to colorblind people*. https://jfly.uni-koeln.de/color/
- W3C. (2018). *Web Content Accessibility Guidelines (WCAG) 2.1*: 1.4.1 Use of Color, 1.4.3 Contrast (Minimum), 1.4.4 Resize Text, 1.4.6 Contrast (Enhanced), 1.4.8 Visual Presentation, 1.4.10 Reflow, 1.4.11 Non-text Contrast, 1.4.12 Text Spacing, 2.4.7 Focus Visible, 3.3.2 Labels or Instructions. https://www.w3.org/TR/WCAG21/
- W3C. (2023). *Web Content Accessibility Guidelines (WCAG) 2.2*: 2.5.8 Target Size (Minimum). https://www.w3.org/TR/WCAG22/
- W3C. (2024). *CSS Values and Units Module Level 3*: Absolute lengths (referentiepixel). https://www.w3.org/TR/css-values-3/#absolute-lengths
- W3C. (z.d.-a). *Understanding Success Criterion 1.4.11: Non-text Contrast*. https://www.w3.org/WAI/WCAG21/Understanding/non-text-contrast.html
- W3C. (z.d.-b). *Understanding Success Criterion 2.3.3: Animation from Interactions*. https://www.w3.org/WAI/WCAG21/Understanding/animation-from-interactions.html
- W3C. (z.d.-c). *Understanding Success Criterion 2.5.5: Target Size*. https://www.w3.org/WAI/WCAG21/Understanding/target-size.html
- W3C. (z.d.-d). *Multi-page forms* (WAI Forms Tutorial). https://www.w3.org/WAI/tutorials/forms/multi-page/

### Overige bronnen

- AFM. (2022). *Consumentenmonitor voorjaar 2022: crypto*. https://www.afm.nl/~/profmedia/files/publicaties/consumentenmonitor/2022/cm-voorjaar-2022-crypto.pdf
- Anthropic. (2026). *Claude* (Opus 5.5) [Groot taalmodel]. Gesprek in Claude Code (VS Code-extensie) over de merkidentiteit en wireframes van StratForge, 15 december 2026, sessie-ID cf60a7cd-b86a-43fc-992a-55157e8dcaff. (brand-identity.txt)[sources/brand-identity.txt]
- Bloomberg. (2018, 30 mei). The oddest things about China's $7.4 trillion stock market. Via *Business Standard*. https://www.business-standard.com/amp/article/international/the-oddest-things-about-china-s-7-4-trillion-stock-market-118053101561_1.html
- Braille Institute. (2025). *Atkinson Hyperlegible Next*. https://fonts.adobe.com/fonts/atkinson-hyperlegible-next
- CNBC. (2021, 31 maart). Robinhood gets rid of confetti feature amid scrutiny over gamification. https://www.cnbc.com/2021/03/31/robinhood-gets-rid-of-confetti-feature-amid-scrutiny-over-gamification.html
- Expertinterview haalbaarheid paper trading, 18 november. Zie [interviewpt.md](./interviewpt.md).
- Kraken. (z.d.). *Kraken rebranding: Do you like it?* https://blog.kraken.com/news/kraken-rebranding-do-you-like-it
- MedlinePlus. (z.d.-a). *Achromatopsia*. https://medlineplus.gov/genetics/condition/achromatopsia/
- MedlinePlus. (z.d.-b). *Color vision deficiency*. https://medlineplus.gov/genetics/condition/color-vision-deficiency/
- Minto, E. (2018). *Pixels vs. ems: Users DO change font size*. https://medium.com/@vamptvo/pixels-vs-ems-users-do-change-font-size-5cfb20831773
- Sharanda, M. (2018). *Manrope* [Lettertype]. The Manrope Project Authors. https://github.com/googlefonts/manrope
- World Health Organization. (2019). *World report on vision*. https://www.who.int/publications/i/item/9789241516570

### Eigen metingen

- Contrastverhoudingen: WCAG-formule voor relatieve luminantie, gemeten tegen `#F4F6FD` en `#FFFFFF`.
- Weber-contrast van randen: (L₁ − L₂) / L₂, met de relatieve luminantie uit WCAG.
- Kleurverschil bij kleurenblindheid: simulatie volgens Machado et al. (2009), ΔE CIE76 in CIELAB (D65).
- Zoektocht naar stapkleuren (7.6): 60.000 willekeurige sRGB-kleuren, gefilterd op contrast (4,5–7,5:1 op `#F4F6FD`), verzadiging (HSL ≥ 0,35), kleurtoon buiten 250–295° en ΔE ≥ 25 tot winst, verlies, waarschuwing (`#FACC15`), fout, accent (indigo `#5D5FEF`) en inkt (marineblauw `#20283F`); daarna 150.000 willekeurige sets van vier, gerangschikt op het kleinste onderlinge ΔE bij normaal zicht, protanopie, deuteranopie en tritanopie.
- Zoektocht naar een waarschuwingskleur (7.5): 120.000 willekeurige sRGB-kleuren met minstens 4,5:1 op `#F4F6FD`, verzadiging ≥ 0,35 en kleurtoon buiten 250–295°, gerangschikt op het kleinste ΔE tot winst, verlies, fout, accent (indigo `#5D5FEF`), inkt (marineblauw `#20283F`) en de vier stapkleuren bij normaal zicht en de drie vormen van kleurenblindheid; daarna is fel geel als vlak apart getoetst, ook in grijstinten.
- Lettertype-eigenschappen: gelezen uit de fontbestanden met fontTools (Manrope, Inter en Atkinson Hyperlegible Next van Google Fonts; Arial, Consolas en Cascadia Mono uit Windows 11), variabele fonts op gewicht 400; breedte als gemiddelde advance width van a–z en 0–9.
- Lettergrootte in graden: x-hoogte (em) × lettergrootte (px) × 0,0213° per CSS-pixel.
