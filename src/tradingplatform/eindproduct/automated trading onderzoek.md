# Haalbaarheid van het integreren van Automated Trading binnen StratForge

**Onderzoeksdocument – StratForge**  
**Onderzoek laatste update:** 14 december 2026  
**Onderzoeksgebied:** Onderzoeksvragen, architectuur, realisatie en testaanpak van Automated Trading

> **Leeswijzer:** Dit document is opgesteld na de afronding van het Paper Trading-onderzoek en de realisatie van Paper Trading binnen StratForge. Hoofdstuk 6 beschrijft het onderzoek naar wet- en regelgeving, de voorwaarden van Kraken, de beveiliging, de order lifecycle, de risicobeheersing en de testaanpak. Hoofdstuk 7 en 8 beschrijven de architectuur zoals die is gerealiseerd. Hoofdstuk 9 geeft per requirement aan of die is gerealiseerd, en hoofdstuk 10 per fase wat is uitgevoerd. De praktijktest met echte orders (fase 6) loopt sinds 13 december 2026; het aanbieden aan andere gebruikers (fase 7) is niet uitgevoerd.

---

## 1. Inleiding

StratForge is een cryptocurrency backtestingplatform waarmee gebruikers tradingstrategieën kunnen configureren, backtesten en met Paper Trading kunnen testen op actuele marktdata. Bij Paper Trading wordt een opgeslagen strategie bij iedere candle close uitgevoerd op live Kraken-marktdata. Orders worden intern gesimuleerd met virtueel kapitaal, op basis van bid/ask-prijzen, trading fees en slippage.

De volgende en laatste stap is **Automated Trading**. Hierbij wordt dezelfde strategie automatisch uitgevoerd, maar worden de orders daadwerkelijk via de exchange geplaatst met het echte saldo van de gebruiker.

In het Paper Trading-onderzoek is Paper Trading beschreven als *een logische technische tussenstap naar eventueel automatisch handelen met echt geld*. De belangrijkste onderdelen van een handelssysteem, zoals realtime marktdata, strategie-uitvoering, het voorkomen van dubbele orders en persistente portfolio-opslag, zijn daarmee al gerealiseerd en getest. Dit onderzoek richt zich op wat er nog ontbreekt om van gesimuleerde naar echte orders te gaan.

## 2. Probleemstelling

Met Paper Trading kunnen gebruikers zien hoe een strategie zich gedraagt op actuele marktdata, maar de resultaten blijven een simulatie. Gebruikers die vertrouwen hebben gekregen in hun strategie, moeten de signalen op dit moment zelf handmatig uitvoeren op een exchange. Dit kost tijd, is foutgevoelig en sluit niet aan bij strategieën op lagere timeframes, waarbij ieder uur of iedere minuut een signaal kan ontstaan.

Automated Trading verschilt op een aantal belangrijke punten van Paper Trading:

- **Er is echt geld betrokken.** Een fout in de strategie-uitvoering, een dubbele order of een verkeerde ordergrootte leidt direct tot financieel verlies voor de gebruiker.
- **De exchange bepaalt de uitkomst.** Bij Paper Trading wordt een order altijd direct en volledig uitgevoerd. Bij echte orders kan een order worden geweigerd, gedeeltelijk worden uitgevoerd of later worden uitgevoerd tegen een andere prijs.
- **Er zijn gegevens van de gebruiker nodig.** Om namens een gebruiker orders te plaatsen, zijn API-sleutels of een andere vorm van toegang tot het exchange-account nodig. Deze moeten veilig worden opgeslagen.
- **Er gelden wettelijke en contractuele voorwaarden.** Het automatisch uitvoeren van orders voor gebruikers kan onder regelgeving vallen en is afhankelijk van de voorwaarden van de exchange.

Daarom moet worden onderzocht welke onderdelen van de huidige applicatie kunnen worden hergebruikt, welke onderdelen nog moeten worden gebouwd en welke vragen nog moeten worden beantwoord voordat echte orders verantwoord kunnen worden toegestaan.

## 3. Onderzoeksdoel

Het doel van dit onderzoek is om vast te stellen wat er nog nodig is om Automated Trading verantwoord te integreren binnen StratForge, en hoe dit kan worden gerealiseerd met de bestaande componenten.

Het onderzoek moet leiden tot:

1. Een overzicht van de onderdelen die al aanwezig zijn en kunnen worden hergebruikt.
2. Een overzicht van wat er nog moet worden onderzocht, inclusief de juridische, beveiligings- en exchange-gerelateerde vragen.
3. Een voorstel voor de architectuur en de benodigde uitbreidingen van de backend, de database en de frontend.
4. Een voorlopige requirements list voor Automated Trading.
5. Een gefaseerde implementatieaanpak waarbij de risico's voor gebruikers zo klein mogelijk blijven.

## 4. Onderzoeksvraag

**Hoofdvraag**

Hoe kan Automated Trading verantwoord worden geïntegreerd binnen StratForge, zodat gebruikers hun bestaande en met Paper Trading geteste strategieën automatisch kunnen laten uitvoeren met echte orders, met zoveel mogelijk hergebruik van de bestaande componenten?

**Deelvragen**

1. Welke onderdelen van de huidige Paper Trading-implementatie kunnen worden hergebruikt voor Automated Trading?
2. Aan welke wettelijke en contractuele voorwaarden moet StratForge voldoen om namens gebruikers orders te plaatsen?
3. Hoe kan StratForge veilig toegang krijgen tot het exchange-account van een gebruiker?
4. Welke Kraken API-functionaliteit is nodig voor het plaatsen, volgen en annuleren van orders, en welke beperkingen gelden daarbij?
5. Hoe moet de order lifecycle (geplaatst, gedeeltelijk uitgevoerd, uitgevoerd, geannuleerd, geweigerd) worden verwerkt en vastgelegd?
6. Welke risicomaatregelen zijn nodig om gebruikers te beschermen tegen fouten en grote verliezen?
7. Hoe kan Automated Trading worden getest zonder onnodig financieel risico?

## 5. Onderzoeksafbakening

Het onderzoek richt zich op het automatisch uitvoeren van de bestaande strategy principles (mean reversion, trend following, pairs trading en rule-based) via **Kraken**. Kraken is in het Paper Trading-onderzoek gekozen vanwege de API-functionaliteit, de WebSocket-ondersteuning en het API Partner Program (Kraken, z.d.-e). De marktdata-integratie met Kraken is inmiddels gerealiseerd. Andere exchanges vallen buiten dit onderzoek.

Het onderzoek gaat uit van **market orders**, net als bij Paper Trading. Limit orders, geavanceerde ordertypes en strategieën die op basis van het orderboek handelen vallen buiten de eerste versie.

Het onderzoek gaat ervan uit dat een gebruiker alleen een strategie automatisch laat uitvoeren die eerst met Paper Trading is getest. Het onderzoek richt zich niet op het verbeteren van de strategieën zelf of op het geven van beleggingsadvies.

## 6. Onderzoek

Een groot deel van de technische basis was al aanwezig (zie hoofdstuk 7). De onderzochte punten liggen vooral bij de juridische randvoorwaarden, de toegang tot het account van de gebruiker, de verwerking van echte orders, de risicobeheersing en de testaanpak. Voor ieder punt is aangegeven waarom het nodig is en met welke methode het is onderzocht.

### 6.1 Wet- en regelgeving

Het automatisch plaatsen van orders voor gebruikers kan worden gezien als het uitvoeren van orders namens klanten of als vermogensbeheer. Binnen de Europese Unie vallen cryptodiensten onder de Markets in Crypto-Assets Regulation (EUR-Lex, 2023). In Nederland houdt de AFM hier toezicht op.

Onderzochte vragen:

- Of StratForge met Automated Trading een vergunningplichtige cryptodienst aanbiedt, en onder welke voorwaarden dit niet het geval is. Bijvoorbeeld wanneer de gebruiker zelf de strategie samenstelt en zelf de opdracht geeft.
- Welke informatie, waarschuwingen en toestemming van de gebruiker nodig zijn.
- Of het API Partner Program van Kraken hierin een rol speelt, bijvoorbeeld doordat Kraken als vergunninghoudende partij optreedt.

**Methode:** Literature Study (Europese regelgeving voor cryptoactiva (MiCA), ESMA-publicaties en de documentatie van Kraken).

*Dit is een verkenning door een student en geen juridisch advies. Een Expert Interview met een jurist en contact met Kraken zijn in deze fase bewust niet uitgevoerd (6.1.5). De conclusies berusten daarom alleen op de literatuur.*

#### 6.1.1 Relevante cryptoactivadiensten

MiCA somt tien cryptoactivadiensten op (EUR-Lex, 2023, art. 3 lid 1 punt 16). Vier daarvan liggen dicht bij Automated Trading:

| Dienst | Omschrijving in MiCA (samengevat) | Artikel |
| ------ | --------------------------------- | ------- |
| Uitvoeren van orders voor rekening van cliënten | Namens cliënten overeenkomsten sluiten om cryptoactiva te kopen of te verkopen | art. 3 lid 1 punt 21 |
| Ontvangen en doorgeven van orders (RTO) | Een order van een persoon ontvangen om cryptoactiva te kopen of te verkopen, en die order doorgeven aan een derde voor uitvoering | art. 3 lid 1 punt 23 |
| Advies over cryptoactiva | Gepersonaliseerde aanbevelingen aan een cliënt over transacties of het gebruik van cryptoactivadiensten | art. 3 lid 1 punt 24 |
| Portefeuillebeheer | Portefeuilles beheren op basis van een mandaat dat per cliënt op discretionaire basis is gegeven | art. 3 lid 1 punt 25 |

Wie een van deze diensten in de Unie verleent, moet een vergunning als cryptoactivadienstverlener (CASP) hebben, of een instelling zijn die al een andere financiële vergunning heeft, zoals een bank of beleggingsonderneming (EUR-Lex, 2023, art. 59 lid 1).

MiCA kent geen aparte definitie van *auto trading* of *copy trading*. Volgens ESMA moet daarom per geval worden bepaald welke cryptoactivadienst(en) worden verleend. Daarbij gelden de eerdere ESMA-richtsnoeren voor copy trading onder MiFID II "mutatis mutandis" ook voor MiCA, omdat portefeuillebeheer en advies in beide regelingen vrijwel gelijk zijn gedefinieerd (ESMA, 2025).

#### 6.1.2 Kwalificatie van Automated Trading in StratForge

ESMA (2023) maakt in de richtsnoeren voor copy trading het volgende onderscheid:

- **Automatische uitvoering zonder actie van de cliënt** is in de regel **portefeuillebeheer**. Een firma die orders uitvoert of doorgeeft op basis van signalen die de cliënt heeft gekozen, "without further intervention from the client", heeft volgens ESMA een vergunning voor portefeuillebeheer nodig (ESMA, 2023, p. 8). Een knop zoals *auto-follow* geldt daarbij al als mandaat.
- Ook als de cliënt een transactie binnen een termijn nog kan **wijzigen of weigeren**, en de order daarna vanzelf wordt uitgevoerd, blijft het portefeuillebeheer. Hetzelfde geldt wanneer de cliënt alleen limieten zoals een stop-loss kan instellen (ESMA, 2023, p. 9).
- Als de cliënt **iedere transactie vooraf zelf bevestigt**, is er geen portefeuillebeheer. Er kan dan nog wel sprake zijn van advies (bij gepersonaliseerde aanbevelingen) en van RTO of het uitvoeren van orders (ESMA, 2023, p. 8).
- Wanneer twee partijen samenwerken, kan iedere partij een andere dienst verlenen. De partij die de signalen levert en automatisch doorgeeft, verleent portefeuillebeheer of advies met RTO. De partij die uitvoert, verleent het uitvoeren van orders (ESMA, 2023, p. 9).

In de gerealiseerde architectuur (8.2 en 8.3) voert de worker van StratForge bij iedere candle close de strategie uit en plaatst hij zonder tussenkomst van de gebruiker een order op diens Kraken-account. Toegepast op de richtsnoeren levert dat het volgende beeld op:

| Scenario | Waarschijnlijke kwalificatie | Vergunning nodig? |
| -------- | ---------------------------- | ----------------- |
| A. De gebruiker kiest een door StratForge ontworpen strategy principle (mean reversion, trend following, pairs trading) en de worker plaatst de orders automatisch | Portefeuillebeheer: de signalen komen van een strategie van StratForge en worden zonder actie van de gebruiker uitgevoerd. Dit lijkt sterk op het geval uit ESMA (2023, p. 8). | Ja, zeer waarschijnlijk |
| B. De gebruiker stelt een rule-based strategie volledig zelf samen en de worker plaatst de orders automatisch | Grijs gebied. De beslisregels komen van de gebruiker, dus StratForge heeft minder discretie. Toch ontvangt StratForge de opdracht (de regels) en geeft het automatisch orders door aan Kraken. Dit kan als RTO worden gezien. | Waarschijnlijk, te bevestigen door een expert |
| C. StratForge toont alleen signalen; de gebruiker bevestigt iedere order, waarna StratForge deze naar Kraken stuurt | Geen portefeuillebeheer. Het doorsturen van de bevestigde order blijft mogelijk RTO. | Mogelijk, te bevestigen door een expert |
| D. StratForge toont alleen signalen; de gebruiker plaatst de order zelf bij Kraken | StratForge verstuurt geen orders. Wel moet worden voorkomen dat de signalen als gepersonaliseerd advies worden gezien. | Waarschijnlijk niet |
| E. De ontwikkelaar handelt met StratForge alleen op het eigen account. | Er is geen cliënt, dus geen dienst voor rekening van cliënten. | Nee |

Het voorbeeld uit de vraag, *de gebruiker stelt zelf de strategie samen en geeft zelf de opdracht*, valt dus alleen buiten de vergunningplicht als de gebruiker ook echt zelf de opdracht geeft (scenario C of D). Zodra StratForge de orders automatisch plaatst (scenario A en B), is de kans groot dat er een vergunningplichtige dienst wordt verleend. Bij scenario C hangt het af van de vraag of het technisch doorgeven van een door de gebruiker bevestigde order als RTO geldt.

#### 6.1.3 Informatie, waarschuwingen en toestemming

Als StratForge een cryptoactivadienstverlener is, gelden onder meer:

- **Eerlijk en in het belang van de cliënt handelen** (EUR-Lex, 2023, art. 66 lid 1).
- **Informatie die correct, duidelijk en niet misleidend is**, ook in marketing. De voordelen van een cryptoactivum mogen niet worden overdreven (EUR-Lex, 2023, art. 66 lid 2). Voor StratForge betekent dit dat resultaten uit backtests en Paper Trading niet mogen worden gepresenteerd als verwachting voor live trading.
- **Waarschuwen voor de risico's** van transacties in cryptoactiva. Bij portefeuillebeheer en advies hoort daar ook een link naar de whitepaper van het betreffende cryptoactivum bij (EUR-Lex, 2023, art. 66 lid 3).
- **Geschiktheidstoets** bij portefeuillebeheer en advies: vóór de dienst wordt beoordeeld of deze past bij de kennis en ervaring van de gebruiker, diens beleggingsdoelen en risicobereidheid, en diens financiële situatie, inclusief het vermogen om verliezen te dragen (EUR-Lex, 2023, art. 81 lid 1).
- **Een expliciet mandaat.** Bij automatische uitvoering geldt de handeling waarmee de gebruiker de automatische uitvoering aanzet, zoals een *auto-follow*-knop, als mandaat (ESMA, 2023, p. 8). Voor StratForge is dat de bevestiging bij het starten van een live sessie.

Ook als StratForge geen vergunning nodig blijkt te hebben, zijn deze punten een goede ondergrens voor zorgvuldige productontwikkeling. Ze zijn daarom als requirements opgenomen (ATN-06, ATN-09 en ATN-10): een duidelijke risicowaarschuwing, een expliciete bevestiging die met tijdstempel wordt vastgelegd, en geen misleidende presentatie van eerdere resultaten. Een geschiktheidstoets is alleen nodig als StratForge portefeuillebeheer of advies verleent.

#### 6.1.4 Rol van het Kraken Broker Program

Kraken heeft in de EU twee CASP-vergunningen van de Central Bank of Ireland, die naar alle EER-landen zijn gepaspoort. Payward Europe Solutions Limited is volgens Kraken bevoegd voor onder meer "orderuitvoering, ontvangst/verzending van orders [...] en portfoliobeheer van crypto-assets" (Kraken, 2026d).

Het Kraken Broker Program (voorheen API Partner Program) is volgens Kraken "speciaal gebouwd voor tradingterminals, geautomatiseerde trading en portfoliobeheerplatformen". Partners krijgen toegang tot de API's en liquiditeit van Kraken en ontvangen een commissie op de handel van hun gebruikers (Kraken, z.d.-e). De openbare pagina zegt echter niet dat de vergunning van Kraken ook de dienst van de partner dekt. Een MiCA-vergunning hoort bij de partij die de dienst verleent (EUR-Lex, 2023, art. 59 lid 1). De vergunning van Kraken dekt daardoor de diensten die Kraken zelf aan de gebruiker verleent, zoals bewaring en uitvoering, maar niet vanzelf het automatisch genereren en doorgeven van orders door StratForge.

Het Broker Program lost de vergunningsvraag dus niet vanzelf op. Het kan wel op twee manieren een rol spelen:

1. Het programma bevestigt dat Kraken externe platformen voor geautomatiseerde trading toestaat en ondersteunt. Dat beantwoordt een deel van vraag 6.2.
2. Mogelijk kan Kraken, of een andere vergunninghouder, de gereguleerde dienst zelf verlenen, met StratForge alleen als leverancier van de technologie. Of en onder welke voorwaarden Kraken zo'n constructie aanbiedt, staat niet in de openbare informatie en moet via het contactformulier van het programma worden nagevraagd.

#### 6.1.5 Conclusie en openstaande punten

- Automatisch handelen voor andere gebruikers via de worker van StratForge (scenario A en B) is naar verwachting een vergunningplichtige cryptoactivadienst, waarschijnlijk portefeuillebeheer en anders RTO. Een MiCA-vergunning is voor een studentenproject niet haalbaar.
- Buiten de vergunningplicht blijven vermoedelijk alleen het gebruik voor het eigen account van de ontwikkelaar (scenario E) en een variant waarin StratForge alleen signalen toont en de gebruiker de orders zelf plaatst (scenario D).
- Het Broker Program van Kraken neemt de vergunningsplicht niet over, maar kan een route zijn als Kraken de gereguleerde dienst wil verlenen.

**Bewust niet uitgevoerd in deze fase:** een Expert Interview met een jurist of compliance-expert en contact met Kraken over het Broker Program. Ook de voorwaarden van Kraken vragen voor een applicatie voor andere gebruikers voorafgaande schriftelijke toestemming (6.2). Daarom richt StratForge zich voorlopig alleen op scenario E: Automated Trading op het eigen account van de ontwikkelaar, eerst als Proof of Concept zonder echte orders en daarna als praktijktest met kleine echte orders. Zolang de vergunningsvraag niet is beantwoord, wordt Automated Trading niet aan andere gebruikers aangeboden.

Pas als StratForge Automated Trading later wel aan andere gebruikers wil aanbieden, zijn deze stappen nodig:

- een **Expert Interview** met een jurist of compliance-expert over scenario B en C. De kernvraag is of het automatisch doorgeven van orders op basis van regels die de gebruiker zelf heeft opgesteld, RTO of portefeuillebeheer is;
- **contact met Kraken** over het Broker Program: schriftelijke toestemming voor de applicatie, wie verantwoordelijk is voor de gereguleerde dienst, en of een constructie met Kraken als vergunninghouder mogelijk is;
- eventueel een **vraag aan de AFM** over de kwalificatie.

**Betekenis voor StratForge:** de Proof of Concept (fase 3 en 4) en de praktijktest met echte orders op het eigen account van de ontwikkelaar (fase 6) kunnen zonder vergunning worden uitgevoerd. Fase 7 (aanbieden aan andere gebruikers) valt buiten deze fase. Die fase is alleen mogelijk met een vergunning, via een vergunninghoudende partner, of in een vorm waarin de gebruiker zelf iedere order plaatst.

### 6.2 Exchange-voorwaarden en accountmogelijkheden

In het Paper Trading-onderzoek is vastgesteld dat publieke marktdata voldoende was, omdat er geen echte orders werden verstuurd. Voor Automated Trading is een account van de gebruiker nodig.

Onderzochte vragen:

- Of de API-voorwaarden van Kraken het toestaan dat een externe applicatie met de API-sleutels van een gebruiker handelt, of dat hiervoor deelname aan het API Partner Program nodig is.
- Of en hoe gebruikers via een koppeling (bijvoorbeeld OAuth) toegang kunnen geven in plaats van via een zelf aangemaakte API-sleutel.
- Of **margin trading** voor Nederlandse gebruikers beschikbaar is. Mean reversion-, trend following- en pairs trading-strategieën kunnen een short positie innemen. Op de spotmarkt is dat zonder margin niet mogelijk. Rule-based strategieën werken al met alleen long posities en exits, en zijn daardoor direct geschikt voor de spotmarkt.
- Welke handelsparen geschikt zijn. Paper Trading gebruikt BTC/USD, ETH/USD en SOL/USD, terwijl Nederlandse gebruikers meestal in euro's handelen.
- De minimale ordergroottes, het aantal decimalen per handelspaar, de fee-structuur per handelsvolume en de rate limits voor het plaatsen van orders.

**Methode:** Available Product Analysis (officiële Kraken-documentatie en voorwaarden, geraadpleegd op 8 december 2026). Contact met Kraken is in deze fase niet gezocht (6.1.5).

#### 6.2.1 Voorwaarden voor externe applicaties

De voorwaarden van Kraken voor de EER bevatten in de paragraaf over intellectueel eigendom een lijst met beperkingen. Gebruikers mogen geen "bots, robots, parsers, spiders, scripts, programs, routines, or any other forms of automation" gebruiken "to engage in any activity on Our Content", en mogen geen "third party applications that interact with Our Content without our prior written consent" ontwikkelen (Kraken, 2026a, art. 11). *Our Content* omvat daarbij ook de diensten en het platform van Kraken.

Tegelijk biedt Kraken een openbare API aan en legt het in de eigen documentatie uit hoe een API-sleutel voor een derde partij wordt ingesteld: zo'n sleutel "zou zeker de toestemmingen Orders wijzigen en Orders annuleren/sluiten vereisen", maar "vrijwel zeker geen toestemming voor Geld opnemen" (Kraken, 2026b). Gebruik van de API met een eigen sleutel valt daarmee binnen de bedoeling van Kraken. Voor een applicatie die voor andere gebruikers met hun sleutels handelt, vragen de voorwaarden echter voorafgaande schriftelijke toestemming. Het Broker Program (Kraken, z.d.-e) is de voor de hand liggende weg om die toestemming te krijgen.

Daarnaast behandelt Kraken alle activiteit met de inloggegevens van een gebruiker als geautoriseerd, "even if your Security Credentials are being used by an unauthorised third party" (Kraken, 2026a, art. 12). Een gelekte sleutel komt dus voor rekening van de gebruiker. Dat maakt het beheer van de sleutels (6.3.6) extra belangrijk.

**OAuth:** in de geraadpleegde documentatie is geen OAuth-koppeling voor de Spot API gevonden. Voor gebruik op het eigen account is dit niet nodig; de ontwikkelaar maakt zelf een API-sleutel aan.

#### 6.2.2 Margin trading en short posities

**Hoe short gaan werkt.** Bij Kraken gaat een short positie via **spot margin**, niet via futures. Kraken Pro "leent de asset uit de liquiditeitspool en verkoopt die tegen de actuele marktprijs". De positie wordt gesloten door de munt terug te kopen en aan de pool terug te geven. Er is geen einddatum en er zijn geen gedwongen rollovers (Kraken, z.d.-w). Als onderpand telt het saldo op het account, in meer dan 48 crypto-assets (Kraken, z.d.-w). Kraken gebruikt cross margin: "Je volledige Kraken-tegoed kan op het spel staan als je positie wordt geliquideerd" (Kraken, z.d.-x).

**Beschikbaarheid.** Margin trading is "beschikbaar voor de meeste geverifieerde klanten". Uitgesloten zijn onder meer de Verenigde Staten, het Verenigd Koninkrijk, Canada en Australië; Nederland staat niet bij de uitzonderingen (Kraken, 2026e). Er is geen minimumvermogen of kwalificatiedrempel (Kraken, z.d.-w). Omdat "beschikbaarheid varieert per locatie" (Kraken, z.d.-f), is in de accountinstellingen te zien of margin op een account aanstaat.

**Regulering.** In de EER valt margin trading onder deel K van de voorwaarden, de *Margin Trading Services Terms*. De dienst wordt aangeboden door Payward Trading Ltd (PTL) en is niet gereguleerd: "THESE SERVICES ARE NOT REGULATED ACTIVITIES IN THE EEA". Klanten hebben daardoor niet dezelfde bescherming als bij gereguleerde diensten (Kraken, 2026a). De titel van de pagina over short selling noemt regulering door de CFTC; dat geldt voor de Amerikaanse dienst (Kraken Derivatives US), niet voor de EER (Kraken, z.d.-w).

**Handelsparen.** De publieke `AssetPairs`-endpoint geeft per paar de toegestane leverage, het niveau van de margin call en van de liquidatie, en de maximale positie (Kraken, z.d.-i). Opgevraagd op 11 december 2026:

| Paar | `leverage_sell` | `margin_call` | `margin_stop` (liquidatie) | `short_position_limit` |
| ---- | --------------- | ------------- | -------------------------- | ---------------------- |
| BTC/EUR (`XBTEUR`) | 2 tot en met 10 | 80% | 40% | 100 BTC |
| ETH/EUR (`ETHEUR`) | 2 tot en met 10 | 80% | 40% | 2.300 ETH |
| SOL/EUR (`SOLEUR`) | 2 tot en met 10 | 80% | 40% | 16.000 SOL |

De USD-paren hebben dezelfde leverage en niveaus. Alle drie de munten kunnen dus short, in euro's en in dollars. De laagste leverage is 2: een short wordt altijd met `leverage` 2 of hoger geplaatst. De minimale ordergroottes (`ordermin`, `costmin`) zijn gelijk aan die voor spot (6.2.3).

**Kosten.** Bovenop de gewone taker fee rekent Kraken bij margin een openingsfee en, zolang de positie openstaat, iedere 4 uur een rollover fee over het geleende bedrag (Kraken, z.d.-w; Kraken, z.d.-g):

| Munt | Openingsfee | Rollover per 4 uur |
| ---- | ----------- | ------------------ |
| BTC | 0,01% – 0,02% | 0,01% – 0,02% |
| ETH | 0,02% – 0,04% | 0,02% – 0,04% |
| SOL | 0,02% – 0,04% | 0,02% – 0,04% |

Een short van € 100 in ETH die drie dagen openstaat (18 periodes van 4 uur), kost bij 0,02% dus 0,02% + 18 × 0,02% = 0,38%, ofwel € 0,38, naast de taker fee bij openen en sluiten. Bij een strategie die posities dagen of weken vasthoudt, lopen deze kosten op. Het kostenmodel van backtest, Paper Trading en live trading rekent deze kosten mee, met het hoogste tarief per munt (`modules/execution/costs.py`). Anders zouden de resultaten van een strategie met short posities te gunstig zijn.

**Risico.** De margin level is "(equity / initial margin) * 100" (Kraken, z.d.-z). Onder de 80% volgt een margin call, en onder de 40% sluit Kraken de positie (liquidatie). Het verlies op een short is in theorie onbeperkt, omdat de koers onbeperkt kan stijgen (Kraken, z.d.-w). StratForge plaatst een short met `leverage` 2 en maakt de positie nooit groter dan het bedrag van de sessie. De blootstelling is dan gelijk aan die van een long positie (1×). De initial margin is de helft van de positiewaarde, dus de margin level begint op 200% en daalt met 2 procentpunt per procent koersstijging. De margin call volgt bij een koersstijging van ongeveer 60% en de liquidatie bij ongeveer 80%. Omdat Kraken het hele saldo als onderpand telt, ligt de werkelijke grens nog hoger. De verlieslimiet van de sessie (standaard 15%, 6.5.2) pauzeert de sessie lang daarvoor. Als de worker niet draait, is er geen bescherming; voor een short is de beschermende order uit 6.5.5 daarom belangrijker dan voor een long.

**API.** Een short is een `sell`-order met de parameter `leverage`. Een short wordt gesloten met een `buy`-order met `reduce_only`: die "will only reduce a currently open position, not increase it or open a new position" (Kraken, z.d.-a). Voor beide zijn dezelfde sleutelrechten nodig als voor spot (*Create & modify orders*). Een margin positie staat niet in het saldo, maar in `OpenPositions`, met het volume, de kosten, de marge en de rollover-voorwaarden (Kraken, z.d.-y). `TradeBalance` geeft de equity, de vrije marge (`mf`) en de margin level (`ml`) (Kraken, z.d.-z). Dit heeft gevolgen voor de bestaande onderdelen:

- **Risk Manager, controle 11 (saldo):** voor een short wordt de vrije marge (`mf`) gecontroleerd in plaats van het saldo van de munt.
- **Reconciliatie (6.4.4):** de short positie van een sessie wordt vergeleken met `OpenPositions` in plaats van met het saldo.
- **Noodstop niveau 2 (6.5.4):** een short wordt gesloten met een `buy`-order met `reduce_only`.
- **Omkering:** van long naar short zijn twee orders nodig: eerst een spot `sell` die de long sluit, daarna een margin `sell` die de short opent. De engine opent al pas een nieuwe positie als de sluitorder bekend is (fase 2).
- **Pairs trading:** het long been is een spot `buy`, het short been een margin `sell`. Beide benen moeten aan de minimale ordergrootte voldoen.
- **Kosten:** het kostenmodel krijgt de openingsfee en de rollover fee per munt, zodat backtest, Paper Trading en de schaduwsessie (6.6.2) dezelfde kosten tonen als live. Zolang een short openstaat, tellen de opgebouwde openings- en rollover fees mee in het ongerealiseerde resultaat en de equity; bij het sluiten worden ze geboekt.

**Keuze:** Automated Trading voert alle vier de strategy principles live uit, net als Paper Trading. Long posities gaan via de spotmarkt. Short posities gaan via spot margin met `leverage` 2 en een positie van hooguit het bedrag van de sessie (1×). Rule-based strategieën gebruiken alleen long posities en exits, en blijven op de spotmarkt. Omdat margin in de EER niet gereguleerd is en het hele saldo als onderpand dient, bevestigt de gebruiker bij het starten van een strategie met short posities apart dat de sessie margin gebruikt (AT-12). De eerste echte orders in de praktijktest zijn long; short posities volgen in dezelfde fase, nadat de long orders betrouwbaar werken (fase 6).

#### 6.2.3 Handelsparen, ordergroottes en kosten

De drie USD-paren die Paper Trading nu gebruikt, zijn beschikbaar, en alle drie de munten zijn ook in euro's verhandelbaar. De publieke `AssetPairs`-endpoint geeft per paar de minimale ordergrootte (`ordermin`, in de basisvaluta), de minimale orderwaarde (`costmin`, in de quotevaluta) en het aantal decimalen (Kraken, z.d.-i). Opgevraagd op 8 december 2026:

| Paar | `ordermin` | `costmin` | Decimalen volume / prijs | Status |
| ---- | ---------- | --------- | ------------------------ | ------ |
| BTC/EUR (`XBTEUR`) | 0,00006 BTC | € 0,45 | 8 / 1 | online |
| ETH/EUR (`ETHEUR`) | 0,002 ETH | € 0,45 | 8 / 2 | online |
| SOL/EUR (`SOLEUR`) | 0,05 SOL | € 0,45 | 8 / 2 | online |
| BTC/USD (`XBTUSD`) | 0,00006 BTC | $ 0,50 | 8 / 1 | online |
| ETH/USD (`ETHUSD`) | 0,002 ETH | $ 0,50 | 8 / 2 | online |
| SOL/USD (`SOLUSD`) | 0,05 SOL | $ 0,50 | 8 / 2 | online |

Tussen USD en EUR verschilt alleen de minimale orderwaarde (`costmin`): $ 0,50 tegenover € 0,45. De minimale ordergrootte in de munt zelf en het aantal decimalen zijn gelijk.

Deze waarden kunnen veranderen. De Risk Manager haalt ze daarom bij het opstarten op via `AssetPairs`, in plaats van ze vast in de code te zetten. Een order onder `ordermin` of `costmin` wordt vooraf geweigerd (stap 5 in 8.3). Het volume wordt afgerond op `lot_decimals`.

**Gerealiseerd (8 december 2026):** in backtests en Paper Trading wordt deze regel al toegepast, zodat de resultaten overeenkomen met wat Kraken zou accepteren (`modules/execution/order_limits.py`):

- het volume van een order wordt naar beneden afgerond op `lot_decimals`;
- een openingsorder onder `ordermin` of `costmin` wordt niet geplaatst. De positie blijft dan leeg tot het volgende signaal. De gebruiker krijgt hiervan een melding die kan worden weggeklikt: bij een backtest boven de resultaten, met het aantal overgeslagen orders (metric `skipped_orders_below_minimum`); bij Paper Trading boven de sessie, met per order het paar, het volume en het minimum. In Paper Trading wordt elke overgeslagen order ook vastgelegd in het sessielogboek (`order_skipped`);
- een Paper Trading-sessie waarvan de ordergrootte (startkapitaal × positieallocatie, bij pairs trading de helft per poot) onder het minimum ligt bij de laatste koers, wordt bij het starten geweigerd, met een melding om het kapitaal of de allocatie te verhogen;
- een paar dat niet in de tabel staat, krijgt de hoogste bekende minimale orderwaarde ($ 0,50).

Voor backtests en Paper Trading staan de waarden uit de tabel vast in de code. Voor live trading haalt de worker ze op via `AssetPairs` (`kraken/pairs.py`), omdat Kraken ze kan wijzigen. De Risk Manager gebruikt die actuele waarden (controle 11, 6.5.2).

**Kosten:** de fee bij Kraken Pro is niet vast. Hij hangt af van het spot-handelsvolume van de gebruiker over de afgelopen 30 dagen, gemeten in USD (Kraken, z.d.-g). De API noemt dit het "30-day rolling spot trading volume" (Kraken, z.d.-v): het volume wordt dus doorlopend over de laatste 30 dagen berekend, en het niveau kan ook weer dalen. De eerste niveaus voor crypto-spotparen (opgevraagd op 9 december 2026):

| Volume 30 dagen (USD) | Maker | Taker |
| --------------------- | ----- | ----- |
| $ 0 – 2.500 | 0,40% | 0,80% |
| $ 2.500+ | 0,30% | 0,60% |
| $ 10.000+ | 0,22% | 0,38% |
| $ 25.000+ | 0,20% | 0,35% |
| $ 50.000+ | 0,15% | 0,30% |
| $ 100.000+ | 0,12% | 0,25% |

De tabel loopt door tot 17 niveaus, met een taker fee van 0,05% vanaf $ 500 miljoen. Voor een aantal geselecteerde paren geldt op ieder niveau 0,02% korting. FX-paren en paren met een stablecoin hebben een eigen, lager tarief (Kraken, z.d.-g).

Market orders zijn taker orders. **0,80% is daarmee het hoogste tarief**, dat geldt voor een nieuwe of weinig actieve gebruiker. Een gebruiker die meer handelt, betaalt minder: vanaf $ 10.000 per 30 dagen al minder dan de helft (0,38%). Het verschil is groot genoeg om te bepalen of een strategie live zinvol is (6.5.1).

**De werkelijke fee opvragen.** Kraken geeft per gebruiker het actuele tarief via het endpoint `TradeVolume`. Met de parameter `pair` geeft het per paar de huidige taker fee (`fee`), de maker fee (`fees_maker`), de volumegrens van het huidige niveau (`tiervolume`) en het volgende niveau (`nextfee`, `nextvolume`) (Kraken, z.d.-v). Hiervoor is het recht *Fondsen opvragen* nodig, dat de sleutel van StratForge al heeft (6.3.6). Gerealiseerd:

- Bij het starten van een live sessie vraagt de worker het tarief op via `TradeVolume` (RISK-18). Dat tarief wordt de taker fee in de instellingen-snapshot van de live sessie en van de schaduwsessie (6.6.2).
- De gebruiker ziet bij het starten het actuele tarief en de round-trip kosten. Het volume dat nodig is voor het volgende niveau wordt niet getoond.
- Gebruikers zonder gekoppelde sleutel (backtests en Paper Trading) vullen de fee zelf in bij de instellingen. De standaardwaarde is 0,80% (`DEFAULT_TAKER_FEE_PERCENT` in `modules/execution/costs.py`, en de standaardwaarde van de kolom `taker_fee`): zo zijn de resultaten nooit te optimistisch. Bij het invullen staat vermeld dat dit het hoogste tarief is, en dat de gebruiker het eigen tarief kan vinden bij Kraken. Een zelf ingevulde fee, ook 0%, blijft behouden.
- De werkelijke fee per uitvoering komt uit de feed `executions` (6.4.2). Het tarief kan tijdens een sessie veranderen als de gebruiker een volumegrens passeert. De vergelijking met de schaduwsessie (6.6.2) laat dat zien als fee-afwijking.

De schaduwsessie rekent met het werkelijke tarief, zodat de vergelijking met de live sessie eerlijk is. Een Paper Trading-sessie die aan een live sessie voorafgaat, rekent met de fee uit de instellingen van de gebruiker. Limit orders (maker) zijn goedkoper, maar zijn niet gerealiseerd (AT-13).

**USD of EUR:** het tarief hangt af van het handelsvolume over 30 dagen (gemeten in USD), niet van de valuta waarin wordt gehandeld. Op de feepagina is geen verschil tussen USD- en EUR-paren gevonden (Kraken, z.d.-g). Het verschil zit in het geld op het account. Een Nederlandse gebruiker stort meestal euro's, bijvoorbeeld via iDEAL of SEPA (Kraken, 2026c). Voor USD-paren moet die eerst dollars hebben. Dat kan via een SWIFT-overboeking in USD, die volgens Kraken niet in alle regio's beschikbaar is (Kraken, 2026c), of door euro's om te wisselen. Omwisselen is een trade op een FX-paar, met in het laagste niveau 0,20% fee (maker en taker) (Kraken, z.d.-g). Daarnaast loopt de gebruiker dan wisselkoersrisico. Voor Nederlandse gebruikers liggen EUR-paren daarom het meest voor de hand. StratForge biedt BTC, ETH en SOL in USD en in EUR aan, voor backtests, Paper Trading en live trading. Een live sessie gebruikt het paar van de strategie, en dus hetzelfde paar als de Paper Trading-sessie ervoor. Controle 11 controleert het saldo in de quotevaluta van dat paar (6.5.2).

#### 6.2.4 Rate limits

Iedere API-sleutel heeft een eigen teller. Een REST-verzoek verhoogt de teller met 1 (opvragen van ledger- en tradehistorie met 2), en de teller daalt weer met de tijd. Bij het laagste niveau (*Starter*) is het maximum 15 en daalt de teller met 0,33 per seconde; bij *Intermediate* en *Pro* is het maximum 20 (Kraken, z.d.-h). Bij overschrijding volgt de fout `EAPI:Rate limit exceeded` en wordt de sleutel enkele seconden geblokkeerd. Voor het plaatsen en annuleren van orders (`AddOrder`, `CancelOrder`) geldt een aparte limiet van de trading engine (Kraken, z.d.-h).

Een strategie die op candle close handelt, plaatst hooguit enkele orders per candle. Dat blijft ruim onder deze limieten. Omdat iedere gebruiker een eigen sleutel heeft, hinderen gebruikers elkaar niet. Wel moet de Reconciliation Service zuinig opvragen, bijvoorbeeld via de WebSocket-feed `executions` (Kraken, z.d.-d) in plaats van steeds opnieuw via REST (ATN-08).

#### 6.2.5 Conclusie

| Vraag | Uitkomst |
| ----- | -------- |
| Mag een externe applicatie met de sleutel van een gebruiker handelen? | Met een eigen sleutel voor eigen gebruik: ja. Een applicatie voor andere gebruikers vraagt schriftelijke toestemming van Kraken (Kraken, 2026a). |
| OAuth in plaats van een API-sleutel? | Niet gevonden; voor gebruik op het eigen account niet nodig. |
| Margin voor Nederlandse gebruikers? | Beschikbaar voor geverifieerde klanten; Nederland is niet uitgesloten. In de EER niet gereguleerd (PTL). Short op BTC, ETH en SOL in EUR en USD met leverage 2 tot en met 10; openingsfee en rollover fee per 4 uur van 0,01% tot 0,04%. StratForge gaat short via spot margin met leverage 2 en hooguit 1× blootstelling. |
| Handelsparen | BTC, ETH en SOL zijn beschikbaar in USD en EUR. Minimale orderwaarde $ 0,50 of € 0,45; verder geen verschil. EUR ligt voor Nederlandse gebruikers het meest voor de hand. |
| Kosten | Taker fee hangt af van het volume over 30 dagen: van 0,80% (hoogste tarief, onder $ 2.500) tot 0,05%. Het werkelijke tarief wordt opgevraagd via `TradeVolume` en meegenomen in de simulatie. |
| Rate limits | Geen knelpunt bij handelen op candle close. |

### 6.3 Beveiliging en toegang tot het account

Bij de start van dit onderzoek had StratForge geen inlogfunctionaliteit. De frontend zette bij het opstarten een vaste `user-id` (`1`) in de localStorage, en de backend las de gebruiker uit een header, een query-parameter of de request body (`user_id: int = Header(...)`). Voor Automated Trading was dit niet acceptabel: iedereen die een `user_id` meestuurt, zou dan orders kunnen plaatsen met het geld van een andere gebruiker. De authenticatie is daarom als eerste gerealiseerd (fase 1, 8.6).

**Methode:** Literature Study. Hiervoor zijn bronnen gebruikt (Mizrachi, 2026; Lukic, 2024; Solomon, 2026), aangevuld met de richtlijnen van OWASP en NIST. Deze aanvullende bronnen zijn gekozen omdat het onafhankelijke, breed gebruikte en actueel onderhouden standaarden zijn, en omdat de eerste drie bronnen van leveranciers van authenticatiesoftware komen.

#### 6.3.1 Keuze van de authenticatiemethode

Mizrachi (2026) beschrijft zes veelgebruikte methoden voor de authenticatie en autorisatie van API's. De onderstaande tabel geeft per methode de werking volgens de bron en de beoordeling voor StratForge.

| Methode | Werking en kenmerken volgens de bron | Geschikt voor het inloggen bij StratForge? |
| ------- | ------------------------------------ | ------------------------------------------ |
| Basic authentication | Gebruikersnaam en wachtwoord worden bij ieder verzoek base64-gecodeerd meegestuurd. Eenvoudig, maar gevoelig voor afluisteren en man-in-the-middle-aanvallen (Mizrachi, 2026). | Nee. Het wachtwoord wordt bij ieder verzoek verstuurd en kan niet verlopen of worden ingetrokken zonder het wachtwoord te wijzigen. |
| API keys | Een unieke sleutel per client. Bedoeld voor publieke API's met een lage gevoeligheid en voor service accounts. Een gelekte sleutel geeft toegang tot deze wordt ingetrokken (Mizrachi, 2026). | Nee, niet voor het inloggen van personen. Wel relevant voor de koppeling met Kraken: Mizrachi (2026) raadt aan sleutels met zo min mogelijk rechten uit te geven. Dit ondersteunt de keuze voor een Kraken-sleutel zonder opnamerechten (6.3.6). |
| TLS / mTLS | Versleutelt het verkeer. mTLS is bedoeld voor service-to-service-verkeer zonder menselijke gebruiker (Mizrachi, 2026). | Geen inlogmethode, maar wel een voorwaarde: al het verkeer moet over HTTPS lopen (Mizrachi, 2026). |
| OAuth 2.0 | Een autorisatieframework waarmee een gebruiker een andere applicatie toegang geeft tot de eigen gegevens, zonder het wachtwoord te delen. Het is "not an authentication protocol" (Mizrachi, 2026). | Nee, niet voor het inloggen bij StratForge zelf. Wel relevant voor paragraaf 6.2: als Kraken OAuth aanbiedt, kan een gebruiker het eigen account zonder zelf aangemaakte API-sleutel koppelen. |
| JWT | Een door de server ondertekend token met claims, dat bij ieder verzoek in de `Authorization`-header wordt meegestuurd. De server controleert de handtekening zonder databaseverzoek. Geschikt wanneer authenticatie en autorisatie in één token nodig zijn (Mizrachi, 2026). | **Ja.** Past bij de bestaande opzet, waarin de frontend al bij ieder verzoek een header meestuurt. |
| OpenID Connect (OIDC) | Een identiteitslaag bovenop OAuth 2.0, waarmee gebruikers inloggen via een identity provider zoals Google (Mizrachi, 2026). | Mogelijk later. Maakt StratForge afhankelijk van een externe partij en vervangt de eigen gebruikerstabel niet. |

**Keuze:** inloggen met e-mail en wachtwoord, waarna de backend een kortlevend, ondertekend **JWT** als access token uitgeeft, aangevuld met een **refresh token** en **tweestapsverificatie** (6.3.3). Inloggen via Google (OIDC) is een mogelijke uitbreiding voor later.

#### 6.3.2 Veilig opslaan van wachtwoorden

Wachtwoorden worden nooit zelf opgeslagen, maar alleen als hash. Een hash is een eenrichtingsfunctie: uit de opgeslagen waarde kan het wachtwoord niet eenvoudig worden teruggerekend (Lukic, 2024). Aan ieder wachtwoord wordt vóór het hashen een unieke, willekeurige salt toegevoegd. Hierdoor leveren gelijke wachtwoorden verschillende hashes op en werken vooraf berekende tabellen (rainbow tables) niet meer (Lukic, 2024).

Snelle hashfuncties zoals SHA-256 zijn hiervoor ongeschikt, omdat "faster hashes are easier to brute-force" (Lukic, 2024). Lukic (2024) raadt Argon2 aan als het meest veilige algoritme voor nieuwe applicaties, en noemt bcrypt en PBKDF2 als alternatieven. Daarnaast raadt hij af om zelf cryptografie te bouwen en verwijst hij naar OWASP voor de actuele instellingen.

De minimale instellingen verschillen tussen de bronnen. Lukic (2024) noemt voor Argon2id minimaal 15 MiB geheugen, 2 iteraties en een parallelisme van 1. De OWASP Password Storage Cheat Sheet adviseert inmiddels minimaal **19 MiB geheugen, 2 iteraties en een parallelisme van 1** (OWASP, z.d.-a). Voor StratForge wordt de strengere en actuelere waarde van OWASP aangehouden. OWASP noemt een pepper (een extra geheim buiten de database) optioneel als extra verdediging (OWASP, z.d.-a). Deze wordt in de eerste versie niet toegepast.

Voor de wachtwoordregels is NIST SP 800-63B-4 gevolgd (NIST, 2025):

- Een wachtwoord dat als enige factor wordt gebruikt, moet minimaal **15 tekens** lang zijn. In combinatie met een tweede factor mag dat minimaal **8 tekens** zijn.
- Wachtwoorden van minimaal 64 tekens moeten worden toegestaan.
- Er mogen geen samenstellingsregels worden opgelegd, zoals verplichte cijfers of hoofdletters.
- Nieuwe wachtwoorden moeten worden vergeleken met een lijst van veelgebruikte of gelekte wachtwoorden.
- Gebruikers mogen niet worden verplicht hun wachtwoord periodiek te wijzigen. Beveiligingsvragen zijn niet toegestaan.

De OWASP Application Security Verification Standard (ASVS) 5.0 hanteert dezelfde ondergrens. Requirement 6.2.1 luidt: "Verify that user set passwords are at least 8 characters in length although a minimum of 15 characters is strongly recommended" (OWASP, 2025, p. 46). Omdat tweestapsverificatie bij StratForge voor ieder account verplicht is (6.3.3), is het wachtwoord nooit de enige factor. Daarom geldt een minimale lengte van **8 tekens**.

#### 6.3.3 Tweestapsverificatie

Solomon (2026) beschrijft 2FA als het vereisen van twee verschillende vormen van identificatie, en MFA als twee of meer factoren: "2FA is one form of MFA". De factoren vallen in drie categorieën: iets wat je weet (wachtwoord), iets wat je hebt (telefoon of token) en iets wat je bent (biometrie). Volgens Solomon (2026) hangt de keuze af van het risico: MFA past bij organisaties met zeer gevoelige gegevens, terwijl 2FA eenvoudiger is voor gebruikers. Daarnaast noemt hij de nadelen van de verschillende methoden. Codes via sms of e-mail zijn afhankelijk van externe diensten die "could become a single point of failure", hardware tokens zijn duur en kunnen kwijtraken, en biometrie vraagt speciale hardware (Solomon, 2026).

OWASP vult dit aan (OWASP, z.d.-b):

- Sms en telefoongesprekken gelden als beperkte (restricted) methoden, onder andere omdat ze gevoelig zijn voor SIM-swapping.
- Eenmalige codes moeten kort geldig zijn, mogen maar één keer worden gebruikt en het aantal pogingen moet strikt worden beperkt. TOTP-secrets moeten versleuteld worden opgeslagen.
- Bij het instellen van 2FA krijgt de gebruiker eenmalige herstelcodes (recovery codes), voor het geval de telefoon kwijt is.
- 2FA is het belangrijkst bij het inloggen, maar ook bij het wijzigen van het wachtwoord of e-mailadres.

NIST (2025) vereist voor het hogere zekerheidsniveau AAL2 twee verschillende factoren, en schrijft voor dat daarbij ook een phishing-bestendige optie, zoals passkeys, wordt aangeboden.

**Keuze voor StratForge:** tweestapsverificatie met een **authenticator-app (TOTP)**, zoals Google Authenticator of Microsoft Authenticator, en herstelcodes. Dit is een vorm van 2FA met de factoren *iets wat je weet* en *iets wat je hebt* (Solomon, 2026). Sms wordt niet gebruikt vanwege SIM-swapping (OWASP, z.d.-b), en omdat het een betaalde externe dienst vereist die een single point of failure kan worden (Solomon, 2026). 2FA is:

- **verplicht voor ieder account.** Na het registreren, of bij de eerste login van een bestaand account zonder 2FA, moet de gebruiker eerst 2FA instellen. Tot die tijd geeft de backend alleen toegang tot het instellen van 2FA. 2FA kan niet worden uitgeschakeld; bij verlies van de telefoon zijn er de herstelcodes;
- **opnieuw vereist** (step-up) bij gevoelige acties: een Kraken-sleutel koppelen, een live sessie starten en het wachtwoord of e-mailadres wijzigen (OWASP, z.d.-b).

Oorspronkelijk was 2FA optioneel voor accounts die alleen backtesten en Paper Trading gebruiken, in lijn met de risicogerichte aanpak van Solomon (2026). Op 08 december 2026 is gekozen voor verplichte 2FA. Het account bevat strategieën en gekoppelde Kraken-sleutels, en met een verplichte tweede factor mag het wachtwoord korter zijn (6.3.2), wat het registreren eenvoudiger maakt.

Passkeys (WebAuthn) zijn als phishing-bestendige optie opgenomen als *Could*-requirement voor een latere versie (AUTH-13), omdat NIST (2025) dit bij AAL2 vereist.

#### 6.3.4 Tokens, sessies en opslag in de browser

Volgens Mizrachi (2026) moeten access tokens kort geldig zijn, bijvoorbeeld 15 tot 60 minuten. Refresh tokens moeten bij ieder gebruik worden vervangen (rotation) "to prevent reuse", en tokens moeten worden ingetrokken bij verdachte activiteit. Bij ieder verzoek moeten de handtekening, de vervaldatum en de scopes worden gecontroleerd. Daarnaast moet bewust worden gekozen tussen stateful en stateless tokens: stateful is veiliger, stateless efficiënter (Mizrachi, 2026).

Over de opslag in de browser zegt OWASP: "Do not store session identifiers in local storage as the data is always accessible by JavaScript" (OWASP, z.d.-c). Eén XSS-kwetsbaarheid is genoeg om alle gegevens in de localStorage te stelen. Cookies met de `httpOnly`-vlag zijn niet leesbaar voor JavaScript (OWASP, z.d.-c).

Voor AAL2 adviseert NIST (2025) dat een gebruiker na maximaal 24 uur opnieuw moet inloggen, en na maximaal 1 uur inactiviteit.

**Keuze voor StratForge:** een combinatie van een stateless en een stateful token.

| Token | Vorm | Geldigheid | Opslag in de browser |
| ----- | ---- | ---------- | -------------------- |
| Access token | JWT, ondertekend door de backend (stateless) | 15 minuten | Alleen in het geheugen van de React-app, nooit in localStorage |
| Refresh token | Willekeurige waarde; alleen de hash staat in de database (stateful, dus intrekbaar) | Maximaal 24 uur, vervalt na 1 uur zonder gebruik | `httpOnly`-, `Secure`- en `SameSite=Strict`-cookie |

Bij het herladen van de pagina vraagt de frontend met de cookie een nieuw access token op. Door de korte geldigheid van het access token kan een gestolen token maar kort worden misbruikt. Doordat het refresh token stateful is, kan de sessie bij uitloggen of verdachte activiteit direct worden ingetrokken.

**Cookies:** het refresh token (`sf_refresh`) is de enige cookie van StratForge. Het is een functionele cookie zonder tracking, analytics of advertenties. Voor zulke strikt noodzakelijke cookies is volgens artikel 11.7a van de Telecommunicatiewet geen toestemming nodig, wel duidelijke informatie (Overheid.nl, 2026). StratForge toont daarom bij het eerste bezoek rechtsonder een korte melding over deze cookie, die met *OK* wordt weggeklikt. De melding blokkeert de app niet: inloggen en alle andere verzoeken werken ook zolang de melding nog in beeld staat. Dat de melding is weggeklikt, wordt in de localStorage onthouden; dit bevat geen token of gegevens over de gebruiker.

#### 6.3.5 Autorisatie

Mizrachi (2026) stelt dat autorisatie in de businesslogica van de applicatie moet worden ingebouwd, en noemt modellen zoals RBAC. StratForge heeft (nog) geen verschillende rollen. De autorisatie bestaat daarom uit twee regels:

1. **Eigendom:** de gebruiker wordt alleen nog bepaald door het `sub`-claim in het token. Een token zonder geslaagde 2FA-controle (claim `mfa_at`) geeft alleen toegang tot het instellen van 2FA; alle andere endpoints geven `403`. Iedere query naar strategieën, backtests, instellingen en sessies filtert op deze gebruiker. Een verzoek voor een object van een andere gebruiker levert `404 Not Found` op.
2. **Zekerheidsniveau:** acties met echt geld vereisen een token waarin staat dat de gebruiker in het afgelopen uur een 2FA-code heeft ingevoerd (claim `mfa_at`).

Rate limiting op de inlog- en 2FA-endpoints voorkomt dat wachtwoorden of codes kunnen worden geraden (Mizrachi, 2026; OWASP, z.d.-b).

#### 6.3.6 Beheer van Kraken API-sleutels

**Methode:** Available Product Analysis (Kraken-documentatie over API-sleutelrechten).

**Rechten van de sleutel.** Bij het aanmaken van een API-sleutel kiest de gebruiker per onderdeel welke rechten de sleutel krijgt (Kraken, 2026b). Voor StratForge zijn alleen de volgende rechten nodig:

| Recht (Kraken) | Nodig voor | Aanzetten? |
| -------------- | ---------- | ---------- |
| Fondsen opvragen | Saldo controleren (Risk Manager, reconciliatie) en het actuele fee-tarief opvragen (`TradeVolume`, 6.2.3) | Ja |
| Openstaande orders & trades opvragen | Status van open orders (Execution Listener, reconciliatie) | Ja |
| Gesloten orders en transacties opvragen | Uitgevoerde orders terugvinden na een storing | Ja |
| Orders wijzigen | Orders plaatsen (`AddOrder`) | Ja |
| Orders annuleren/sluiten | Noodstop en annuleren (`CancelOrder`, `CancelAll`) | Ja |
| WebSocket-interface | Token voor de geauthenticeerde WebSocket API (Kraken, z.d.-b) | Ja |
| Fondsen storten, Fondsen opnemen | Niet nodig | **Nee** |
| Grootboekposten opvragen, Gegevens exporteren | Niet nodig | Nee |

Een sleutel zonder recht op opnemen beperkt de schade bij een datalek: een aanvaller kan dan handelen, maar geen geld van het account halen. Dit sluit aan bij het advies om sleutels zo beperkt mogelijk uit te geven (Mizrachi, 2026). Kraken biedt daarnaast een **IP-adresbeperking** en een **vervaldatum** (Kraken, 2026b). Omdat alleen de worker orders verstuurt (ATN-05), kan de sleutel worden beperkt tot het IP-adres van de server. Een gestolen sleutel werkt dan nergens anders.

**Controle bij het koppelen.** Het endpoint `WithdrawInfo` valt onder het recht *Fondsen opnemen* (Kraken, 2026b). Bij het koppelen roept StratForge dit endpoint aan met een niet-bestaande opnamesleutel, zodat er nooit iets wordt opgenomen. Geeft Kraken `EGeneral:Permission denied`, dan heeft de sleutel geen opnamerechten. Ieder ander antwoord betekent dat het recht er wel is, en dan wordt de sleutel geweigerd. Met `Balance` wordt gecontroleerd of de sleutel wel werkt. Op dezelfde manier worden de andere benodigde rechten uit de tabel gecontroleerd: `OpenOrders`, `ClosedOrders`, `AddOrder` met `validate=true`, `CancelOrder` met een niet-bestaande `cl_ord_id` en `GetWebSocketsToken`. Ontbreekt een recht, dan wordt de sleutel geweigerd met de naam van dat recht. Het koppelen van een sleutel vereist een recente 2FA-controle (AUTH-06).

**Opslag.** Kraken waarschuwt: "Sla ze niet op in een niet-versleuteld formaat!" (Kraken, 2026b). Gerealiseerd (`modules/live_trading/credentials`):

- De sleutel wordt versleuteld met **asymmetrische versleuteling**. De API heeft alleen de publieke sleutel en kan een API-sleutel dus wel versleutelen bij het koppelen, maar niet ontsleutelen. Alleen de worker heeft de private sleutel (het pad in `KRAKEN_KEY_PRIVATE_KEY_FILE` in de `.env` van de server). De API-sleutel wordt versleuteld met AES-256-GCM, en die AES-sleutel met RSA-OAEP (3072 bits).
- Heeft de API de sleutel nodig, bijvoorbeeld voor het fee-tarief, dan zet de API een opdracht in de tabel `exchange_jobs`. De worker voert die uit en slaat het resultaat op.
- Hiermee wordt het uitgangspunt uit 8.2 technisch afgedwongen: alleen de worker gebruikt de sleutels (ATN-02, ATN-05). Een lek van de database of van de API levert geen bruikbare sleutels op.
- De frontend krijgt na het koppelen alleen de laatste vier tekens van de sleutel te zien. De sleutel komt nooit in logs (ATN-02).
- Ontkoppelen verwijdert de versleutelde sleutel direct uit de database. De gebruiker wordt geadviseerd de sleutel daarna ook bij Kraken in te trekken.

**Betekenis voor StratForge:** de authenticatie is gerealiseerd (fase 1a en 1b, zie paragraaf 8.6) en getest (6.3.7). Strategieën, backtests en Paper Trading-sessies zijn per gebruiker afgeschermd. Het sleutelbeheer hierboven is gebouwd in fase 3 (`eindproduct/automated_trading_poc`) en in fase 5 overgenomen in de backend (`modules/live_trading`).

#### 6.3.7 Security Test van de authenticatie

**Methode:** Security Test. De authenticatie is getest met:

- aanvallen via de echte API-routes, vastgelegd als geautomatiseerde tests (`backend/tests/test_security_auth.py`, 12 tests, naast de 102 bestaande unit tests);
- losse metingen voor timing, rate limiting op registratie en security headers;
- een controle van de gebruikte libraries op bekende kwetsbaarheden met `pip-audit` (Python) en `npm audit` (frontend).

De controles zijn gekozen op basis van de eisen uit 6.3 (AUTH-01 t/m AUTH-12) en de OWASP ASVS (OWASP, 2025). De test is uitgevoerd op 8 december 2026, zonder database (in-memory repository) en op de lokale ontwikkelomgeving.

**Geslaagd**

| Aanval of controle | Resultaat | Requirement |
| ------------------ | --------- | ----------- |
| Refresh-cookie met `HttpOnly`, `Secure`, `SameSite=Strict` en `Path=/auth` | Geslaagd | AUTH-08 |
| Token-responses met `Cache-Control: no-store`; access token staat niet in een cookie | Geslaagd | AUTH-08 |
| Token met `alg: none`, en een token met een aangepaste payload (andere `sub`) | Beide geweigerd met `401` | AUTH-09 |
| Fout wachtwoord en onbekend e-mailadres | Zelfde statuscode en melding; mediane responstijd beide 19 ms (15 metingen) | AUTH-10 |
| Zesde inlogpoging na vijf foute pogingen, ook met het juiste wachtwoord | Geblokkeerd met `429` | AUTH-10 |
| Sessie zonder 2FA op strategieën, instellingen en Paper Trading | Geweigerd met `403 two_factor_setup_required` | AUTH-05 |
| Na het instellen van 2FA en een refresh | Token bevat `amr: ["pwd", "otp"]` en `mfa_at` | AUTH-05 |
| 2FA uitschakelen via `/auth/2fa/disable` | Endpoint bestaat niet (`404`) | AUTH-05 |
| Refresh-cookie hergebruiken na uitloggen | Geweigerd met `401` | AUTH-07 |
| CORS-preflight vanaf een vreemd domein | Geen `Access-Control-Allow-Origin`; alleen de eigen frontend is toegestaan | AUTH-11 |
| Wachtwoord van 5000 tekens | Geweigerd met `422` vóór het hashen (geen DoS via Argon2) | AUTH-02 |
| `.env` met geheimen | Staat in `.gitignore` | — |
| `npm audit` (productie-dependencies frontend) | 0 kwetsbaarheden | — |

**Bevindingen**

| # | Bevinding | Risico | Aanbeveling | Status |
| - | --------- | ------ | ----------- | ------ |
| 1 | `pip-audit` vindt 7 bekende kwetsbaarheden in drie indirecte Python-dependencies: `urllib3` 2.7.0 (3×, opgelost in 2.8.0), `dnspython` 2.8.0 (2×, opgelost in 2.9.2) en `certifi` 2026.7.22 (opgelost in 2026.10.18). | Middel | Bijwerken met `uv lock --upgrade-package` en `pip-audit` opnemen in de vaste controles. | Opgelost: de drie dependencies zijn bijgewerkt; `pip-audit` vindt geen bekende kwetsbaarheden meer. |
| 2 | Registratie met een bestaand e-mailadres geeft `409` met "An account with this email address already exists". Hiermee is na te gaan welke e-mailadressen een account hebben. Bij inloggen is dit wel goed afgeschermd. | Laag | Accepteren: bij een klein platform weegt duidelijkheid voor de gebruiker zwaarder. Bij groei een registratie via e-mailbevestiging, met dezelfde melding voor bestaande en nieuwe adressen. | Geaccepteerd |
| 3 | `/auth/register` heeft geen rate limit: 30 registraties vanaf één IP-adres werden allemaal geaccepteerd. | Laag | Dezelfde limiet per IP-adres als bij inloggen toepassen (AUTH-10). | Opgelost: na 20 registraties per IP-adres per 15 minuten volgt een tijdelijke blokkade, ook na mislukte pogingen. |
| 4 | De API stuurt geen security headers mee (`X-Content-Type-Options`, `Content-Security-Policy`, `Strict-Transport-Security`), en de frontend heeft geen Content Security Policy. Een CSP beperkt de schade van XSS, wat belangrijk is omdat het access token in het geheugen van de React-app staat. | Middel | Headers toevoegen bij de productie-deployment (reverse proxy), inclusief HSTS (AUTH-11) en een CSP voor de frontend. | Niet gerealiseerd: er is geen productie-deployment; de API draait op de laptop van de ontwikkelaar. |
| 5 | Het IP-adres voor de rate limit is `request.client.host`. Achter een reverse proxy is dat voor alle gebruikers het adres van de proxy, waardoor de limiet per IP-adres alle gebruikers tegelijk blokkeert. | Laag (geen proxy) | Bij de deployment het echte IP-adres uit een vertrouwde `X-Forwarded-For` halen (alleen van de eigen proxy). | Niet gerealiseerd: er is geen reverse proxy. |

**Conclusie:** de kern van de authenticatie is bestand tegen de geteste aanvallen. Tokens zijn niet te vervalsen, sessies zijn intrekbaar, 2FA is niet te omzeilen en inlogpogingen worden beperkt. De bevindingen gaan over randvoorwaarden: bijgewerkte dependencies (1), registratie (2 en 3) en de productie-deployment (4 en 5). Bevinding 1 en 3 zijn opgelost; bevinding 4 en 5 zijn niet gerealiseerd, omdat er geen productie-deployment is. De authenticatie is daarna door de ontwikkelaar in de browser getest met de echte database. Een test door een tweede persoon is niet gedaan.

### 6.4 Order lifecycle en reconciliatie

Bij Paper Trading wordt een order direct volledig uitgevoerd en wordt de portfolio in dezelfde databasetransactie bijgewerkt. Bij een echte order zijn er meer mogelijke uitkomsten:

| Status             | Betekenis                                                          |
| ------------------ | ------------------------------------------------------------------ |
| Pending            | De order is aangemaakt, maar nog niet bevestigd door de exchange.  |
| Open               | De exchange heeft de order geaccepteerd.                           |
| Partially filled   | Een deel van de order is uitgevoerd.                               |
| Filled             | De order is volledig uitgevoerd.                                   |
| Cancelled          | De order is geannuleerd.                                           |
| Rejected           | De exchange heeft de order geweigerd, bijvoorbeeld door te weinig saldo. |

Hiermee wordt het hoogste niveau van execution simulation uit het Paper Trading-onderzoek (niveau 4: partial fills, latency en de volledige order lifecycle) een vereiste. Bij echt handelen gaat het daarbij niet meer om een simulatie, maar om de werkelijke situatie.

Onderzochte vragen:

- Hoe een order wordt verwerkt als de verbinding wegvalt nadat de order is verstuurd, maar voordat er een bevestiging is ontvangen. De order kan dan wel of niet zijn geplaatst.
- Hoe de positie en het saldo in de database regelmatig worden vergeleken met het werkelijke saldo en de open orders op de exchange (reconciliatie), en wat er gebeurt bij een verschil. Het uitgangspunt is dat de exchange leidend is.
- Hoe wordt omgegaan met wijzigingen die de gebruiker zelf op de exchange doet, zoals handmatig verkopen of geld opnemen.

**Methode:** Literature Study (officiële Kraken-documentatie van de REST API en WebSocket API v2, geraadpleegd op 8 december 2026), getoetst aan de bestaande Paper Trading-code. Een aantal punten staat niet in de documentatie en kan alleen met echte orders worden gecontroleerd. Die punten zijn per paragraaf aangegeven en staan samen in 6.4.7.

#### 6.4.1 Order-ID's

Kraken geeft iedere order een eigen ID (`txid`). Daarnaast kan de applicatie zelf een ID meesturen: `cl_ord_id` of `userref`. Die twee kunnen niet samen worden gebruikt (Kraken, z.d.-a).

| Veld | Eigenschappen | Bruikbaar? |
| ---- | ------------- | ---------- |
| `userref` | Geheel getal. Kraken controleert niet of het uniek is: "we don't enforce uniqueness on our side, it can also be used to easily group orders" (Kraken, z.d.-a). | Nee, niet uniek |
| `cl_ord_id` | Een UUID of vrije tekst van maximaal 18 tekens, die "uniquely identifies an open order for each client" (Kraken, z.d.-a). Orders zijn hierop terug te vinden met `OpenOrders`, `ClosedOrders` en `QueryOrders` (Kraken, z.d.-k; Kraken, z.d.-l; Kraken, z.d.-m), en te annuleren met `CancelOrder` (Kraken, z.d.-n). | Ja |

Twee aandachtspunten:

- **Het signal ID is niet geschikt als order-ID.** Het voorstel in hoofdstuk 7 was om het signal ID (de ID van de candle claim in `trading_candle_executions`) als `cl_ord_id` te gebruiken. Uit de code blijkt dat dit niet altijd werkt. Bij pairs trading leidt één signaal tot twee orders, één per handelspaar. Een handmatige exit (stoppen van een sessie) heeft geen signal ID (`signal_id: None` in `paper_state.py`). Iedere order krijgt daarom een eigen **UUID**, die wordt aangemaakt als de order in de database wordt opgeslagen. Het signal ID blijft in de orderregel staan als koppeling naar de candle.
- **Kraken weigert een dubbele `cl_ord_id` mogelijk niet.** Volgens de documentatie is de ID uniek onder de *open* orders. Of Kraken een tweede order met dezelfde ID weigert nadat de eerste al is uitgevoerd, staat er niet in. Een market order is vrijwel direct gesloten, dus StratForge kan er niet op rekenen dat Kraken een dubbele order tegenhoudt. Het voorkomen van een dubbele order (ATN-01) zit daarom in StratForge zelf: een order wordt nooit automatisch opnieuw verstuurd, maar opgezocht (6.4.3). Of Kraken een dubbele `cl_ord_id` weigert, is niet gecontroleerd (6.4.7, punt 1).

#### 6.4.2 Statussen en verwerking van uitvoeringen

Kraken gebruikt in de REST API en in de WebSocket API verschillende statussen (Kraken, z.d.-k; Kraken, z.d.-d). StratForge zet die om naar één eigen lijst:

| StratForge-status | Kraken REST (`status`) | Kraken WebSocket (`order_status`) | Betekenis |
| ----------------- | ---------------------- | --------------------------------- | --------- |
| `pending` | — | — | Opgeslagen in de database, nog niet verstuurd of nog geen antwoord. |
| `unknown` | — | — | Verstuurd, maar de uitkomst is onbekend (time-out of storing). Wordt opgelost via 6.4.3. |
| `open` | `pending`, `open` | `pending_new`, `new` | Geaccepteerd door Kraken. |
| `partially_filled` | `open` met `vol_exec` > 0 (`misc` bevat `partial`) | `partially_filled` | Deels uitgevoerd. |
| `filled` | `closed` | `filled` | Volledig uitgevoerd. |
| `canceled` | `canceled` | `canceled` | Geannuleerd. Als `vol_exec` > 0, is een deel wel uitgevoerd. |
| `expired` | `expired` | `expired` | Verlopen. |
| `rejected` | Foutmelding op `AddOrder` | `success: false` | Geweigerd, bijvoorbeeld `EOrder:Insufficient funds` (Kraken, z.d.-c). |
| `not_placed` | Niet gevonden na de deadline | — | Verstuurd, maar aantoonbaar nooit bij Kraken uitgevoerd (6.4.3). |

**Een bevestiging is geen uitvoering.** Het antwoord op `AddOrder` bevat alleen de `txid` en een omschrijving van de order (Kraken, z.d.-a). Over de uitvoering zegt het niets. De uitvoeringen komen binnen via de WebSocket-feed `executions`, als events met `exec_type` `trade` of `filled`. Daarin staan per uitvoering de hoeveelheid (`last_qty`), de prijs (`last_price`), de fee (`fees`), de totale uitgevoerde hoeveelheid (`cum_qty`) en de gemiddelde prijs (`avg_price`) (Kraken, z.d.-d). De Execution Listener werkt de positie en het saldo daarom bij **per uitvoering** en niet bij het versturen of bevestigen van de order. Bij Paper Trading gebeurt dat nu in één keer, omdat een gesimuleerde order altijd direct en volledig wordt uitgevoerd.

**Gedeeltelijke uitvoering.** De documentatie zegt niet dat een market order altijd volledig wordt uitgevoerd. Een order die met status `canceled` eindigt, kan wel een `vol_exec` groter dan 0 hebben (Kraken, z.d.-l). De positie wordt dan alleen met het uitgevoerde deel bijgewerkt. De rest wordt niet opnieuw verstuurd. Bij de volgende candle berekent de strategie opnieuw de doelpositie (bestaand, `signals`), en het verschil met de werkelijke positie wordt dan de nieuwe order. Deze opzet herstelt een gedeeltelijke uitvoering dus vanzelf, op voorwaarde dat de werkelijke positie uit de reconciliatie komt en niet uit de verwachting.

**Fee in de quotevaluta.** Met de vlaggen `fciq` en `fcib` bepaalt de applicatie of de fee in de quotevaluta (euro's) of de basisvaluta (bijvoorbeeld BTC) wordt afgerekend. Bij kopen is `fciq` de standaard, bij verkopen `fcib` (Kraken, z.d.-a). Als de fee bij een aankoop in BTC wordt afgerekend, krijgt de gebruiker iets minder BTC dan gekocht. Daardoor klopt de positie niet meer met het uitgevoerde volume, en blijft er bij het verkopen een klein restbedrag over. StratForge stuurt daarom bij iedere order `oflags=fciq` mee. Dan is de positie gelijk aan `vol_exec` en wordt de fee altijd in de quotevaluta afgerekend, net als in de `CostModel` van Paper Trading. De executions-documentatie zegt dat fees "in the quote currency only" worden getoond (Kraken, z.d.-d). De contracttests bevestigen dat Kraken een order met `fciq` accepteert; in welke valuta de fee werkelijk wordt afgerekend, is niet gecontroleerd (6.4.7, punt 3).

**Eén onafgeronde order per sessie.** Zolang een order van een sessie de status `pending`, `unknown`, `open` of `partially_filled` heeft, verstuurt de sessie geen nieuwe order. Sluit er in die tijd een candle, dan wordt die candle overgeslagen en gelogd. Zo kan een tweede order nooit op een verkeerde positie worden gebaseerd.

#### 6.4.3 Wegvallen van de verbinding na het versturen

Dit is het moeilijkste geval: de order is verstuurd, maar er komt geen antwoord. De order kan dan wel of niet zijn geplaatst. De documentatie geeft hiervoor twee hulpmiddelen:

- **`deadline` bij `AddOrder`.** Met deze parameter geeft de applicatie een uiterste tijd mee, tussen 2 en 60 seconden na nu. Is het verzoek door vertraging of een wachtrij pas na die tijd bij de trading engine, dan wordt het geweigerd (Kraken, z.d.-a). Een order die na de deadline nergens bij Kraken te vinden is, wordt daarna ook niet meer uitgevoerd. Daarmee is de onzekerheid begrensd: na de deadline is de vraag *geplaatst of niet* altijd te beantwoorden.
- **Opzoeken op `cl_ord_id`.** Bij de fout `EService:Deadline elapsed` adviseert Kraken: "Before retrying, check OpenOrders — the order may have been placed despite the timeout" (Kraken, z.d.-s). Voor `EService:Unavailable` en `EGeneral:Internal error` adviseert Kraken alleen om opnieuw te proberen met exponential backoff (Kraken, z.d.-s). Of de order dan wel of niet is geplaatst, staat er niet bij. StratForge behandelt deze fouten en iedere time-out daarom ook als *onbekend*.

De verwerking bestaat uit drie stappen en is zo gerealiseerd in de Order Manager (`live/orders.py`):

1. **Eerst opslaan, dan versturen.** In één databasetransactie worden de candle geclaimd en de order opgeslagen met status `pending` en de UUID als `client_order_id`. Vlak voor het versturen worden het tijdstip van versturen en de `deadline` (30 seconden later) vastgelegd en gecommit. Pas daarna wordt de order naar Kraken gestuurd, met dezelfde `cl_ord_id` en `deadline`. Bij Paper Trading worden de claim en de orders nu in dezelfde transactie vastgelegd (`claim_candle(conn=...)`). Een HTTP-verzoek naar Kraken kan echter niet worden teruggedraaid bij een rollback. Daarom wordt de order eerst vastgelegd: een order die is verstuurd maar niet is opgeslagen, zou onzichtbaar zijn voor StratForge.
2. **Bij een onduidelijke uitkomst niet opnieuw versturen.** Bij een time-out, een verbroken verbinding, `EService:Unavailable`, `EService:Deadline elapsed` of `EGeneral:Internal error` krijgt de order de status `unknown`. De order wordt **nooit automatisch opnieuw verstuurd**.
3. **Na de deadline opzoeken.** Na de deadline plus een marge van enkele seconden zoekt de worker de order op met `OpenOrders` en `ClosedOrders`, gefilterd op `cl_ord_id` (Kraken, z.d.-k; Kraken, z.d.-l). Wordt de order gevonden, dan neemt StratForge de status en de uitvoeringen van Kraken over. Wordt de order niet gevonden, dan krijgt hij de status `not_placed`. Het signaal is dan verlopen. Bij de volgende candle bepaalt de strategie opnieuw of er een order nodig is (6.4.2).

Dit werkt ook als de worker zelf uitvalt. Bij het opstarten (`recover_sessions`) worden alle orders met status `pending` of `unknown` op dezelfde manier opgezocht. Omdat de deadline in de orderregel staat, weet de worker na een herstart of die al voorbij is.

| Situatie | Uitkomst | Actie |
| -------- | -------- | ----- |
| Antwoord met `txid` | Geplaatst | Status `open`, `txid` opslaan, wachten op uitvoeringen |
| Duidelijke weigering (`EOrder:Insufficient funds`, `EGeneral:Invalid arguments`, `EAPI:Invalid key`) | Niet geplaatst | Status `rejected`, telt mee voor automatisch pauzeren (6.5) |
| Time-out, verbroken verbinding, `EService:Unavailable`, `EService:Deadline elapsed`, `EGeneral:Internal error` | Onbekend | Status `unknown`, na de deadline opzoeken op `cl_ord_id` |
| Worker valt uit tussen opslaan en versturen | Onbekend | Bij het opstarten opzoeken op `cl_ord_id` |
| WebSocket valt weg nadat de order is bevestigd | Geplaatst, uitvoeringen mogelijk gemist | Bij het opnieuw verbinden de snapshot van `executions` verwerken, daarna `QueryOrders` voor eigen orders die nog niet zijn afgerond |
| `EAPI:Invalid nonce` | Niet geplaatst | Niet opnieuw versturen met dezelfde nonce (Kraken, z.d.-s); behandelen als `unknown` |

**Nonce.** Ieder privé REST-verzoek moet een nonce bevatten die per API-sleutel steeds hoger wordt. Een te lage nonce geeft `EAPI:Invalid nonce`, en te veel van deze fouten kunnen tot een tijdelijke blokkade leiden (Kraken, z.d.-r). Als meerdere threads dezelfde sleutel gebruiken, adviseert Kraken "a counter with a mutex, not the system clock" (Kraken, z.d.-s). De Kraken Trading Client houdt daarom per sleutel één teller bij (de huidige tijd in milliseconden, maar altijd minimaal één hoger dan de vorige), met een lock. Omdat alleen de worker orders verstuurt (ATN-05), is er per sleutel maar één proces dat nonces uitgeeft. De enige uitzondering is de controle van de sleutel bij het koppelen (6.3.6). Die gebeurt in de API, maar vóórdat de worker de sleutel gebruikt.

**WebSocket-verbinding.** De WebSocket API stuurt ongeveer iedere seconde een `heartbeat`. Kraken adviseert een timer van bijvoorbeeld 5 seconden: komt er in die tijd geen bericht, dan opnieuw verbinden, zonder te wachten op het sluiten van de TCP-verbinding. Abonnementen worden na het opnieuw verbinden niet vanzelf hersteld. De snapshot die daarna binnenkomt, is leidend (Kraken, z.d.-u). De feed `executions` stuurt bij het abonneren standaard alle open orders mee (`snap_orders`) en met `snap_trades` de laatste 50 uitvoeringen (Kraken, z.d.-d). Voor de geauthenticeerde verbinding is een token nodig, dat binnen 15 minuten na het aanmaken moet worden gebruikt (Kraken, z.d.-b). Bij iedere nieuwe verbinding wordt daarom een nieuw token opgevraagd. Dit sluit aan bij de bestaande Kraken WebSocket Client voor marktdata, die al opnieuw verbindt bij een storing.

**Onderhoud.** Via het `status`-kanaal meldt Kraken of de trading engine `online` is of in `maintenance`, `cancel_only` of `post_only` staat. Kraken adviseert: "When maintenance is received, stop sending orders and prepare to reconnect" (Kraken, z.d.-u). De Risk Manager verstuurt in iedere andere status dan `online` geen orders (6.5).

**Dead man's switch.** Met `CancelAllOrdersAfter` worden alle open orders geannuleerd als de applicatie niet binnen een ingestelde tijd opnieuw contact opneemt. Kraken adviseert iedere 15 à 30 seconden een verzoek met een time-out van 60 seconden (Kraken, z.d.-o). Een market order staat echter niet open in het orderboek, dus voor de eerste versie heeft dit weinig nut. Bij limit orders (AT-13) wordt het wel belangrijk. Kraken waarschuwt dat de switch vóór gepland onderhoud moet worden uitgezet, omdat anders na het onderhoud alle orders worden geannuleerd (Kraken, z.d.-o).

#### 6.4.4 Reconciliatie

Bij reconciliatie vergelijkt de Reconciliation Service de database met de stand bij Kraken. Dat gebeurt op vijf momenten: bij het opstarten van de worker, na het opnieuw verbinden van de WebSocket, na iedere afgeronde order, iedere 5 minuten en vóór het hervatten van een sessie (RISK-08). Het verloop staat in het sequentiediagram in 8.3. De vergelijking bestaat uit vier controles:

| # | Controle | Kraken-endpoint | Kosten (rate limit) |
| - | -------- | --------------- | ------------------- |
| 1 | **Orderstatus:** heeft iedere eigen order die nog niet is afgerond (`pending`, `unknown`, `open`, `partially_filled`) dezelfde status bij Kraken? | `QueryOrders` op `txid`, of `OpenOrders`/`ClosedOrders` op `cl_ord_id` als er nog geen `txid` is (Kraken, z.d.-k; Kraken, z.d.-l; Kraken, z.d.-m) | 1 per verzoek |
| 2 | **Uitvoeringen:** komen de uitgevoerde hoeveelheid, de kosten en de fee van iedere afgeronde order (`vol_exec`, `cost`, `fee`) overeen met de som van de opgeslagen uitvoeringen? | `ClosedOrders` met `start` vanaf de vorige run, met paginering via de cursor (Kraken, z.d.-l) | 1 per pagina |
| 3 | **Saldo:** is het saldo per munt minimaal gelijk aan de som van de posities van alle live sessies in die munt? | `BalanceEx`: "available balance = balance + credit - credit_used - hold_trade" (Kraken, z.d.-q) | 1 |
| 4 | **Externe activiteit:** zijn er orders zonder bekende `cl_ord_id`, of stortingen en opnames? | `ClosedOrders` (dezelfde opvraag als bij 2); de feed `balances` meldt iedere mutatie met `type` `deposit`, `withdrawal` of `trade` (Kraken, z.d.-t) | 0 extra |

Voor controle 2 wordt `ClosedOrders` gebruikt en niet `TradesHistory`. `TradesHistory` kan niet op `cl_ord_id` worden gefilterd en kost 2 punten per verzoek (Kraken, z.d.-p; 6.2.4). Een run kost zo 3 tot 4 punten van de rate limit. Bij het laagste niveau daalt de teller met 0,33 per seconde (6.2.4), dus een run iedere 5 minuten blijft ver onder de limiet. Het saldo hoeft voor controle 3 niet exact gelijk te zijn. Het mag een verschil hebben van één eenheid van `lot_decimals`, door afronding.

**Wat er gebeurt bij een verschil.** Het uitgangspunt *de exchange is leidend* (ATN-04) blijft staan: de stand van Kraken wordt altijd overgenomen, omdat dat is wat de gebruiker echt bezit. Tijdens normale werking hoeft niet ieder verschil tot een pauze te leiden. Een verschil dat met een eigen order kan worden verklaard, wordt automatisch overgenomen. Een verschil dat niet kan worden verklaard, pauzeert de sessie. Bij de reconciliatie **na een herstart van de worker** wordt iedere sessie met een verschil, ook een verklaarbaar verschil, na het overnemen gepauzeerd, en hervat de gebruiker zelf (Bijlage B, 5.3 en 7.2). De tabel hieronder geldt dus voor normale werking:

| Verschil | Verklaring | Actie |
| -------- | ---------- | ----- |
| Eigen order `unknown` of `pending`, bij Kraken gevonden | Bevestiging gemist | Status en uitvoeringen van Kraken overnemen, loggen |
| Eigen order `unknown` of `pending`, niet gevonden na de deadline | Nooit geplaatst | Status `not_placed`, loggen, telt mee voor automatisch pauzeren (6.5) |
| `vol_exec`, `cost` of `fee` wijkt af van de opgeslagen uitvoeringen | Uitvoering gemist tijdens een storing | Waarden van Kraken overnemen, positie en saldo opnieuw berekenen, loggen |
| Saldo van een munt lager dan de posities van de live sessies | Gebruiker heeft zelf verkocht of opgenomen | **Sessie pauzeren**, positie verlagen naar het beschikbare saldo, gebruiker informeren |
| Saldo van een munt hoger dan de posities | Gebruiker heeft zelf gekocht of gestort | Geen actie. StratForge handelt alleen met de hoeveelheid die de sessie zelf heeft gekocht |
| Order zonder `cl_ord_id`, of met een `cl_ord_id` in vrije tekst | Gebruiker handelt zelf op het account, met de website of een eigen tool | Loggen als externe activiteit. Alleen pauzeren als controle 3 een tekort laat zien |
| Order met een UUID als `cl_ord_id` die niet in de database staat | Fout in StratForge: een order is verstuurd zonder dat hij is opgeslagen | **Alle live sessies van de gebruiker pauzeren** (6.5.10, RISK-26) |
| Te weinig euro's voor de volgende aankoop | Gebruiker heeft geld opgenomen of zelf gekocht | De Risk Manager weigert de order (6.5) |

#### 6.4.5 Wijzigingen door de gebruiker op Kraken

De gebruiker blijft eigenaar van het account en kan altijd zelf handelen, storten of opnemen. Kraken behandelt alle activiteit met een geldige sleutel als activiteit van de gebruiker (6.2.1). StratForge moet daarom omgaan met een account dat niet alleen door StratForge wordt gebruikt. Gerealiseerd:

- **StratForge beheert alleen zijn eigen deel.** Iedere live sessie heeft een maximaal bedrag (8.5) en een eigen positie: de hoeveelheid die de sessie zelf heeft gekocht. Bij een exit verkoopt de sessie alleen die hoeveelheid, nooit munten die de gebruiker zelf bezit.
- **Eigen orders zijn herkenbaar.** Iedere order van StratForge heeft een UUID als `cl_ord_id` die in de database staat. Orders die de gebruiker zelf plaatst via de website of app, hebben die niet.
- **Een tekort pauzeert de sessie.** Verkoopt of verstuurt de gebruiker munten die bij een sessie horen, dan ziet controle 3 een tekort. Zonder pauze zou het volgende exit-signaal een verkooporder versturen die Kraken weigert wegens te weinig saldo.
- **Eén live sessie per handelspaar per account.** Bij meerdere sessies op hetzelfde paar is bij een tekort niet te bepalen bij welke sessie het hoort. Deze beperking voorkomt (AT-15).

#### 6.4.6 Conclusie

| Vraag | Uitkomst |
| ----- | -------- |
| Hoe wordt een order uniek herkend? | Met een eigen UUID per order als `cl_ord_id`, niet met het signal ID. Kraken controleert de uniciteit mogelijk alleen bij open orders, dus StratForge voorkomt zelf een dubbele order. |
| Wat als de verbinding wegvalt na het versturen? | Eerst opslaan, dan versturen met een `deadline`. Bij een onduidelijke uitkomst nooit automatisch opnieuw versturen, maar na de deadline opzoeken op `cl_ord_id`. Daarmee is iedere order uiteindelijk `filled`, `canceled`, `rejected` of `not_placed`. |
| Hoe worden uitvoeringen verwerkt? | Per uitvoering via de feed `executions`. Een gedeeltelijke uitvoering wordt bij de volgende candle vanzelf aangevuld. De fee wordt met `fciq` in euro's afgerekend. |
| Hoe werkt de reconciliatie? | Vier controles (orderstatus, uitvoeringen, saldo, externe activiteit) bij het opstarten, na het opnieuw verbinden, na iedere order en iedere 5 minuten. Kosten: 3 tot 4 punten van de rate limit per run. |
| Wat bij een verschil? | Een verschil dat met een eigen order kan worden verklaard, wordt automatisch overgenomen. Een tekort dat niet kan worden verklaard, pauzeert de sessie. |
| Wat als de gebruiker zelf handelt? | StratForge beheert alleen de hoeveelheid die de sessie zelf heeft gekocht. Er is één live sessie per handelspaar per account. |

#### 6.4.7 Alleen met echte orders te controleren

De documentatie geeft op deze punten geen of een tegenstrijdig antwoord. Ze worden in de praktijktest (fase 6) gecontroleerd. De praktijktest loopt sinds 13 december 2026 (6.6.4), maar heeft tot en met 14 december 2026 nog geen order geplaatst, dus geen van de tien punten is gecontroleerd. StratForge vangt de onzekerheid op waar dat kan: bij punt 4 stuurt StratForge beide snapshot-opties expliciet mee, en bij punt 8 boekt StratForge een uitvoering maar één keer per ID.

1. Of Kraken een tweede order met dezelfde `cl_ord_id` weigert nadat de eerste al is uitgevoerd (6.4.1).
2. Of een market order op de spotmarkt in de praktijk gedeeltelijk kan worden uitgevoerd, en met welke status hij dan eindigt (6.4.2).
3. In welke valuta de fee wordt afgerekend als `fciq` wordt meegestuurd, zowel in `ClosedOrders` als in `executions` (6.4.2).
4. Wat de snapshot van `executions` standaard bevat. De documentatie zegt zowel dat de laatste 50 uitvoeringen standaard worden meegestuurd als dat `snap_trades` standaard `false` is (Kraken, z.d.-d). StratForge stuurt daarom altijd expliciet `snap_orders: true` en `snap_trades: true` mee.
5. Of een WebSocket-token na 15 minuten verloopt als de verbinding open blijft. De REST-documentatie zegt van niet (Kraken, z.d.-b), de handleiding voor opnieuw verbinden zegt van wel (Kraken, z.d.-u).
6. Hoe lang het duurt voordat een order die rond de deadline is verstuurd, met `OpenOrders`/`ClosedOrders` terug te vinden is. Hiervan hangt de marge na de deadline af (6.4.3).
7. Of subaccounts bij Kraken beschikbaar zijn voor een gewoon account, en of ze een eigen API-sleutel en een eigen saldo hebben. Dan kunnen meerdere live sessies op hetzelfde handelspaar ieder een eigen subaccount krijgen, zonder de beperking uit 6.4.5 (8.7).
8. Of de `exec_id` uit `executions` gelijk is aan het trade-ID (txid) dat `QueryTrades` en `ClosedOrders` teruggeven. StratForge boekt iedere uitvoering één keer op dit ID; zijn ze verschillend, dan kan een uitvoering die via beide wegen binnenkomt dubbel worden geboekt.
9. Of een margin positie in de WebSocket-feed `executions` op dezelfde manier binnenkomt als een spot order, en hoe een gedeeltelijk uitgevoerde margin `sell` in `OpenPositions` staat (6.2.2).
10. In welke valuta de openingsfee en de rollover fee worden afgerekend, en of ze in `OpenPositions` (`fee`) of alleen in de ledger staan. Hiervan hangt af hoe de kosten van een short per sessie worden geboekt (6.2.2).

**Betekenis voor StratForge:** de order lifecycle en de reconciliatie kunnen met de bestaande Kraken API worden gebouwd. De belangrijkste ontwerpkeuze is dat een order bij een onduidelijke uitkomst nooit automatisch opnieuw wordt verstuurd. De combinatie van een eigen UUID en een `deadline` maakt het altijd mogelijk om achteraf vast te stellen of een order is geplaatst. Daarnaast past de opzet goed bij de bestaande strategie-uitvoering: omdat iedere candle een doelpositie oplevert, wordt een gemiste of gedeeltelijke order bij de volgende candle vanzelf aangevuld. Voorwaarde is dat de positie uit de reconciliatie komt. Fase 4 is op deze uitkomsten gebouwd en met een nagebootste exchange en contracttests getest (hoofdstuk 10). De punten uit 6.4.7 zijn niet gecontroleerd, omdat de praktijktest nog geen order heeft geplaatst.

### 6.5 Risicobeheersing

Bij Paper Trading heeft een fout geen financiële gevolgen. Bij Automated Trading moet het systeem gebruikers actief beschermen. Het expertinterview uit het Paper Trading-onderzoek benoemt al dat liquiditeit, market impact en gedeeltelijke uitvoering in een live situatie grote invloed kunnen hebben op de resultaten (Bijlage A van het Paper Trading-onderzoek).

Onderzochte vragen:

- Welke verschillen tussen Paper Trading en live trading te verwachten zijn, wat de kosten betekenen en wanneer een strategie live mag (6.5.1).
- Welke limieten nodig zijn, zoals een maximale ordergrootte, een maximaal verlies per dag en een maximaal deel van het saldo per sessie (6.5.2).
- Wanneer het systeem automatisch moet pauzeren of stoppen, bijvoorbeeld bij verouderde marktdata, herhaaldelijk geweigerde orders of een verschil bij de reconciliatie (6.5.3).
- Hoe een noodstop (kill switch) werkt waarmee alle automatische sessies worden gestopt en open orders worden geannuleerd (6.5.4).
- Wat er moet gebeuren met open posities wanneer de worker uitvalt (6.5.5).
- Welke meldingen, bevestigingen en logging nodig zijn (6.5.6 en 6.5.7).

**Methode:** Expert Interview (vervolginterview met de expert uit het Paper Trading-onderzoek) en Requirements List. De vragen en antwoorden staan in Bijlage B ([interview risicobeheersing.md](./interview%20risicobeheersing.md)). De antwoorden zijn getoetst aan de uitkomsten van 6.4 en aan de bestaande code. De requirements staan in 9.4.

#### 6.5.1 Van Paper Trading naar live

**Verwachte verschillen.** De expert verwacht bij market orders op candle close vooral verschillen in de uitvoering (Bijlage B, 1.1):

| Verschil | Toelichting van de expert | Gevolg voor StratForge |
| -------- | ------------------------- | ---------------------- |
| Timing | Het signaal wordt pas na de candle close berekend; daarna gaat de order de deur uit. Paper Trading rekent vaak met de close-prijs zelf. | De schaduwsessie meet het verschil tussen de prijs op het beslismoment (candle close) en de werkelijke prijs, en de latency (6.6.2). |
| Spread en diepte | Een market order betaalt de halve spread plus market impact. Bij kleine bedragen is de impact verwaarloosbaar, maar bij kleine munten en buiten Europese en Amerikaanse handelsuren kan de spread groot zijn. | Spreadcontrole vóór iedere order (6.5.2). |
| Selectie-effect | Signalen ontstaan juist bij grote prijsbewegingen, wanneer spread en slippage groter zijn dan gemiddeld. Een gemiddeld slippage-percentage onderschat de kosten van de trades die het meest meetellen. | De slippage wordt als verdeling getoond (mediaan, 75e en 90e percentiel), niet alleen als gemiddelde (6.6.2). |
| Gedrag | Met echt geld grijpen mensen eerder in als de resultaten tegenvallen. | Iedere handmatige pauze, stop of noodstop wordt gelogd, zodat zichtbaar is welk deel van het verschil met de schaduwsessie door ingrijpen komt. |

**Kosten.** Volgens de expert zijn de fees waarschijnlijk de belangrijkste factor (Bijlage B, 1.2). Een round trip (kopen en later verkopen) kost twee keer de taker fee en twee keer slippage. Een strategie heeft per trade een verwachte opbrengst nodig die daar ruim boven ligt. De expert stelt een waarschuwing voor als de verwachte opbrengst per trade kleiner is dan twee keer de round-trip kosten. Omdat de fee per gebruiker verschilt (6.2.3), verschilt ook die grens. Met een slippage van 0,05% per order als voorbeeld:

| Taker fee (volume 30 dagen) | Round-trip kosten | Waarschuwingsgrens (2×) |
| --------------------------- | ----------------- | ----------------------- |
| 0,80% (onder $ 2.500) | 2 × 0,80% + 2 × 0,05% = 1,70% | 3,40% per trade |
| 0,60% ($ 2.500+) | 1,30% | 2,60% per trade |
| 0,38% ($ 10.000+) | 0,86% | 1,72% per trade |
| 0,25% ($ 100.000+) | 0,60% | 1,20% per trade |

Bij het hoogste tarief vallen strategieën met veel trades, zoals op candles van 1 minuut, in de praktijk af. Strategieën met weinig trades, een langere horizon en een grote verwachte opbrengst per trade blijven over. De expert adviseert de gebruiker het volgende te laten zien (Bijlage B, 1.2):

- de gemiddelde bruto-opbrengst per trade naast de round-trip kosten, met een break-even-lijn;
- het resultaat vóór en na kosten naast elkaar;
- de geschatte kosten per jaar: het aantal round trips per jaar × de kosten per round trip;
- een waarschuwing als de bruto-opbrengst per trade kleiner is dan twee keer de round-trip kosten.

Dit kan met de bestaande gegevens: bij iedere uitvoering staan de fee, de slippage en de bid/ask, dus het bruto resultaat is het netto resultaat plus de kosten (fee, slippage en spread). Deze weergave is ook nuttig bij backtests en Paper Trading, en is daarom al vóór de live functionaliteit gebouwd (`modules/execution/costs.py`, onderdeel *Costs* in de metrics). De round-trip kosten worden gemeten over de afgeronde trades, als percentage van de instapwaarde; de gemiddelde bruto-opbrengst per trade gebruikt dezelfde basis. De waarschuwing verschijnt bij backtests in de metrics en bij Paper Trading ook in het overzicht van de sessie.

**Wanneer mag een strategie live?** De expert laat de grens vooral afhangen van het aantal trades, niet alleen van de duur (Bijlage B, 1.3):

| Criterium | Grens volgens de expert | Toepassing in StratForge |
| --------- | ----------------------- | ------------------------ |
| Aantal afgeronde trades in Paper Trading | Minimaal 30 tot 50; daaronder is een goede strategie niet van geluk te onderscheiden | Waarschuwing onder 30 afgeronde round trips in Paper Trading met dezelfde strategie; de gebruiker moet dit expliciet bevestigen |
| Duur | Minimaal 2 tot 4 weken | Waarschuwing onder 14 dagen |
| Netto resultaat na kosten | Positief | Waarschuwing als negatief |
| Maximale drawdown | Binnen 1,5 × de drawdown uit de backtest ("subjectief") | Waarschuwing als groter |
| Winrate, gemiddelde trade, trades per week | Binnen een redelijke bandbreedte van de backtest; duidelijk slechter wijst op overfitting | Naast elkaar tonen, zonder norm |

Geen van de criteria wordt afgedwongen. Ze verschijnen als checklist bij het starten van een live sessie; als er een niet wordt gehaald, moet de gebruiker dat expliciet bevestigen. Ook het minimum aantal trades is een waarschuwing en geen blokkade: bij een strategie op candles van 1 dag duurt het maanden voordat 30 trades zijn afgerond. Een live sessie kan daarom zowel via *Ga live* vanuit een Paper Trading-sessie als direct vanuit een strategie worden gestart (8.7). De reden voor een checklist in plaats van harde grenzen is de waarschuwing van de expert zelf: Paper Trading is vooral een test van het systeem (draait het stabiel, kloppen de signalen) en maar beperkt een test van de winstgevendheid. Daarvoor is de steekproef bijna altijd te klein. Een harde blokkade op basis van de drawdown of het resultaat zou meer zekerheid suggereren dan de cijfers geven.

**Vergelijking met de simulatie.** De expert stelt voor dezelfde strategie tegelijk live en in Paper Trading te laten draaien op dezelfde data, en per trade te vergelijken: hetzelfde signaal op dezelfde timestamp, het verschil tussen de prijs op het beslismoment en de werkelijke prijs, de verdeling van de slippage en het cumulatieve verschil in PnL (Bijlage B, 1.4). Dat is precies de schaduwsessie uit 6.6.2. Die is daarom aangevuld met de prijs op het beslismoment en de verdeling van de slippage.

#### 6.5.2 Limieten vóór iedere order

De Risk Manager controleert iedere order vóór het versturen (stap 5 in 8.3). De controles lopen in een vaste volgorde; bij de eerste die faalt, wordt de order niet verstuurd. Iedere geweigerde order wordt gelogd (`order_rejected_risk`) met de reden. De expert benadrukt dat dit belangrijk is: geweigerde orders veranderen de strategie, en kunnen de live resultaten laten afwijken van Paper Trading (Bijlage B, 2.4). In de vergelijking met de schaduwsessie worden ze daarom apart geteld (6.6.2).

| # | Controle | Bron |
| - | -------- | ---- |
| 1 | Geen noodstop actief voor de gebruiker of het platform (6.5.4) | Bijlage B, 7.2 |
| 2 | Trading engine van Kraken is `online` (6.4.3) | Bijlage B, 3.1 |
| 3 | Marktdata actueel: bid/ask niet ouder dan 30 seconden, geen gat in de candles. Anders dan bij Paper Trading wordt niet teruggevallen op de candleprijs met een geschatte spread. | Bijlage B, 3.1 |
| 4 | Geen dubbele order: candle nog niet geclaimd, geen onafgeronde order van de sessie (bestaand, ATN-01, ATN-12) | Bijlage B, 2.1 |
| 5 | Ordergrootte niet boven de maximale ordergrootte | Bijlage B, 2.1 |
| 6 | Positie na de order niet boven het bedrag van de sessie. In de Proof of Concept ook: de som van alle live sessies niet boven het maximum per gebruiker, waarbij het niet-uitgevoerde deel van lopende kooporders van andere sessies meetelt (6.5.10). | Bijlage B, 2.1; FIA (2024) |
| 7 | Aantal orders van de sessie in het afgelopen uur en de afgelopen 24 uur onder de limiet | Bijlage B, 2.1 |
| 8 | Verlieslimiet per dag en per sessie niet bereikt | Bijlage B, 2.2 |
| 9 | Prijscontrole: de mid-prijs wijkt niet meer dan de grens af van de close van de signaalcandle | Bijlage B, 2.1 |
| 10 | Spreadcontrole: de spread ligt onder de grens | Bijlage B, 2.4 |
| 11 | Voldoende saldo, inclusief fee, en boven `ordermin` en `costmin` (6.2.3) | Bijlage B, 2.1 |

Controle 5 tot en met 8 gelden alleen voor kooporders. Een verkooporder verlaagt het risico, en een limiet mag een positie niet open houden. Controle 5 en 6 zoeken naar een rekenfout en gebruiken daarom de prijs op het moment van het besluit. Een prijsbeweging tussen het besluit en het versturen valt onder controle 9. Bij controle 6 geldt na winst de equity van de sessie als grens; in de Proof of Concept niet hoger dan de bovengrens.

**Wie bepaalt de limieten?** Volgens de expert "beide" (Bijlage B, 2.3): de gebruiker stelt de limieten in, en het systeem geeft standaardwaarden. Vaste bovengrenzen die de gebruiker niet kan verhogen, gelden alleen in de Proof of Concept. In de geïntegreerde Automated Trading-functionaliteit zijn er geen bovengrenzen: de gebruiker handelt met eigen geld op het eigen account, en net als bij handelen op Kraken zelf gelden alleen de minimale ordergroottes van Kraken (`ordermin` en `costmin`, 6.2.3). De standaardwaarden worden na de praktijktest (fase 6) geëvalueerd; die heeft nog geen order geplaatst, dus de standaardwaarden zijn niet bijgesteld.

| Limiet | Standaardwaarde | Bovengrens (alleen Proof of Concept) | Toelichting |
| ------ | --------------- | ------------------------------------- | ----------- |
| Maximaal bedrag per sessie | Gekozen door de gebruiker | € 250 | Begrenst de exposure. Wordt ook het startkapitaal van de schaduwsessie (6.6.2). |
| Maximaal bedrag per gebruiker (alle live sessies) | — | € 500 | Alleen in de Proof of Concept. In de geïntegreerde functionaliteit begrenst het saldo bij Kraken het totaal (controle 11). |
| Maximale ordergrootte | Bedrag sessie × positieallocatie | € 100 | Een order boven de bovengrens wijst op een fout in de berekening. |
| Orders per uur / per 24 uur | 3 × het hoogste aantal in de voorafgaande Paper Trading-sessie | 30 / 200 | Vangt *afwijkend gedrag* op (Bijlage B, 3.1): een strategie die veel vaker handelt dan in Paper Trading, gedraagt zich niet zoals getest. |
| Verlieslimiet per dag | 5% van het bedrag van de sessie | 10% | Zie hieronder. |
| Verlieslimiet per sessie | 15% van het bedrag van de sessie | 25% | Zie hieronder. |
| Prijscontrole | 2% afwijking | 2% | Vangt verkeerde of verouderde prijzen op. Na de praktijktest bijstellen op basis van de gemeten afwijkingen. |
| Spreadcontrole | 0,5% van de mid-prijs | 0,5% | Absolute grens in de eerste versie (zie hieronder). |

**Verlieslimiet.** De expert adviseert een verlieslimiet per dag én per sessie. Bij het bereiken wordt de sessie gepauzeerd en krijgt de gebruiker een melding (Bijlage B, 2.2). De limiet is een **percentage van het bedrag van de sessie**, omdat sessies verschillende bedragen hebben en één percentage dan voor iedere sessie hetzelfde betekent. De gebruiker ziet bij het instellen ook het bijbehorende bedrag in euro's. Het verlies wordt gemeten op de equity (gerealiseerd plus ongerealiseerd, gewaardeerd op de bid): per dag ten opzichte van de equity om 00:00 UTC, per sessie ten opzichte van het startbedrag. De berekening van de equity bestaat al (`SessionAnalytics`).

**Spreadcontrole.** Een vaste grens is volgens de expert lastig. Beter is een grens ten opzichte van de normale spread, bijvoorbeeld 3 × de mediaan van de afgelopen dag, met een absolute bovengrens (Bijlage B, 2.4). In zijn eigen prioritering zet de expert de relatieve grens echter bij de latere maatregelen (Bijlage B, 7.3). In de Proof of Concept en de geïntegreerde functionaliteit geldt daarom alleen de absolute grens. De relatieve grens (RISK-24) is niet gerealiseerd. De gegevens ervoor zijn er wel: de Market Data Service legt per minuut de gemiddelde en maximale spread vast, en Paper Trading gebruikt de mediane spread al als standaardinstelling.

#### 6.5.3 Automatisch pauzeren

**Pauzeren of sluiten?** Bij een technisch probleem is pauzeren genoeg (Bijlage B, 3.2). Ook bij uitval van de worker worden open posities niet direct gesloten (Bijlage B, 5.1). Een automatische pauze sluit daarom **nooit** posities. Posities worden alleen gesloten door een exit-signaal van de strategie, door het stoppen van de sessie of door de noodstop op niveau 2 (6.5.4). Het risico daarvan is dat een positie tijdens een pauze open blijft zonder exit-signaal. Daarom krijgt de gebruiker bij iedere pauze direct een melding (6.5.6).

**Opnieuw proberen of stoppen?** Volgens de expert hangt dat af van de fout: tijdelijke fouten kunnen opnieuw worden geprobeerd, fouten als onvoldoende saldo niet (Bijlage B, 3.3). Voor StratForge betekent dat:

- **Opvragen** (orderstatus, saldo, `TradeVolume`): bij een tijdelijke fout (`EService:Unavailable`, `EService:Busy`, time-out) maximaal drie keer opnieuw, met exponential backoff, zoals Kraken adviseert (Kraken, z.d.-s).
- **Versturen** (`AddOrder`): nooit automatisch opnieuw. Een onduidelijke uitkomst wordt afgehandeld volgens 6.4.3. Dit bevestigt de expert ook zelf (Bijlage B, 5.4).
- **Definitieve fouten** worden niet herhaald en tellen mee voor het pauzeren (tabel hieronder).

| Situatie | Actie | Na hoeveel keer |
| -------- | ----- | --------------- |
| Bid/ask ouder dan 30 seconden bij een candle close | Candle overslaan en loggen | — |
| Marktdata langer dan 5 minuten verouderd, of een gat in de candles | Sessie pauzeren | 1 |
| Order geweigerd (`rejected`) of niet geplaatst (`not_placed`) | Sessie pauzeren | 3 opeenvolgend |
| `EOrder:Insufficient funds` | Sessie pauzeren en reconciliatie starten. De Risk Manager heeft het saldo al gecontroleerd, dus de database en Kraken lopen uit elkaar. | 1 |
| Orderstatus na de deadline niet vast te stellen, omdat het opzoeken zelf mislukt (Bijlage B, 5.4) | Sessie pauzeren | 3 pogingen |
| Verschil bij de reconciliatie dat niet met een eigen order is te verklaren, of ieder verschil na een herstart (6.4.4) | Sessie pauzeren | 1 |
| Fout met de sleutel of de rechten (`EAPI:Invalid key`, `EAPI:Invalid signature`, `EGeneral:Permission denied`) | **Alle** live sessies van de gebruiker pauzeren | 1 |
| `EAPI:Rate limit exceeded` | Sessie pauzeren. Bij handelen op candle close hoort dit niet voor te komen (6.2.4). | 1 |
| Onbekende foutcode van de API | Sessie pauzeren | 1 |
| Verlieslimiet per dag of per sessie bereikt | Sessie pauzeren | 1 |
| Orderlimiet per uur of per 24 uur bereikt, of een order boven de maximale ordergrootte | Sessie pauzeren: de strategie gedraagt zich anders dan getest | 1 |
| Trading engine niet `online` | Geen orders, candles overslaan en loggen; geen pauze, omdat het geen fout van de sessie is | — |

**Hervatten.** Of een sessie vanzelf mag hervatten, hangt volgens de expert ook af van de fout (Bijlage B, 3.4). Automatisch hervatten staat echter bij de latere maatregelen (Bijlage B, 7.3). In de eerste versie hervat daarom **alleen de gebruiker**. Hervatten kan pas na een reconciliatie zonder verschillen, en vraagt net als het starten een recente 2FA-controle (AUTH-06). Automatisch hervatten van sessies die alleen door een tijdelijke technische oorzaak zijn gepauzeerd (verouderde marktdata, onderhoud bij Kraken), is niet gerealiseerd (RISK-23).

#### 6.5.4 Noodstop

De expert onderscheidt twee niveaus (Bijlage B, 4.1):

| Niveau | Wat er gebeurt |
| ------ | -------------- |
| 1. Stop | Alle live sessies van de gebruiker stoppen met nieuwe orders, en open orders worden geannuleerd. Posities blijven staan. |
| 2. Stop en afbouwen | Daarnaast verkoopt iedere sessie haar positie. |

**Alleen eigen orders en posities.** De noodstop annuleert orders met `CancelOrder` op de `cl_ord_id` van de eigen orders, en niet met `CancelAll`. `CancelAll` zou ook de orders annuleren die de gebruiker zelf op Kraken heeft geplaatst. Bij niveau 2 verkoopt iedere sessie alleen de hoeveelheid die zij zelf heeft gekocht (6.4.5).

**Geen schade door de noodstop.** Om te voorkomen dat de noodstop zelf schade aanricht, adviseert de expert om posities af te bouwen in plaats van in één keer te verkopen, en ook bij de noodstop de spread en de diepte te controleren (Bijlage B, 4.2). Slim afbouwen staat wel bij de latere maatregelen (Bijlage B, 7.3). In de eerste versie zijn de posities klein (6.5.2), zodat market impact verwaarloosbaar is. Daarom is gerealiseerd: één market order per sessie, met de spreadcontrole uit 6.5.2. Is de spread te groot, dan weigert de Risk Manager de verkoop, wordt dat in het activiteitenlog vastgelegd en probeert de worker het iedere minuut opnieuw. Gespreid afbouwen (RISK-25) en een knop om de verkoop te forceren zijn niet gerealiseerd.

**Een noodstop die altijd werkt.** De expert noemt dit als een van de drie maatregelen die zeker in de eerste versie moeten zitten (Bijlage B, 7.2). Daarvoor is van belang dat alleen de worker de API-sleutels kan gebruiken (6.3.6). De API kan zelf dus geen orders annuleren of posities verkopen. De opzet:

1. De API zet bij een noodstop in één databasetransactie een vlag voor de gebruiker en zet alle live sessies op `emergency_stopped`. Dit werkt ook als de worker niet draait.
2. De Risk Manager controleert deze vlag als eerste stap vóór iedere order (6.5.2). De worker controleert de vlag ook bij het opstarten, vóórdat sessies worden hersteld.
3. De worker leest de vlag binnen enkele seconden, annuleert de open orders en verkoopt bij niveau 2 de posities.
4. Draait de worker niet (6.5.5), dan meldt de frontend dat. De gebruiker ziet dan wat er zelf op Kraken kan worden gedaan: orders annuleren, verkopen en als laatste middel de API-sleutel intrekken. Een ingetrokken sleutel stopt StratForge altijd.

Een noodstop mag niet worden tegengehouden. Daarom vraagt de noodstop **geen** extra 2FA-controle, alleen een bevestiging; bij niveau 2 met een duidelijke vermelding dat er wordt verkocht. Na het opheffen van de noodstop, waarvoor wel een 2FA-controle nodig is, staan de sessies op gepauzeerd; ieder sessie wordt daarna apart hervat (6.5.3). De knop staat op de pagina Automated Trading. Het verloop staat in het sequentiediagram in 8.7.

**Noodstop voor het hele platform.** De expert vindt dit nodig, bijvoorbeeld bij een storing bij Kraken: alle sessies worden dan gepauzeerd (Bijlage B, 4.3). Ook dit staat bij de latere maatregelen (Bijlage B, 7.3). In de eerste versie volstaan twee eenvoudige voorzieningen: de worker verstuurt geen orders zolang Kraken niet `online` is (6.4.3), en een instelling `LIVE_TRADING_ENABLED` in de `.env` van de server, die de Risk Manager bij iedere order controleert.

#### 6.5.5 Uitval van de worker en beschermende orders

**Uitval opmerken.** Uitval van de worker moet binnen één candle worden opgemerkt, en liefst sneller (Bijlage B, 5.1). De worker schrijft daarom iedere 10 seconden een heartbeat (tijdstip) in de database. De API controleert die. Is de heartbeat ouder dan één candle, met een maximum van 60 seconden, dan krijgen gebruikers met een actieve live sessie een melding (6.5.6). De melding moet van de API komen en niet van de worker, omdat de worker dan juist niet draait. Daarnaast herstart systemd de worker automatisch (hoofdstuk 11).

**Open posities en orders.** Open posities worden bij uitval niet direct gesloten, maar de gebruiker krijgt wel direct een melding, en open orders worden geannuleerd (Bijlage B, 5.1). Dat annuleren kan zonder worker alleen met de dead man's switch van Kraken (`CancelAllOrdersAfter`, 6.4.3). Die heeft twee nadelen: hij annuleert alle orders op het account, ook die van de gebruiker zelf, en hij annuleert ook een beschermende stop-loss (hieronder). Omdat StratForge alleen market orders met een `deadline` verstuurt, staan er vrijwel nooit open orders. Bij het opstarten volgt daarom alleen de reconciliatie, die de status van iedere onafgeronde eigen order bij Kraken opvraagt; open orders worden niet apart geannuleerd. De dead man's switch is niet gerealiseerd en wordt pas nodig bij limit orders (AT-13).

**Beschermende stop-loss bij Kraken.** De expert raadt aan dit als optie aan te bieden, omdat het de positie ook beschermt als StratForge niet draait (Bijlage B, 5.2). Er zijn ook vier nadelen, die volgen uit 6.4:

- Een stop-loss is een open order. Dat botst met de regel dat een sessie geen nieuwe order verstuurt zolang een eerdere order niet is afgerond (ATN-12). Die regel moet dan een uitzondering krijgen.
- De stop-loss reserveert de munten (`hold_trade`, 6.4.4). Bij een exit-signaal moet de stop-loss eerst worden geannuleerd, anders weigert Kraken de verkoop wegens te weinig saldo, of wordt er twee keer verkocht.
- Een stop-loss wordt uitgevoerd als market order op het moment dat de prijs hard beweegt. Dat is precies het moment met de grootste spread en slippage (6.5.1).
- Hij werkt niet samen met de dead man's switch, die hem bij uitval zou annuleren.

De stop-loss is daarom niet gerealiseerd. Hij kan na de praktijktest als optie per sessie worden toegevoegd (RISK-21).

**Reconciliatie na een herstart.** De stand van Kraken wordt overgenomen, omdat dat is wat de gebruiker echt bezit, maar de sessie wordt daarna eerst gepauzeerd (Bijlage B, 5.3). Zie 6.4.4.

**Order met onbekende status.** Het advies van de expert komt overeen met 6.4.3: een eigen client order ID, opslaan met een status, niet opnieuw versturen na een time-out, eerst opzoeken (Bijlage B, 5.4). De expert noemt als mogelijkheid om de order na een wachttijd opnieuw te versturen óf het signaal te laten vervallen. StratForge laat het signaal vervallen (`not_placed`). Bij de volgende candle bepaalt de strategie opnieuw de doelpositie, zodat een gemiste order zonder risico op een dubbele order wordt aangevuld. Nieuw is het advies om na een aantal pogingen met een onduidelijke uitkomst te pauzeren; dat staat in 6.5.3.

#### 6.5.6 Meldingen en bevestiging vooraf

**Meldingen.** De expert adviseert meldingen schaars te houden, anders worden ze genegeerd (Bijlage B, 6.1). StratForge toont meldingen in de app; een melding die actie vraagt, wordt als zodanig gemarkeerd:

| Gebeurtenis | In de app | Vraagt actie |
| ----------- | :-------: | :----------: |
| Automatische pauze of stop (6.5.3) | ✓ | ✓ |
| Verlieslimiet bereikt | ✓ | ✓ |
| Noodstop geactiveerd (ook als bevestiging, bijvoorbeeld als iemand anders op het account zit) | ✓ | ✓ |
| Worker uitgevallen (6.5.5) | ✓ | ✓ |
| Verschil tussen database en Kraken | ✓ | ✓ |
| Order met onbekende status na meerdere pogingen | ✓ | ✓ |
| Fout met de API-sleutel of de rechten | ✓ | ✓ |
| Uitgevoerde order | ✓ | — |
| Order geweigerd door de Risk Manager, zonder pauze | ✓ | — |

De meldingen komen van een nieuw onderdeel, de **Notification Service** in de API (8.2). Ze staan in de app onder een meldingenicoon in de navigatiebalk. Meldingen per e-mail zijn bewust niet gebouwd.

**Bevestiging vooraf.** Vóór het starten van een live sessie moet de gebruiker zien en bevestigen (Bijlage B, 6.2):

- het bedrag van de sessie en het maximale verlies volgens de ingestelde limieten, in euro's;
- de kosten: het actuele fee-tarief (6.2.3), de round-trip kosten en de waarschuwingsgrens (6.5.1);
- de resultaten van de Paper Trading-sessie, met hun beperkingen, en de checklist uit 6.5.1;
- wat het systeem doet bij een storing: pauzeren zonder posities te sluiten (6.5.3);
- dat het om echt geld gaat, met een expliciete bevestiging.

Dit werkt ATN-06 en ATN-09 uit.

#### 6.5.7 Logging en monitoring

Bovenop de execution logs, gaten in de data en latency uit het vorige interview noemt de expert (Bijlage B, 6.3):

| Onderdeel | Uitwerking in StratForge |
| --------- | ------------------------ |
| Volledige orderlevenscyclus | Audit log (ATN-03): iedere statuswijziging uit 6.4.2 met tijdstip. |
| Ruwe API-verzoeken en antwoorden | Per verzoek het endpoint, de parameters en het antwoord, **zonder** de headers `API-Key` en `API-Sign` (ATN-02). |
| Uitkomsten van de reconciliatie | Tabel `reconciliation_runs` (8.4). |
| Metrics | Werkelijke slippage tegenover de verwachte, het verschil met de schaduwsessie, het percentage geweigerde orders, het geschatte gebruik van de rate limit (StratForge houdt de teller uit 6.2.4 zelf bij). |
| Tijd | Alle tijdstippen in UTC met milliseconden. De klok van de server wordt gesynchroniseerd met NTP, anders kloppen de latency-metingen niet. Naast de eigen tijdstippen worden ook de tijdstippen van Kraken opgeslagen. |

Gerealiseerd zijn het audit log (orderstatussen met tijdstippen en het activiteitenlog), het API-log (`exchange_api_log`), de tabel `reconciliation_runs`, en in de vergelijking met de schaduwsessie de slippage, het verschil per order en het aantal geweigerde orders. Een eigen teller voor het gebruik van de rate limit is niet gerealiseerd.

#### 6.5.8 Afbakening van de eerste versie

De expert noemt drie maatregelen die zeker in de eerste versie moeten zitten, en vier die kunnen wachten (Bijlage B, 7.2 en 7.3). De eerste versie omvat de Proof of Concept, de integratie en de praktijktest (fase 3 tot en met 6):

| Maatregel | Eerste versie | Later | Status |
| --------- | :--------------: | :---: | ------ |
| Harde limieten vóór iedere order (6.5.2) | ✓ | | Gerealiseerd |
| Client order ID's, nooit blind opnieuw versturen, pauzeren bij twijfel over de werkelijke stand (6.4.3, 6.5.3) | ✓ | | Gerealiseerd |
| Een noodstop die altijd werkt (6.5.4) | ✓ | | Gerealiseerd |
| Spreadcontrole met een absolute grens | ✓ | | Gerealiseerd |
| Spreadcontrole relatief aan de normale spread | | ✓ | Niet gerealiseerd |
| Posities slim afbouwen bij de noodstop | | ✓ | Niet gerealiseerd |
| Automatisch hervatten na een pauze | | ✓ | Niet gerealiseerd |
| Noodstop voor het hele platform (in de eerste versie: `LIVE_TRADING_ENABLED`) | | ✓ | Gerealiseerd als `LIVE_TRADING_ENABLED` |
| Beschermende stop-loss bij Kraken | | ✓ | Niet gerealiseerd |
| Dead man's switch | | ✓ (bij limit orders) | Niet gerealiseerd |

In de eerste versie geldt daarom een absolute spreadgrens, ook bij de noodstop. De relatieve spreadgrens (Bijlage B, 2.4) en het slim afbouwen (Bijlage B, 4.2) zijn niet gerealiseerd.

#### 6.5.9 Conclusie en vervolgonderzoek

| Vraag | Uitkomst |
| ----- | -------- |
| Wat is het grootste verschil met Paper Trading? | De kosten. Bij het hoogste tarief kost een round trip ongeveer 1,7%; alleen strategieën met weinig trades en een grote opbrengst per trade blijven live zinvol. De gebruiker ziet het bruto resultaat naast de kosten. |
| Wanneer mag een strategie live? | Bij voorkeur na minimaal 30 afgeronde trades in Paper Trading. Het aantal trades, de duur, het resultaat en de drawdown verschijnen als checklist met een expliciete bevestiging, omdat de steekproef te klein is voor een harde grens en strategieën op een lange timeframe anders maanden moeten wachten. |
| Welke limieten? | Elf controles vóór iedere order. De gebruiker stelt de limieten in; vaste bovengrenzen gelden alleen in de Proof of Concept, daarna alleen de minimale ordergroottes van Kraken. Verlieslimiet per dag en per sessie als percentage van het bedrag van de sessie. |
| Wanneer automatisch pauzeren? | Bij verouderde data, herhaalde weigeringen, een onverklaard verschil met Kraken, fouten met de sleutel, onbekende API-fouten, een bereikte limiet of afwijkend gedrag. Pauzeren sluit nooit posities. Alleen de gebruiker hervat. |
| Hoe werkt de noodstop? | Twee niveaus: stoppen, of stoppen en verkopen. Werkt via een vlag in de database, dus ook als de worker niet draait. Annuleert alleen eigen orders. |
| Wat bij uitval van de worker? | Heartbeat; de API meldt uitval binnen één candle (maximaal 60 seconden). Posities blijven staan. Na de herstart de stand van Kraken overnemen en pauzeren. |

**Aanbevolen bronnen.** De expert raadt een aantal bronnen aan (Bijlage B, 7.4). De eerste twee punten hieronder zijn uitgewerkt in 6.5.10 en het derde in 6.6.2. De bronnen over overfitting (het vierde punt) zijn nog niet geraadpleegd:

- MiFID II RTS 6 (Gedelegeerde Verordening (EU) 2017/589) en FIA, *Best Practices for Automated Trading Risk Controls and System Safeguards*: als checklist voor de controles vooraf, de noodstop en de monitoring. RTS 6 is juridisch niet van toepassing op StratForge.
- Het SEC-rapport over Knight Capital (2013): als casus om te controleren of de orderlimieten en de noodstop een vergelijkbare fout zouden hebben gestopt.
- Perold (1988), *The Implementation Shortfall*: als basis voor de vergelijking met de schaduwsessie. Uitgewerkt in 6.6.2.
- Bailey, Borwein, López de Prado en Zhu, *The Probability of Backtest Overfitting*; Bailey en López de Prado, *The Deflated Sharpe Ratio*; López de Prado, *Advances in Financial Machine Learning*: voor een latere, beter onderbouwde versie van de criteria om live te gaan (6.5.1).
- De Kraken-documentatie over `CancelAllOrdersAfter`, `cl_ord_id`, `validate`, rate limits en minimale ordergroottes is al verwerkt in 6.2 tot en met 6.4.

**Betekenis voor StratForge:** de risicobeheersing bouwt voort op de opzet uit 6.4. De belangrijkste toevoeging is de Risk Manager met elf controles vóór iedere order, en een vaste regel voor storingen: bij twijfel pauzeren, nooit automatisch posities sluiten, en alleen de gebruiker hervat. De noodstop werkt via de database, zodat hij niet afhankelijk is van de worker. De kosten verdienen extra aandacht: de fee hangt af van het volume van de gebruiker (6.2.3) en bepaalt voor een groot deel of een strategie live zinvol is. De weergave van kosten en break-even is vóór de live functionaliteit gebouwd, voor backtests en Paper Trading (fase 2b). De Risk Manager, de noodstop en de heartbeat zijn gebouwd in fase 4.

#### 6.5.10 Toetsing aan RTS 6, FIA en Knight Capital

**Methode:** Literature Study. De requirements RISK-01 tot en met RISK-25 en de maatregelen uit 6.5.2 tot en met 6.5.7 zijn vergeleken met drie bronnen die de expert aanbeveelt (Bijlage B, 7.4): MiFID II RTS 6 (Europese Commissie, 2017), de best practices van FIA (2024) en het besluit van de SEC over Knight Capital (SEC, 2013). RTS 6 geldt voor beleggingsondernemingen die algoritmisch handelen en is juridisch niet van toepassing op StratForge (6.5.9). De bronnen zijn daarom gebruikt als checklist: welke maatregelen noemen ze, en heeft StratForge die? Van RTS 6 is de tekst gebruikt die op legislation.gov.uk is gepubliceerd.

**De casus Knight Capital.** Op 1 augustus 2012 zette Knight nieuwe code voor zijn orderrouter SMARS op zeven van de acht servers. De nieuwe code hergebruikte een vlag die eerder de oude functie Power Peg aanzette. Op de achtste server stond Power Peg nog, en die server verwerkte 212 orders van klanten. In ongeveer 45 minuten verstuurde SMARS miljoenen orders, met "4 million executions in 154 stocks for more than 397 million shares". Knight verloor meer dan $ 460 miljoen. Vóór de opening van de beurs had een intern systeem 97 e-mails gestuurd met de melding "Power Peg disabled". Die waren niet als alarm bedoeld en werden niet gelezen. Tijdens het oplossen haalde Knight de nieuwe code van de zeven goede servers af, waardoor het probleem groter werd (SEC, 2013).

De SEC noemt onder meer deze tekortkomingen (SEC, 2013):

- geen controle die de orders die SMARS verlieten vergeleek met de orders die erin kwamen;
- geen grenzen voor het kapitaal die orders automatisch tegenhielden (alleen menselijke monitoring zonder automatische alarmen);
- geen procedure om SMARS te stoppen bij afwijkend gedrag;
- geen geschreven procedure voor het ontwikkelen en deployen van code, en geen tweede technicus die de deployment controleerde;
- oude code die op de productieservers bleef staan;
- geen procedure voor incidenten;
- geen controle op verouderde data.

**Vergelijking.**

| # | Maatregel | Bron | In StratForge | Uitkomst |
| - | --------- | ---- | ------------- | -------- |
| 1 | Prijsgrenzen: orders buiten een prijsbereik automatisch blokkeren | RTS 6 art. 15(1)(a); FIA 1.3 | Controle 9 (afwijking van de close van de signaalcandle) en 10 (spread) | Gedekt (RISK-04) |
| 2 | Maximale orderwaarde en ordergrootte | RTS 6 art. 15(1)(b) en (c); FIA 1.1 | Controle 5. Bij spot volgt de hoeveelheid uit het bedrag en de prijs. | Gedekt (RISK-02). FIA: "Systems should prevent orders from being placed in cases where no order size limits have been set for an instrument." Iedere live sessie krijgt bij de start limieten; zonder geldige limieten start de sessie niet. |
| 3 | Maximum aantal berichten | RTS 6 art. 15(1)(d); FIA 3.4 | Orders per uur en per 24 uur (controle 7); de rate limit van Kraken (6.2.4) | Gedekt. Volgens FIA mag een throttle een annulering nooit weigeren. De noodstop annuleert buiten de Risk Manager om. |
| 4 | Lopende orders tellen direct mee voor de limieten | RTS 6 art. 15(2); FIA 1.2: "both current positions and working orders should be evaluated" | Controle 6 | **Aangepast** in de Proof of Concept. Het maximum per gebruiker telde alleen de open posities. Nu telt ook het niet-uitgevoerde deel van de lopende kooporders van andere sessies mee. |
| 5 | Herhaalde automatische uitvoeringen begrenzen; daarna uit tot een bevoegd persoon hervat | RTS 6 art. 15(3); FIA 3.2 | Controle 7 pauzeert de sessie; alleen de gebruiker hervat (RISK-08) | Gedekt |
| 6 | Een geblokkeerde order alleen in uitzonderlijke gevallen en met toestemming alsnog versturen | RTS 6 art. 15(6) | Er is geen override; limieten kunnen alleen lager | Gedekt, strenger dan de bron |
| 7 | Marktdata controleren (tijd sinds de laatste update, spread, afwijking) en orders blokkeren | FIA 3.1; SEC (2013): geen controle op verouderde data | Controle 3, 9 en 10; pauze bij ontbrekende marktdata en bij een gat in de candles (6.5.3) | Gedekt |
| 8 | Kill switch: openstaande orders direct annuleren en nieuwe orders blokkeren | RTS 6 art. 12: "cancel immediately, as an emergency measure, any or all of its unexecuted orders"; FIA 1.5 | Noodstop met twee niveaus (RISK-09) | Gedekt. FIA noemt ook: bedienbaar los van de trading-applicatie (de vlag via de API, RISK-10), orders die het risico verlagen toestaan (niveau 2 verkoopt), en een waarschuwing vooraf (bevestiging met vermelding van de verkoop, 6.5.4). |
| 9 | Orders annuleren bij verbroken verbinding, en orders los van het systeem kunnen beheren | FIA 1.4 en 1.6 | Market orders met `deadline` (6.4.3); de gebruiker kan op de website van Kraken zelf annuleren | Gedekt voor market orders. Bij limit orders: `CancelAllOrdersAfter` (6.5.8). |
| 10 | Realtime monitoring met alarmen | RTS 6 art. 16: "Real-time alerts shall be generated within five seconds after the relevant event"; SEC (2013): 97 e-mails niet gelezen | Een melding ontstaat direct bij de gebeurtenis; meldingen die actie vragen zijn gemarkeerd; uitval van de worker binnen 60 seconden (RISK-11) | Grotendeels gedekt. Meldingen staan alleen in de app (RISK-13). Uitval van de worker wordt binnen 60 seconden gemeld en niet binnen vijf; zonder worker worden ook geen orders verstuurd. Meldingen worden per storing ontdubbeld, zodat een melding die actie vraagt niet tussen herhalingen verdwijnt. |
| 11 | Post-trade controles en reconciliatie met de exchange | RTS 6 art. 17; FIA 4.1 (drop copy) | De feed `executions` en de reconciliatie met vier controles (6.4.4) | Gedekt |
| 12 | Uitgaande orders vergelijken met wat het systeem heeft vastgelegd | SEC (2013): "a control to compare orders leaving SMARS with those that entered it" | Iedere order wordt opgeslagen vóór het versturen (ATN-11) | **Aangepast.** Een order bij Kraken met een UUID als `cl_ord_id` die niet in de database staat, telde als externe activiteit. Zo'n order kan alleen van StratForge komen. Nu pauzeert hij alle live sessies van de gebruiker (RISK-26). Orders zonder `cl_ord_id` of met een vrije tekst blijven externe activiteit. |
| 13 | Testen in een aparte omgeving, en een conformancetest met de exchange | RTS 6 art. 5 tot en met 7; FIA 5.1 | Testniveau 1 en 2 (6.6.1) | Gedekt, met een beperking: Kraken heeft voor spot geen testomgeving. De contracttests met `validate` vervangen de conformancetest. |
| 14 | Ingebruikname met vooraf vastgestelde grenzen | RTS 6 art. 8 | Bovengrenzen van de Proof of Concept (6.5.2), daarna een praktijktest met kleine bedragen (fase 6), één live sessie per paar, `LIVE_TRADING_ENABLED` | Gedekt |
| 15 | Geschreven deploymentprocedure, controle door een tweede persoon, wijzigingen vastleggen, geen oude code die via een hergebruikte vlag kan aangaan | SEC (2013); RTS 6 art. 5 | De worker legt de versie van zijn code vast in de heartbeat; de API start of hervat geen live sessie bij een andere versie. Wijzigingen staan in git | **Deels gedekt** (RISK-27). Een geschreven deploymentprocedure (RISK-28) en een controle door een tweede persoon zijn er niet; er is één ontwikkelaar. |
| 16 | Procedure bij incidenten en voor het gebruik van de noodstop | SEC (2013); RTS 6 art. 14 | De noodstop (6.5.4). De pagina Automated Trading en de wiki leggen uit wat de gebruiker zelf op Kraken kan doen als de worker niet draait | **Deels gedekt.** Een geschreven procedure voor incidenten (RISK-28) is niet gerealiseerd. |
| 17 | Jaarlijkse zelfbeoordeling, stresstest met twee keer het hoogste aantal berichten, penetratietest, toegangsbeheer, scheiding van handel en risicobeheer | RTS 6 art. 1, 9, 10 en 18 | 2FA, versleutelde sleutels zonder opnamerecht (6.3) | Niet voor de eerste versie op het eigen account. Opnieuw beoordelen bij uitbreiding naar andere gebruikers (fase 7). Een penetratietest valt onder de Security Test (6.3.7). |
| 18 | Self-match prevention en surveillance op marktmisbruik | FIA 3.5; RTS 6 art. 13 | Eén live sessie per paar (AT-15), alleen market orders | Niet van toepassing in de eerste versie; opnieuw beoordelen bij meerdere gebruikers |

**Zou de risicobeheersing de fout van Knight hebben gestopt?** Bij Knight leidden 212 orders van klanten tot miljoenen orders. In StratForge leidt een signaal tot hoogstens één order per sessie, en een nieuwe order volgt pas als de vorige is afgerond (ATN-12). Na 30 orders in een uur pauzeert de sessie (controle 7). Het bedrag van de sessie en de maximale ordergrootte die de gebruiker kiest, begrenzen het bedrag; in de Proof of Concept gelden daarnaast vaste bovengrenzen. Een fout die orders verstuurt zonder ze op te slaan, gaat wel langs de Risk Manager. Die fout vangt RISK-26 op bij de volgende reconciliatie, uiterlijk na 5 minuten (6.4.4). De andere oorzaak van Knight, een deployment die maar deels is gelukt, vangt RISK-27 op: bij een verschil in versie tussen API en worker start of hervat geen live sessie.

**Betekenis voor StratForge:** de controles vóór iedere order, de noodstop en de reconciliatie dekken de maatregelen uit RTS 6 en FIA die voor één gebruiker met kleine orders gelden. De toetsing leverde twee aanpassingen op die in fase 4 zijn gebouwd: lopende kooporders tellen in de Proof of Concept mee voor het maximum per gebruiker, en een onbekende order met een UUID als `cl_ord_id` pauzeert alle sessies. Van de twee open punten is dezelfde versie van API en worker (RISK-27) gerealiseerd. Een geschreven procedure voor incidenten en deployment (RISK-28) is niet gerealiseerd. De maatregelen voor een organisatie met meerdere gebruikers (zelfbeoordeling, stresstest, penetratietest) worden pas bij fase 7 relevant.

### 6.6 Testaanpak

Voor de spotmarkt van Kraken is geen aparte testomgeving (sandbox) gevonden. De documentatie noemt voor de Spot REST API alleen de productie-omgeving `api.kraken.com`. Voor het testen van strategieën verwijst Kraken naar paper trading in de eigen command line tool `kraken-cli` (Kraken, z.d.-j). Dat is vergelijkbaar met de Paper Trading van StratForge, maar geen testomgeving voor de koppeling.

Kraken biedt wel de parameter `validate` bij `AddOrder`: "If set to `true` the order will be validated only, it will not trade in the matching engine" (Kraken, z.d.-a).

Onderzochte vragen:

- Of de validatieoptie voldoende is om de koppeling te testen. *Uitkomst:* met `validate` kunnen de ondertekening van verzoeken, de rechten van de sleutel en de orderparameters (paar, volume, decimalen) zonder risico worden getest. De uitvoering zelf, de status-updates via `executions` en de reconciliatie kunnen alleen met echte orders worden getest.
- Hoe de koppeling met kleine bedragen kan worden getest, en wat de minimale ordergroottes daarvoor betekenen. *Uitkomst:* de minimale orderwaarde is € 0,45 en de minimale ordergrootte verschilt per munt (6.2.3). Een test met echte orders van een paar euro is dus mogelijk. Per trade kost dit maximaal 0,80% aan fees; het werkelijke tarief hangt af van het volume van de afgelopen 30 dagen (6.2.3).
- Hoe de resultaten van een Automated Trading-sessie kunnen worden vergeleken met een Paper Trading-sessie met dezelfde strategie. Dit is ook een manier om de realiteit van de Paper Trading-simulatie te valideren, zoals voorgesteld door de expert. *Uitkomst:* met een schaduwsessie (6.6.2).
- Welke situaties uit 6.4 op welk niveau moeten worden getest, en wanneer de praktijktest als geslaagd geldt (6.6.3 en 6.6.4).

**Methode:** Proof of Concept en Unit Tests met een nagebootste exchange (fake), op dezelfde manier als de bestaande tests voor Paper Trading. De testniveaus en scenario's zijn afgeleid uit de uitkomsten van 6.4.

#### 6.6.1 Testniveaus

Omdat er geen sandbox is, wordt in vier niveaus getest. Ieder niveau test wat het vorige niet kan, en alleen het laatste niveau kost geld.

| Niveau | Wat | Test | Kan niet testen |
| ------ | --- | ---- | --------------- |
| 1. Unit tests met een nagebootste exchange | Een `FakeKrakenVenue` die op commando iedere uitkomst uit 6.4 nabootst: bevestiging, weigering, time-out, gedeeltelijke uitvoering, gemiste uitvoering, verbroken WebSocket | De verwerking in StratForge: statussen, positie, saldo, reconciliatie, het voorkomen van dubbele orders | Of de nabootsing klopt met het echte gedrag van Kraken |
| 2. Contracttests met `validate` | Echte verzoeken naar `api.kraken.com` met `validate=true` en een sleutel zonder opnamerechten | Ondertekening, nonce, rechten van de sleutel, paarnamen, afronding op `lot_decimals`, formaat van `cl_ord_id`, `deadline` en `oflags` | Uitvoering, `executions`, reconciliatie |
| 3. Praktijktest met echte, kleine orders | Een live sessie via de geïntegreerde Automated Trading-functionaliteit op het eigen account van de ontwikkelaar (fase 6) | Het echte gedrag van Kraken, inclusief de open punten uit 6.4.7 | Gedrag bij grote orders en weinig liquiditeit |
| 4. Vergelijking met Paper Trading | Een schaduwsessie naast de live sessie (6.6.2) | Hoe realistisch de Paper Trading-simulatie is | — |

De bestaande Paper Trading-tests werken al met een nagebootste repository. Niveau 1 voegt daar een nagebootste exchange aan toe. Dat kan omdat de uitvoering na fase 2 achter de execution venue-interface zit (8.1): de tests gebruiken dan een `FakeKrakenVenue` in plaats van de `KrakenVenue`. De contracttests van niveau 2 draaien niet automatisch mee met de gewone tests, omdat ze een echte API-sleutel nodig hebben. Ze worden met de hand gestart vóór iedere wijziging aan de Kraken Trading Client.

#### 6.6.2 Vergelijking met Paper Trading: de schaduwsessie

Een live sessie achteraf vergelijken met een losse Paper Trading-sessie is lastig. De twee sessies lopen dan niet in dezelfde periode, of ze starten met een ander kapitaal. Daarom is een **schaduwsessie** gerealiseerd (AT-14, `live/shadow.py`). Bij het starten van een live sessie start StratForge automatisch een Paper Trading-sessie met dezelfde strategie, parameters, instellingen-snapshot en hetzelfde startkapitaal als het bedrag van de live sessie. De schaduwsessie volgt de live sessie: pauzeren, hervatten en stoppen gebeuren voor beide tegelijk. Bij een noodstop pauzeert de schaduwsessie en houdt zij haar positie. De schaduwsessie staat in de lijst van Paper Trading met de markering *Shadow* en een verwijzing naar de live sessie; de knoppen om haar zelf te beheren ontbreken daar.

Beide sessies worden door dezelfde listener bij dezelfde candle close uitgevoerd (`on_candle_completed`). Ze krijgen dus dezelfde candles en geven dezelfde signalen. Een verschil in resultaat komt daardoor alleen uit de uitvoering. Per candle en per handelspaar kunnen de order van de live sessie en de order van de schaduwsessie aan elkaar worden gekoppeld.

Per order wordt vergeleken:

| Maatstaf | Berekening | Wat het zegt |
| -------- | ---------- | ------------ |
| Prijsafwijking | Bij kopen (`avg_price` live − prijs schaduw) / prijs schaduw, bij verkopen andersom, in basispunten. Positief betekent dat de live sessie slechter uitkwam. | Of de aanname voor bid/ask en slippage in het fill model klopt |
| Implementation shortfall | Verschil tussen `avg_price` en de close van de signaalcandle (de prijs op het beslismoment), in basispunten (Bijlage B, 1.4) | Het totale effect van timing, spread en slippage ten opzichte van de prijs waarop de strategie besliste |
| Werkelijke slippage | Verschil tussen `avg_price` en de bid/ask op het moment van versturen, in basispunten | De slippage die in de instellingen zou moeten staan. Dit is de invoer om de instelling *slippage* te kalibreren |
| Fee-afwijking | Werkelijke fee (`fee` van Kraken) tegenover de fee volgens `CostModel` | Of de fee in de snapshot overeenkomt met het werkelijke tarief. Een afwijking ontstaat als de gebruiker tijdens de sessie een volumegrens passeert (6.2.3) |
| Volume-afwijking | Uitgevoerd volume live tegenover het volume van de schaduw | Afronding, gedeeltelijke uitvoering of te weinig saldo |
| Latency | Tijd van candle close tot versturen, en van versturen tot de eerste uitvoering (ATN-07) | Hoeveel de prijs kan bewegen tussen signaal en uitvoering |
| Ontbrekende orders | Orders van de schaduw zonder live order (`rejected`, `not_placed`, overgeslagen), met apart de orders die de Risk Manager heeft geweigerd (6.5.2) | Hoe vaak de live uitvoering faalt, en hoeveel de controles vooraf de strategie veranderen |

Over de hele sessie wordt het verschil tussen de equity curve van de live sessie en die van de schaduwsessie bijgehouden, als percentage van het startkapitaal. Dit verschil is het totale effect van alle afwijkingen hierboven.

**Onderbouwing: implementation shortfall.** Perold (1988) vergelijkt een papieren portefeuille, waarin iedere beslissing direct tegen de prijs op het beslismoment wordt uitgevoerd, met de werkelijke portefeuille. Het verschil in rendement noemt hij de implementation shortfall. Hij verdeelt het in uitvoeringskosten, het verschil tussen de uitvoeringsprijs en de prijs op het beslismoment voor de uitgevoerde hoeveelheid, en opportuniteitskosten, de koersbeweging op de hoeveelheid die niet is uitgevoerd (Perold, 1988). In StratForge is de close van de signaalcandle de prijs op het beslismoment. De implementation shortfall per order meet de uitvoeringskosten. De ontbrekende orders zijn de opportuniteitskosten. De schaduwsessie is geen papieren portefeuille in de zin van Perold, omdat zij zelf fees, spread en slippage simuleert. Het equity-verschil meet daarom hoeveel de werkelijke uitvoering afwijkt van de simulatie, en niet de volledige shortfall.

De berekening hergebruikt de bestaande onderdelen. Het fill model berekent de verwachte prijs al (AT-10). `SessionAnalytics` berekent de equity curve en metrics voor beide sessies, omdat die op de opgeslagen orders werken ongeacht of de orders gesimuleerd of echt zijn (hoofdstuk 7). Nieuw zijn alleen de koppeling tussen de twee sessies (`trading_sessions.shadow_of_session_id`, 8.4) en de vergelijking per order. In de frontend staat die in de sessiedetails van de live sessie, naast de bestaande grafieken (AT-14).

**Wat de vergelijking oplevert.** De expert stelde voor om Paper Trading te valideren met echte uitvoeringen (Bijlage A van het Paper Trading-onderzoek). De schaduwsessie doet dit zonder extra moeite voor de gebruiker. Is de gemiddelde werkelijke slippage structureel hoger dan de ingestelde slippage, dan zijn de resultaten van backtests en Paper Trading te optimistisch. StratForge toont dan het advies om de instelling te verhogen. Zo wordt de vergelijking ook een controle op ATN-10: resultaten uit Paper Trading worden niet als verwachting gepresenteerd, maar wel getoetst.

**Beperking.** In de praktijktest worden waarschijnlijk tientallen orders geplaatst, geen honderden. De vergelijking is daarom beschrijvend: per order en als gemiddelde, mediaan, 75e en 90e percentiel. De percentielen zijn op advies van de expert toegevoegd: signalen ontstaan vaak bij grote prijsbewegingen, wanneer de slippage hoger is dan gemiddeld (Bijlage B, 1.1). Een statistisch harde uitspraak over de slippage is met zo weinig orders niet mogelijk. Dit sluit aan bij de waarschuwing uit het expertinterview dat liquiditeit en market impact live sterk kunnen verschillen. Kleine orders zeggen weinig over het gedrag van grote orders.

#### 6.6.3 Testscenario's

De situaties uit 6.4 worden zo getest:

| # | Scenario | Niveau 1 (fake) | Niveau 3 (praktijktest) | Verwacht resultaat |
| - | -------- | :-------------: | :-------------------------: | ------------------ |
| 1 | Normale aankoop en verkoop | ✓ | ✓ | Order `filled`, positie gelijk aan `vol_exec`, fee in euro's |
| 2 | Gedeeltelijke uitvoering | ✓ | Als het voorkomt | Positie gelijk aan het uitgevoerde deel; volgende candle vult aan |
| 3 | Weigering door te weinig saldo | ✓ | ✓ (order groter dan saldo, Risk Manager tijdelijk uit) | Status `rejected`, geen positie, gelogd |
| 4 | Time-out, order wel geplaatst | ✓ | — | Status `unknown`, na de deadline gevonden, `filled` overgenomen, geen tweede order |
| 5 | Time-out, order niet geplaatst | ✓ | — | Status `not_placed`, geen tweede order |
| 6 | Worker gestopt tussen opslaan en versturen | ✓ | ✓ (proces stoppen met een breakpoint na de commit) | Na de herstart niet verstuurd, want het signaal is te oud: `not_placed`. Er hoeft niets te worden opgezocht, omdat de order nooit als verstuurd is gemarkeerd |
| 7 | Worker gestopt direct na het versturen | ✓ | ✓ | Na de herstart gevonden, uitvoering overgenomen |
| 8 | WebSocket verbroken tijdens de uitvoering | ✓ | ✓ (netwerk tijdelijk uit) | Na het opnieuw verbinden is de uitvoering verwerkt via de snapshot of `QueryOrders` |
| 9 | Gebruiker verkoopt zelf op Kraken | ✓ | ✓ | Reconciliatie ziet een tekort, sessie gepauzeerd, positie verlaagd |
| 10 | Gebruiker koopt zelf op Kraken | ✓ | ✓ | Externe activiteit gelogd, sessie loopt door |
| 11 | Trading engine in `maintenance` of `cancel_only` | ✓ | Als het voorkomt | Geen orders verstuurd, candle overgeslagen en gelogd |
| 12 | Nieuwe candle terwijl een order nog niet is afgerond | ✓ | — | Candle overgeslagen, geen tweede order |
| 13 | Tweede order met dezelfde `cl_ord_id` | — | ✓ (handmatig, eenmalig) | Vaststellen of Kraken weigert (6.4.7, punt 1) |
| 14 | Order boven een limiet uit 6.5.2 (grootte, bedrag, aantal, prijs, spread) | ✓ | ✓ (limiet tijdelijk laag zetten) | Order niet verstuurd, `order_rejected_risk` gelogd met de reden; bij de orderlimiet ook een pauze |
| 15 | Verlieslimiet bereikt | ✓ | Als het voorkomt | Sessie gepauzeerd, positie blijft staan, melding |
| 16 | Noodstop niveau 1 en 2 met draaiende worker | ✓ | ✓ | Geen nieuwe orders; alleen eigen orders geannuleerd; bij niveau 2 alleen de eigen positie verkocht |
| 17 | Noodstop terwijl de worker niet draait | ✓ | ✓ (worker stoppen) | Vlag staat in de database; na de herstart worden geen orders verstuurd en wordt de noodstop uitgevoerd |
| 18 | Worker valt uit | ✓ | ✓ (worker stoppen) | Melding vanuit de API binnen één candle (maximaal 60 seconden) |
| 19 | Drie opeenvolgende weigeringen, of een fout met de sleutel | ✓ | ✓ (sleutel bij Kraken tijdelijk intrekken) | Sessie, respectievelijk alle sessies van de gebruiker, gepauzeerd |

Scenario 4, 5 en 12 zijn met echte orders niet betrouwbaar op te wekken. Die worden alleen met de nagebootste exchange getest.

**Uitgevoerd:** ieder scenario behalve 13 heeft een test met de nagebootste exchange (fase 4). In de praktijktest is de WebSocket-verbinding twee keer verbroken en automatisch hersteld, met een reconciliatie zonder verschillen. Omdat er op dat moment geen order liep, dekt dit scenario 8 niet. De overige scenario's uit de kolom *Niveau 3* zijn niet uitgevoerd, omdat de praktijktest nog geen order heeft geplaatst.

#### 6.6.4 Opzet en succescriteria van de praktijktest

**Omvang:** de Proof of Concept bestaat uit fase 3 en 4 (hoofdstuk 10): de koppeling met Kraken en de order lifecycle met de risicobeheersing. Hij is alleen backend, plaatst geen echte orders en wordt getest met testniveau 1 en 2. Daarna wordt de backend in StratForge geïntegreerd en krijgt Automated Trading een eigen pagina (fase 5). De praktijktest met echte, kleine orders (fase 6, testniveau 3 en 4) gebruikt die geïntegreerde functionaliteit. Zo worden ook de pagina, de bevestigingsstap en de meldingen met echte orders getest.

**Opzet:** een strategie op één paar, met een timeframe van 1 minuut, gedurende 1 week op het eigen account van de ontwikkelaar. De ordergrootte ligt op ten minste twee keer het hoogste minimum van het paar (`costmin`, of `ordermin` × koers), zodat een koersdaling of afronding de order niet onder het minimum brengt. Bij een order van € 10 kost een aankoop plus een verkoop bij het hoogste tarief 2 × 0,80% = 1,6%, dus € 0,16 aan fees. Het volume van de praktijktest (tientallen orders van € 10) blijft ver onder de eerste volumegrens van $ 2.500, dus op een account zonder ander handelsvolume geldt dit hoogste tarief (6.2.3). De kosten van de praktijktest zitten daarom vooral in koersverlies en niet in fees. Het bedrag van de sessie en de verlieslimieten (6.5.2) begrenzen dat verlies.

**Timeframe van 1 minuut.** Volgens de expert valt een strategie op candles van 1 minuut bij deze fees in de praktijk af (6.5.1). Voor de praktijktest is dat geen bezwaar: het doel is het systeem te testen, niet winst te maken. Een korte timeframe levert in een week genoeg orders op om de order lifecycle, de reconciliatie en de schaduwsessie te testen. Er wordt dus verlies verwacht, ongeveer de fees plus de slippage per round trip. Voor de praktijktest wordt het advies uit 6.5.1 wel gevolgd: eerst minimaal 30 afgeronde trades in Paper Trading met dezelfde strategie. Bij een timeframe van 1 minuut is dat binnen een dag haalbaar.

**Succescriteria:**

| Criterium | Norm | Requirement |
| --------- | ---- | ----------- |
| Geen dubbele orders | 0 signalen met meer dan één order | ATN-01 |
| Iedere order afgerond | Iedere order eindigt binnen één reconciliatie-run in `filled`, `canceled`, `rejected` of `not_placed` | AT-06 |
| Herstel zonder handwerk | Scenario 6 tot en met 9 eindigen in een kloppende stand zonder handmatige aanpassing van de database | AT-07, ATN-04 |
| Audit log volledig | Iedere verstuurde order, bevestiging, uitvoering en fout staat met tijdstempel in het log | ATN-03 |
| Open punten beantwoord | De punten uit 6.4.7 zijn beantwoord en verwerkt | — |
| Risicobeheersing werkt | Scenario 14 tot en met 19 eindigen zoals verwacht; geen order buiten de limieten verstuurd | RISK-01 tot en met RISK-11 |
| Vergelijking beschikbaar | Prijs-, fee- en volume-afwijking per order en het equity-verschil met de schaduwsessie zijn zichtbaar in de sessiedetails | AT-10, AT-14 |

Voor de prijsafwijking wordt bewust geen norm gesteld. Met het kleine aantal orders is de uitkomst een meting en geen toets. De meting zou worden gebruikt om de standaardinstelling voor slippage bij te stellen.

**Status:** uitgevoerd is een test van begin tot eind in de browser, met de echte database en de worker op de server, zonder echte orders (`LIVE_TRADING_ENABLED` uit). Daarna is op 13 december 2026 om 16:43 de praktijktest gestart, met `LIVE_TRADING_ENABLED` aan:

| Onderdeel | Uitvoering |
| --------- | ---------- |
| Paar en timeframe | BTC/EUR, 15 minuten |
| Strategie | Rule-based: long bij een daling van 2,5%, positie sluiten bij een stijging van 2,5% |
| Bedrag | € 10, volledig ingezet per order |
| Fee | 0,80% taker fee, opgevraagd via `TradeVolume` |
| Limieten | Order € 10, 100 orders per uur, 200 per dag, verlies 5% per dag en 15% per sessie, spread 1%, prijsafwijking 2% |
| Schaduwsessie | Paper Trading-sessie #12 loopt mee |
| Checklist | Niet gehaald en expliciet bevestigd: 0 afgeronde trades in Paper Trading |

Tot en met 14 december 2026 zijn 91 candles geëvalueerd. Geen daarvan gaf een signaal, dus er is nog geen order geplaatst en er is geen uitvoering. In dezelfde periode zijn 274 reconciliaties met Kraken uitgevoerd (1 bij het opstarten, 2 na het opnieuw verbinden en 271 periodiek), allemaal zonder verschillen.

De uitvoering wijkt af van de opzet hierboven: een timeframe van 15 minuten in plaats van 1 minuut, een strategie die koopt na een daling in plaats van trend following, en geen 30 afgeronde trades in Paper Trading vooraf. Daardoor ontstaan minder signalen. De succescriteria die over orders gaan, zijn daarom nog niet getoetst.

**Betekenis voor StratForge:** zonder sandbox is er geen testomgeving die het hele traject dekt. Door de vier niveaus te combineren wordt toch ieder onderdeel getest: de verwerking in StratForge met een nagebootste exchange, het formaat van de verzoeken met `validate`, en het echte gedrag van Kraken met kleine orders. De schaduwsessie maakt van de praktijktest ook een validatie van Paper Trading. Dat is waardevol voor alle gebruikers, ook voor degenen die nooit live gaan.

### 6.7 Overzicht

| Onderwerp                         | Status | Prioriteit | Methode                                       |
| --------------------------------- | ------ | ---------- | --------------------------------------------- |
| Wet- en regelgeving (MiCA, AFM)   | Literatuur uitgevoerd (6.1.1–6.1.5); Expert Interview met een jurist en contact met Kraken bewust niet uitgevoerd | Must | Literature Study |
| Kraken-voorwaarden en margin      | Uitgevoerd (6.2.1–6.2.5) | Must | Available Product Analysis |
| Authenticatie                     | Uitgevoerd (6.3.1–6.3.5) | Must | Literature Study                      |
| Sleutelbeheer Kraken              | Uitgevoerd (6.3.6) | Must | Available Product Analysis |
| Security Test authenticatie       | Uitgevoerd (6.3.7) | Must | Security Test |
| Order lifecycle en reconciliatie  | Documentatie uitgevoerd (6.4.1–6.4.6); de tien punten uit 6.4.7 niet gecontroleerd, omdat de praktijktest nog geen order heeft geplaatst | Must | Available Product Analysis, Proof of Concept |
| Risicobeheersing                  | Interview uitgevoerd (6.5.1–6.5.9); toetsing aan RTS 6, FIA en Knight Capital uitgevoerd (6.5.10); Perold verwerkt in 6.6.2; bronnen over overfitting niet geraadpleegd | Must | Expert Interview, Requirements List, Literature Study |
| Testaanpak                        | Opzet uitgevoerd (6.6.1–6.6.4); niveau 1 en 2 uitgevoerd in fase 4; test in de browser zonder echte orders uitgevoerd; praktijktest (niveau 3 en 4) gestart op 13 december 2026, nog zonder order | Should | Proof of Concept, Unit Tests |

## 7. Hergebruik van bestaande componenten

Het belangrijkste architectuurprincipe uit het Paper Trading-onderzoek was *gedeelde strategie, gescheiden uitvoering*. Doordat dit principe is doorgevoerd, hoeft voor Automated Trading vooral het uitvoeringsdeel te worden vervangen. De strategie-uitvoering blijft hetzelfde.

| Bestaand component                                  | Huidige rol                                                                       | Rol bij Automated Trading                                                                                          |
| --------------------------------------------------- | --------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| Kraken WebSocket Client en Market Data Service      | Ontvangt live candles en bid/ask in de worker op de server                        | Ongewijzigd. Levert de candles waarop de strategie wordt uitgevoerd en de prijs voor controles vooraf.             |
| Strategy Module en `StrategyFactory`                | Strategieën en parameters                                                         | Ongewijzigd. Dezelfde opgeslagen strategie wordt uitgevoerd.                                                       |
| Execution Core: `signals`                           | Zet de strategie-uitkomst om naar een doelpositie (long, short of geen positie)   | Ongewijzigd.                                                                                                       |
| Execution Core: `Portfolio` en `CostModel`          | Berekent ordergrootte, fees en PnL                                                | Berekent de gewenste ordergrootte. De werkelijke uitvoering komt van de exchange.                                  |
| Execution Core: `fill_model`                        | Simuleert de uitvoering op bid/ask plus slippage                                  | Blijft in gebruik voor Paper Trading. Wordt gebruikt om vooraf de verwachte prijs te berekenen en achteraf te vergelijken met de werkelijke prijs. |
| `TradingSessionService.on_candle_completed`           | Voert bij iedere candle close de strategie uit voor actieve sessies               | Uitgebreid met live sessies en schaduwsessies. Dezelfde listener, dezelfde verwerking.                              |
| Candle claim (`trading_candle_executions`) en signal ID | Voorkomt dat één candle meerdere keren tot een order leidt                      | Ongewijzigd. Iedere order krijgt daarnaast een eigen UUID als order-ID bij Kraken (`cl_ord_id`), omdat één signaal bij pairs trading tot twee orders leidt en een handmatige exit geen signal ID heeft (6.4.1). Hiermee is een order na een storing terug te vinden en wordt hij niet twee keer geplaatst. |
| Row locks en `transaction()` in de repository       | Serialiseert de worker en de API                                                   | Ongewijzigd en nog belangrijker bij echte orders.                                                                  |
| `recover_sessions`                                  | Herstelt actieve sessies na een herstart                                          | Uitgebreid met reconciliatie: eerst de noodstopvlag, dan orders met status `pending` of `unknown` opzoeken en de werkelijke stand bij Kraken ophalen, daarna verder gaan (6.4.3, 6.4.4). |
| Sessiebeheer (pauzeren, hervatten, stoppen, Run again) | Beheert de levenscyclus van een sessie                                         | Hergebruikt. Stoppen sluit de positie met een echte order. *Run again* wordt *Ga live* vanaf een Paper Trading-sessie; een live sessie kan ook direct vanuit een strategie worden gestart. |
| Instellingen-snapshot per sessie (NFR-11)           | Legt fees, slippage en kapitaal vast bij de start                                 | Hergebruikt, aangevuld met de risicolimieten (6.5.2), het bedrag van de sessie en het werkelijke fee-tarief van de gebruiker uit `TradeVolume` (6.2.3). |
| Activiteitenlog (`trading_session_activity`)          | Logt starten, pauzeren, stoppen en fouten                                         | Is het audit log: iedere verstuurde order, bevestiging, weigering en automatische stop.                            |
| `SessionAnalytics` en aggregatie               | Equity curve, drawdown, metrics, gecombineerde portfolio                          | Hergebruikt. De berekening werkt op de opgeslagen orders, ongeacht of deze gesimuleerd of echt zijn.               |
| Frontend: Paper Trading-pagina                      | Wizard, sessielijst, sessiedetails, grafieken, orders met koppeling naar de grafiek | Hergebruikt op een eigen pagina Automated Trading, met een duidelijke markering van live sessies, een extra bevestigingsstap en de werkelijke uitvoeringsprijzen. Op de Paper Trading-pagina zijn *Ga live* en de markering van schaduwsessies toegevoegd. |
| Settings-pagina                                     | Fees, slippage, spread, sizing                                                    | Uitgebreid met de blokken voor account, 2FA en wachtwoord (8.6.4) en een verwijzing naar de pagina Automated Trading. Het koppelen van de sleutel staat op die pagina; de risicolimieten worden per sessie in de wizard ingesteld. |
| Unit tests met een nagebootste repository           | Testen de Paper Trading-keten                                                     | Uitgebreid met een nagebootste exchange voor alle orderuitkomsten.                                                 |

**Betekenis voor StratForge:** de keten van marktdata tot en met het bepalen van een order bestaat al en is getest. De nieuwe onderdelen zitten aan het einde van de keten: het daadwerkelijk versturen van de order, het verwerken van de reactie van de exchange en het bewaken van de risico's. Daarnaast was authenticatie nodig voor de hele applicatie; die is in fase 1 gebouwd.

## 8. Architectuur

Dit hoofdstuk beschrijft de architectuur zoals die is gerealiseerd. Het contextdiagram en het containerdiagram geven het overzicht.

![Contextdiagram StratForge na realisatie van Automated Trading](at-context-diagram.svg)

*De PlantUML-bron van dit diagram staat in [c4-context-v3.puml](../../../docs/c4/c4-context-v3.puml).*

![Containerdiagram StratForge na realisatie van Automated Trading](at-container-diagram.svg)

*De PlantUML-bron van dit diagram staat in [c4-container-v3.puml](../../../docs/c4/c4-container-v3.puml).*

### 8.1 Uitvoeringslaag als vervangbaar onderdeel

De `SessionExecutionService` combineerde het bepalen van een order met het simuleren van de uitvoering. In fase 2 is de uitvoering losgemaakt via een gemeenschappelijke interface, een **execution venue** (`modules/execution/venue.py`):

- **SimulatedVenue:** gebruikt `fill_model` en voert de order direct volledig uit. Wordt gebruikt voor Paper Trading en de schaduwsessie.
- **Live:** de `LiveExecutionService` legt de order vast met de status *pending*, zonder hem uit te voeren. De Order Manager in de worker controleert en verstuurt hem daarna naar Kraken. De uitvoering komt later binnen via de exchange.

Op basis van de modus van de sessie (`paper` of `live`) wordt de juiste uitvoering gekozen. Alle stappen daarvoor, zoals het uitvoeren van de strategie, het claimen van de candle en het berekenen van de ordergrootte, blijven hetzelfde. Dit is dezelfde gedachte als bij de gedeelde execution-kern voor backtesting en Paper Trading: *backtest, paper en live verschillen alleen nog in de uitvoeringsomgeving.*

### 8.2 Nieuwe componenten

| Component                    | Taak                                                                                                                                               | Gerealiseerd in |
| ---------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | --------------- |
| Kraken Trading Client        | Ondertekent private API-verzoeken en plaatst, volgt en annuleert orders via de Kraken REST- en geauthenticeerde WebSocket API (Kraken, z.d.-a; Kraken, z.d.-c). Voor de geauthenticeerde WebSocket API wordt eerst via de REST API een token opgevraagd (Kraken, z.d.-b). Houdt per sleutel een nonce-teller met een lock bij. | `live_trading/kraken/` |
| Order Manager                | Verstuurt opgeslagen orders na de controle door de Risk Manager, zoekt orders met een onbekende uitkomst op na de deadline, verkoopt de positie bij stoppen en voert de noodstop uit (6.4.3, 6.5.4). | `live_trading/live/orders.py` |
| Execution Listener           | Ontvangt orderupdates en uitvoeringen van Kraken via de feed `executions` (Kraken, z.d.-d) en werkt de order, positie en het saldo in de database bij. | `live_trading/live/listener.py`, `processing.py` |
| Risk Manager                 | Controleert iedere order vóór het versturen met de elf controles uit 6.5.2 en pauzeert sessies automatisch (6.5.3). | `live_trading/live/risk.py` |
| Notification Service         | Draait in de API. Toont meldingen in de app en markeert de meldingen die actie vragen (6.5.6). Controleert de heartbeat van de worker en meldt uitval (6.5.5). | `live_trading/notifications.py` |
| Reconciliation Service       | Vergelijkt de database met de orders, uitvoeringen, saldi en posities bij Kraken (6.4.4). | `live_trading/live/reconciliation.py` |
| Credential Service           | Controleert en versleutelt API-sleutels in de API; alleen de worker kan ze ontsleutelen (6.3.6). | `live_trading/credentials/` |
| Schaduwsessie                | Start, pauzeert en stopt de Paper Trading-sessie naast een live sessie, en vergelijkt per order (6.6.2). | `live_trading/live/shadow.py` |
| Authenticatie                | Inloggen van gebruikers en het koppelen van alle verzoeken aan een geverifieerde gebruiker, in plaats van een `user_id` in de header. Uitgewerkt in paragraaf 8.6. | `modules/auth` |

De Kraken Trading Client, de Order Manager, de Execution Listener, de Risk Manager en de Reconciliation Service draaien in de **Trading Worker** op de server (`run_live_trading.py`). Die heeft de Market Data Worker vervangen: één proces ontvangt de marktdata en voert Paper Trading en live trading uit, zodat paper sessies niet twee keer worden verwerkt. De worker draait onafhankelijk van de frontend. De backend (API) start en stopt sessies, maar verstuurt zelf geen orders. Opdrachten waarvoor de sleutel nodig is, zoals het fee-tarief en de reconciliatie vóór het hervatten, zet de API in de tabel `exchange_jobs`; de worker voert ze uit. Hierdoor zijn de API-sleutels alleen nodig in de worker.

### 8.3 Verloop van een signaal tot een echte order

1. Een candle sluit en de Market Data Service meldt dit aan de Trading Engine (bestaand).
2. De engine claimt de candle voor de sessie. Het ID van de claim is het signal ID (bestaand). Dit gebeurt voor de live sessie en, los daarvan, voor haar schaduwsessie.
3. De strategie wordt uitgevoerd en het signaal wordt omgezet naar een doelpositie (bestaand).
4. De ordergrootte wordt berekend met `Portfolio` en de instellingen van de sessie (bestaand). De schaduwsessie voert de order direct gesimuleerd uit.
5. **Nieuw:** de order van de live sessie wordt in dezelfde transactie als de candle claim opgeslagen met status *pending*, een eigen UUID als order-ID, de verwachte prijs en de close van de candle als referentieprijs.
6. **Nieuw:** de Order Manager laat de Risk Manager de order controleren met de elf controles uit 6.5.2.
7. **Nieuw:** het tijdstip van versturen en de `deadline` worden gecommit. Daarna wordt de order met `cl_ord_id`, `deadline` en `oflags=fciq` naar Kraken verstuurd (6.4.3).
8. **Nieuw:** de Execution Listener ontvangt de uitvoeringen en werkt de order, positie, trades en het saldo per uitvoering bij (6.4.2).
9. De equity curve, metrics en grafieken worden zoals bij Paper Trading berekend op basis van de opgeslagen orders (bestaand). Een order die na een gedeeltelijke uitvoering is geannuleerd of verlopen, telt mee met het uitgevoerde deel.

Wanneer de verbinding wegvalt tussen stap 7 en 8, krijgt de order de status `unknown` en wordt hij niet opnieuw verstuurd. Na de deadline wordt de order bij Kraken opgezocht op de eigen order-ID. Wordt hij gevonden, dan neemt StratForge de stand van Kraken over; zo niet, dan krijgt de order de status `not_placed` (6.4.3).

Het onderstaande sequentiediagram toont dit verloop. De geel gemarkeerde onderdelen zijn nieuw; de overige onderdelen bestonden al voor Paper Trading. De nummers in het diagram komen overeen met de stappen hierboven.

![Sequentiediagram: verloop van een signaal tot een echte order](at-sequence-signaal-order.svg)

*De PlantUML-bron van dit diagram staat in [sequence-signal-order.puml](../../../docs/c4/sequence-signal-order.puml).*

De reconciliatie (6.4.4) vergelijkt de stand in de database met Kraken. Het volgende diagram toont wanneer zij start, de vier controles en wat er bij een verschil gebeurt.

![Sequentiediagram: reconciliatie met Kraken](at-sequence-reconciliatie.svg)

*De PlantUML-bron van dit diagram staat in [sequence-reconciliation.puml](../../../docs/c4/sequence-reconciliation.puml).*

### 8.4 Database-uitbreiding

De bestaande tabellen zijn grotendeels hergebruikt. De uitbreidingen hieronder zijn gerealiseerd (migraties in `db/migrations`, 2026-12-07 tot en met 2026-12-12):

| Tabel / kolom                          | Doel                                                                                          |
| -------------------------------------- | --------------------------------------------------------------------------------------------- |
| `trading_sessions.mode`                  | `paper` of `live`. Paper en live sessies delen de tabellen; daarom zijn de tabellen `paper_*` hernoemd naar `trading_*` en de module `paper_trading` naar `trading`. |
| `trading_sessions.risk_limits`           | Vastgelegde risicolimieten per sessie (6.5.2), naast de bestaande instellingen-snapshot.      |
| `trading_sessions.status`                | Uitgebreid met `stopping` en `emergency_stopped`, met een reden bij een automatische pauze (`pause_reason`, 6.5.3, 6.5.4). |
| `trading_sessions.risk_state`            | Equity aan het begin van de UTC-dag, voor de verlieslimiet per dag (6.5.2).                    |
| `user_risk_settings` (nieuw)           | De noodstopvlag per gebruiker, met niveau en tijdstip (6.5.4). Het maximum per gebruiker uit de Proof of Concept is in de geïntegreerde functionaliteit vervallen (RISK-03). |
| `worker_heartbeat` (nieuw)             | Laatste teken van leven van de worker en de versie van zijn code, voor het opmerken van uitval (6.5.5) en RISK-27. |
| `notifications` (nieuw)                | Meldingen aan de gebruiker in de app, met de markering *vraagt actie*, een sleutel tegen dubbele meldingen en het tijdstip van lezen (6.5.6). |
| `exchange_api_log` (nieuw)             | Ruwe API-verzoeken en antwoorden, zonder sleutel en handtekening (6.5.7).                     |
| `trading_orders.exchange_order_id`       | Het order-ID van Kraken.                                                                      |
| `trading_orders.client_order_id`         | De eigen order-ID (UUID), uniek per order. Het bestaande `signal_id` blijft de koppeling naar de candle (6.4.1). |
| `trading_orders.deadline`                | De `deadline` die met de order is meegestuurd. Na een herstart is daarmee te bepalen of een order met status `unknown` kan worden opgezocht (6.4.3). |
| `trading_orders.expected_price`          | De verwachte prijs volgens het fill model op het moment van versturen, voor de vergelijking met de werkelijke prijs (AT-10). |
| `trading_orders.status`                  | Uitgebreid van `filled`/`rejected` naar de volledige order lifecycle: `pending`, `unknown`, `open`, `partially_filled`, `filled`, `canceled`, `expired`, `rejected`, `not_placed` (6.4.2). Daarbij `sent_at`, `acknowledged_at`, `finished_at`, `status_reason` en het aantal opzoekpogingen. |
| `trading_orders.leverage`, `reduce_only` | Margin orders voor short posities (6.2.2).                                                    |
| `trading_sessions.shadow_of_session_id`  | Koppelt een schaduwsessie aan de live sessie waarmee hij wordt vergeleken (6.6.2).            |
| `exchange_fills` (nieuw)               | Iedere (gedeeltelijke) uitvoering met prijs, hoeveelheid en werkelijke fee. In het Paper Trading-onderzoek was een `paper_fills`-tabel voorgesteld; voor echte orders is deze wel nodig. |
| `exchange_credentials` (nieuw)         | Versleutelde API-sleutel per gebruiker, met rechten en datum van koppeling.                   |
| `exchange_jobs` (nieuw)                | Opdrachten van de API aan de worker die de sleutel nodig hebben, zoals het fee-tarief en het valideren van een order (6.3.6). |
| `reconciliation_runs` (nieuw)          | Resultaat van iedere vergelijking met de exchange en eventuele verschillen.                   |
| `users` (uitbreiding)                  | Inloggegevens en instellingen voor tweestapsverificatie. Uitgewerkt in paragraaf 8.6.3.       |
| `refresh_tokens`, `recovery_codes`, `auth_events` (nieuw) | Sessies, herstelcodes en het logboek van inlogpogingen. Uitgewerkt in paragraaf 8.6.3. |

### 8.5 Frontend

Automated Trading heeft een eigen pagina (`LiveTradingPage.jsx`, `components/live`). De onderdelen van de Paper Trading-pagina (wizard, sessielijst, sessiedetails, grafieken) zijn daarop grotendeels hergebruikt. Gerealiseerd:

- Zonder gekoppeld account toont de pagina uitleg over het aanmaken van een API-sleutel bij Kraken, de benodigde rechten (6.3.6) en een link naar de API-instellingen van Kraken, met een formulier om de sleutel te koppelen.
- Een live sessie wordt gestart met dezelfde wizard als bij Paper Trading (strategie en handelspaar kiezen), of via *Ga live* vanuit een Paper Trading-sessie, op dezelfde manier als *Run again*. In beide gevallen volgt een extra stap met het gekoppelde account, het bedrag van de sessie, de risicolimieten (zonder bovengrenzen; alleen de minimale ordergroottes van Kraken, 6.5.2), het actuele fee-tarief met de round-trip kosten, de checklist uit 6.5.1 en een expliciete bevestiging door de gebruiker (6.5.6). Bij minder dan 30 afgeronde trades in Paper Trading staat er een waarschuwing.
- Bij backtests, Paper Trading- en live sessies worden het resultaat vóór en na kosten, de bruto-opbrengst per trade tegenover de round-trip kosten en de geschatte kosten per jaar getoond (6.5.1).
- Live sessies hebben een duidelijk afwijkende markering in de sessielijst en de sessiedetails.
- In de ordertabel worden de werkelijke uitvoeringsprijs, de werkelijke fee en het verschil met de verwachte prijs getoond.
- Een noodstopknop met twee niveaus: stoppen, of stoppen en de posities verkopen (6.5.4). De knop staat op de pagina Automated Trading en vraagt geen extra 2FA-controle. Draait de worker niet, dan staat erbij wat de gebruiker zelf op Kraken kan doen.
- Een melding op de pagina als de API en de worker een andere versie draaien (RISK-27).
- Op de Paper Trading-pagina de knop *Ga live* en de markering van schaduwsessies (6.6.2).
- Een pagina over Automated Trading in de wiki, en een verwijzing naar Automated Trading op de startpagina.
- Bij een gepauzeerde sessie staat de reden van de pauze. Hervatten kan pas na een reconciliatie zonder verschillen en met een recente 2FA-controle (6.5.3).
- Een meldingenoverzicht in de navigatiebalk (6.5.6).

### 8.6 Implementatie van authenticatie

Deze paragraaf beschrijft hoe de keuzes uit paragraaf 6.3 zijn gerealiseerd in de code van StratForge (FastAPI-backend, PostgreSQL en een React-frontend). De authenticatie is fase 1 van de implementatie (hoofdstuk 10) en is ook zonder Automated Trading waardevol.

#### 8.6.1 Verloop

**Registreren**

1. De gebruiker vult een e-mailadres en wachtwoord in.
2. De backend controleert de wachtwoordregels uit 6.3.2: minimaal 8 tekens, maximaal 128 tekens, geen herhalingen of reeksen (zoals `aaaa…` of `1234…`), niet gebaseerd op de naam, het e-mailadres of 'StratForge', en niet op de lijst van veelgebruikte wachtwoorden.
3. Het wachtwoord wordt gehasht met Argon2id en opgeslagen. De salt en de instellingen staan in de hash zelf.
4. De gebruiker moet direct daarna 2FA instellen (QR-code scannen, code bevestigen, herstelcodes opslaan). Pas dan opent de app.

**Inloggen**

1. De gebruiker stuurt een e-mailadres en wachtwoord naar `POST /auth/login`.
2. Een account dat 2FA nog niet heeft ingesteld (een ouder account) krijgt een sessie die alleen geldig is voor het instellen van 2FA, en moet dat eerst doen.
3. Met 2FA geeft de backend eerst een kortlevend `mfa_token` terug (5 minuten, alleen geldig voor `POST /auth/login/2fa`). Na een geldige TOTP-code of herstelcode volgen het access token en het refresh token.

**Gebruik**

1. De frontend stuurt bij ieder verzoek `Authorization: Bearer <access token>` mee.
2. Na 15 minuten, of na het herladen van de pagina, vraagt de frontend via `POST /auth/refresh` een nieuw access token op. Het refresh token in de cookie wordt daarbij vervangen door een nieuw token (rotation).
3. Wordt een al vervangen refresh token opnieuw gebruikt, dan is het waarschijnlijk gestolen. Alle refresh tokens van die inlogsessie worden dan ingetrokken en de gebruiker moet opnieuw inloggen (Mizrachi, 2026: "to prevent reuse").

**Gevoelige acties (step-up)**

1. Voor een gevoelige actie, zoals een live sessie starten of een Kraken-sleutel koppelen, vraagt de frontend om een 2FA-code.
2. Met `POST /auth/reauth` krijgt de gebruiker een access token met een nieuwe `mfa_at`.
3. De backend weigert de actie wanneer `mfa_at` ouder is dan 10 minuten.

**Uitloggen**

`POST /auth/logout` trekt het refresh token in en verwijdert de cookie. Het access token verloopt binnen 15 minuten vanzelf.

#### 8.6.2 Backend

De authenticatie is een nieuwe module volgens de bestaande opbouw van de backend:

| Onderdeel | Bestand | Taak |
| --------- | ------- | ---- |
| Router | `api/routers/AuthRouter.py` | De endpoints hieronder |
| Service | `modules/auth/services/auth_service.py` | Registreren, inloggen, tokens uitgeven, vervangen en intrekken |
| Service | `modules/auth/services/password_service.py` | Hashen en controleren met Argon2id, wachtwoordregels, blocklist |
| Service | `modules/auth/services/totp_service.py` | TOTP-secret aanmaken, versleutelen en codes controleren; herstelcodes |
| Repository | `modules/auth/repositories/auth_repo.py` | Tabellen uit 8.6.3 |
| Dependency | `api/dependencies/auth.py` | `get_current_user_id` (vereist een geslaagde 2FA-controle), `get_setup_user_id` (alleen voor het instellen van 2FA) en `require_recent_mfa` |

**Endpoints**

| Endpoint | Doel |
| -------- | ---- |
| `POST /auth/register` | Account aanmaken |
| `POST /auth/login` | Wachtwoord controleren. Geeft een `mfa_token` terug, of zonder ingestelde 2FA een sessie die alleen 2FA kan instellen |
| `POST /auth/login/2fa` | TOTP-code of herstelcode controleren, daarna tokens uitgeven |
| `POST /auth/refresh` | Nieuw access token op basis van de cookie, met rotation van het refresh token |
| `POST /auth/logout` | Refresh token intrekken |
| `GET /auth/me` | Gegevens van de ingelogde gebruiker, inclusief of 2FA aan staat |
| `POST /auth/2fa/setup` | Nieuw TOTP-secret en een `otpauth://`-link voor de QR-code |
| `POST /auth/2fa/enable` | Eerste code bevestigen; geeft eenmalig 10 herstelcodes terug |
| `POST /auth/2fa/recovery-codes` | Nieuwe herstelcodes met een geldige code; de oude codes vervallen |
| `POST /auth/reauth` | Step-up: nieuwe 2FA-code, nieuw access token met actuele `mfa_at` |
| `POST /auth/password` | Wachtwoord wijzigen met het huidige wachtwoord en een code in hetzelfde verzoek (step-up). Trekt alle andere sessies in. |

`GET /auth/me`, `POST /auth/2fa/setup` en `POST /auth/2fa/enable` accepteren ook een sessie zonder 2FA-controle. Alle andere endpoints, ook die van strategieën, backtests en Paper Trading, geven dan `403` met `two_factor_setup_required`. Het endpoint om 2FA uit te schakelen is vervallen, omdat 2FA verplicht is.

**Bibliotheken**

| Bibliotheek | Gebruik |
| ----------- | ------- |
| `argon2-cffi` | Argon2id-hashing. Voldoet met de standaardinstellingen aan het minimum van OWASP (z.d.-a), in lijn met het advies om geen eigen cryptografie te bouwen (Lukic, 2024) |
| `PyJWT` | Ondertekenen en controleren van de access tokens (HS256) |
| `pyotp` | TOTP-codes (30 seconden, 6 cijfers) |
| `cryptography` (Fernet) | Versleutelen van het TOTP-secret in de database (OWASP, z.d.-b), met de sleutel `TOTP_ENCRYPTION_KEY` uit `.env` |
| `segno` | QR-code voor de authenticator-app als SVG, op de server gemaakt; het secret gaat dus niet naar een externe QR-dienst |

**Configuratie en geheimen**

De geheimen `JWT_SECRET` en `TOTP_ENCRYPTION_KEY` staan in de bestaande `.env` van de backend (`src/tradingplatform/backend/.env`), net als `DATABASE_URL`. Dit bestand staat in `.gitignore` en komt dus niet in de repository. `JWT_SECRET` moet minimaal 32 tekens lang zijn en `TOTP_ENCRYPTION_KEY` moet een geldige Fernet-sleutel zijn. Ontbreekt een van beide, dan geeft de backend een duidelijke foutmelding zodra er een token wordt gemaakt of een 2FA-secret wordt versleuteld.

De geheimen zijn alleen nodig op de machine waarop de API (`main.py`) draait:

| Onderdeel | Benodigde variabelen |
| --------- | -------------------- |
| API (FastAPI) | `DATABASE_URL`, `JWT_SECRET`, `TOTP_ENCRYPTION_KEY`, `KRAKEN_KEY_PUBLIC_KEY_FILE`, optioneel `COOKIE_SECURE` |
| Trading Worker op de server | `DATABASE_URL`, `KRAKEN_KEY_PUBLIC_KEY_FILE`, `KRAKEN_KEY_PRIVATE_KEY_FILE`, `LIVE_TRADING_ENABLED`, optioneel `LOG_LEVEL` |
| Database (PostgreSQL) | Geen; de database leest geen `.env` |

De worker en de database hebben de geheimen voor de authenticatie niet nodig. De TOTP-secrets worden door de API versleuteld voordat ze in de database komen. Wie toegang krijgt tot de server of de database, kan ze daardoor niet ontsleutelen. Een geheim staat zo alleen op de plek waar het wordt gebruikt.

Bij het vervangen van de geheimen geldt:

- **Nieuwe `JWT_SECRET`:** alle uitgegeven access tokens worden ongeldig en gebruikers moeten opnieuw inloggen.
- **Nieuwe `TOTP_ENCRYPTION_KEY`:** de opgeslagen TOTP-secrets kunnen niet meer worden ontsleuteld en gebruikers moeten 2FA opnieuw instellen. Draait de API later ook op de server, dan wordt daarom dezelfde sleutel overgenomen in plaats van een nieuwe te genereren.
- **`COOKIE_SECURE`:** staat standaard aan, zodat het refresh-cookie alleen via HTTPS wordt verstuurd (AUTH-08, AUTH-11). Alleen bij lokaal testen via HTTP op een ander adres dan `localhost` wordt deze op `false` gezet.

**Inhoud van het access token**

| Claim | Betekenis |
| ----- | --------- |
| `sub` | ID van de gebruiker. Dit vervangt de `user_id` in headers, query-parameters en request bodies. |
| `iat`, `exp` | Tijdstip van uitgifte en vervaldatum (15 minuten) |
| `jti` | Uniek ID van het token, voor logging |
| `amr` | Gebruikte factoren, bijvoorbeeld `["pwd", "otp"]` |
| `mfa_at` | Tijdstip van de laatste 2FA-controle. Ontbreekt zolang 2FA nog niet is ingesteld; het token geeft dan alleen toegang tot het instellen van 2FA |

**Aanpassing van de bestaande routers**

Alle routers lazen de gebruiker met `user_id: int = Header(...)`, bijvoorbeeld in `PaperTradingRouter`, `StrategyRouter`, `BacktestRouter` en `SettingsRouter`. Dit is overal vervangen door een dependency die de gebruiker uit het gecontroleerde token haalt:

```python
@router.get("/paper-trading/sessions")
def get_paper_trading_sessions(user: CurrentUser = Depends(get_current_user)):
    return paper_trading_service.list_sessions(user.id)


@router.post("/paper-trading/sessions/{session_id}/go-live")
def go_live(session_id: int, user: CurrentUser = Depends(require_recent_mfa)):
    ...
```

`get_current_user` controleert de handtekening, de vervaldatum en het type van het token, zoals Mizrachi (2026) adviseert, en geeft anders `401 Unauthorized` terug. De services en repositories hoefden niet te veranderen, omdat ze al een `user_id` als parameter kregen. Wel is nagelopen of iedere query op een `id` ook op `user_id` filtert (6.3.5).

**Overige maatregelen**

- **Rate limiting:** maximaal 5 mislukte pogingen per account en 20 per IP-adres per 15 minuten op `/auth/login`, `/auth/login/2fa` en `/auth/reauth`, en 20 registraties per IP-adres per 15 minuten op `/auth/register`. Daarna volgt een tijdelijke blokkade (Mizrachi, 2026; OWASP, z.d.-b). De grens per IP-adres is hoger dan per account, zodat gebruikers achter hetzelfde netwerk (bijvoorbeeld op school) elkaar niet buitensluiten. De pogingen worden geteld in de tabel `auth_events`, zodat de blokkade ook na een herstart van de backend blijft gelden.
- **Blocklist:** de lijst met veelgebruikte wachtwoorden (`modules/auth/data/common_passwords.txt`) bevat algemene wachtwoorden van 8 tekens of langer, zoals `password1`, `wachtwoord123`, `password123456789` en toetsenbordreeksen. Kortere wachtwoorden worden al door de minimale lengte geweigerd. Openbare lijsten met gelekte wachtwoorden zijn bewust niet overgenomen, omdat ze ook namen en e-mailadressen van echte personen bevatten. Een uitbreiding is een controle via de Pwned Passwords-API, waarbij alleen de eerste vijf tekens van een hash worden verstuurd.
- **Statuscodes:** een fout wachtwoord of een foute code binnen een ingelogde sessie (wachtwoord wijzigen, herstelcodes vernieuwen) geeft `400` en niet `401`. De frontend vernieuwt bij `401` het access token en herhaalt het verzoek. Bij een foute code zou die dan twee keer meetellen voor de blokkade.
- **Foutmeldingen:** bij een fout e-mailadres of wachtwoord geeft de backend dezelfde melding, zodat niet kan worden achterhaald welke e-mailadressen een account hebben.
- **TOTP:** een code wordt maar één keer geaccepteerd. Naast de huidige periode wordt alleen de vorige periode toegestaan, voor een klein tijdsverschil (OWASP, z.d.-b).
- **HTTPS en CORS:** in productie hoort al het verkeer via HTTPS te lopen (Mizrachi, 2026). Er is geen productie-deployment: de API draait op de laptop van de ontwikkelaar (AUTH-11, niet gerealiseerd). `allow_credentials=True` staat aan in `main.py`; de lijst met toegestane origins is beperkt tot de eigen frontend.

**Trading Worker**

De worker gebruikt geen tokens van gebruikers, maar leest de actieve sessies met hun `user_id` uit de database. De sessies zijn via de API gestart door een ingelogde gebruiker. Ook na uitloggen blijven sessies doorlopen. De worker gebruikt geen code uit `modules/auth` en heeft daarom de geheimen voor de authenticatie niet nodig.

#### 8.6.3 Database

De bestaande tabel `users` bevat alleen `id` en `name`. Alle andere tabellen verwijzen al naar `users(id)`, dus deze verwijzingen blijven werken. Fase 1a staat in `db/migrations/2026-12-07_auth.sql`, fase 1b (de kolommen voor 2FA en de tabel `recovery_codes`) in `db/migrations/2026-12-07_auth_2fa.sql`.

```sql
-- Fase 1a
ALTER TABLE users
    ADD COLUMN email VARCHAR(254) UNIQUE,
    ADD COLUMN password_hash TEXT,
    ADD COLUMN created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ADD COLUMN last_login_at TIMESTAMPTZ;

CREATE TABLE refresh_tokens (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    family_id UUID NOT NULL,
    token_hash CHAR(64) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    replaced_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ
);

CREATE TABLE auth_events (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    email VARCHAR(254),
    event VARCHAR(40) NOT NULL,
    ip_address INET,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Fase 1b
ALTER TABLE users
    ADD COLUMN totp_secret_encrypted TEXT,
    ADD COLUMN totp_pending_secret_encrypted TEXT,
    ADD COLUMN totp_enabled_at TIMESTAMPTZ,
    ADD COLUMN totp_last_used_step BIGINT;

ALTER TABLE refresh_tokens
    ADD COLUMN mfa_verified_at TIMESTAMPTZ;

CREATE TABLE recovery_codes (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    code_hash TEXT NOT NULL,
    used_at TIMESTAMPTZ
);
```

Toelichting:

- **`password_hash`** bevat de volledige Argon2id-string, inclusief salt en instellingen. Zo kunnen de instellingen later worden verhoogd: bij de volgende succesvolle login wordt het wachtwoord opnieuw gehasht (Lukic, 2024).
- **`token_hash`** is een SHA-256-hash van het refresh token. Dit token is een willekeurige waarde van 256 bits en geen wachtwoord, dus een snelle hash is hier voldoende. Bij een datalek kunnen de tokens niet worden gebruikt.
- **`family_id`** groepeert alle refresh tokens van één inlogsessie. Zo kan de hele sessie worden ingetrokken als een vervangen token opnieuw wordt gebruikt.
- **`created_at` en `expires_at`:** bij iedere rotation krijgt het nieuwe token de `expires_at` van de inlogsessie (maximaal 24 uur). Het verloopt daarnaast 1 uur na zijn eigen `created_at`; omdat ieder gebruik een nieuw token oplevert, betekent dit: 1 uur zonder gebruik. Komt een vervangen token binnen 30 seconden terug, dan wordt dit gezien als twee tabbladen die tegelijk vernieuwen en blijft de sessie bestaan. Daarna geldt het als diefstal en wordt de hele inlogsessie ingetrokken.
- **`recovery_codes`** worden net als wachtwoorden met Argon2id gehasht.
- **`totp_pending_secret_encrypted`** bevat het secret tijdens het instellen. Pas na een juiste eerste code wordt het het echte secret. Zo staat 2FA nooit aan met een secret dat de gebruiker niet in de app heeft.
- **`totp_last_used_step`** is de laatst geaccepteerde periode van 30 seconden. Een code uit dezelfde of een eerdere periode wordt geweigerd, zodat een code maar één keer werkt (OWASP, z.d.-b).
- **`refresh_tokens.mfa_verified_at`** is het moment van de laatste 2FA-controle in deze inlogsessie. Bij iedere rotation gaat het mee, zodat ook een vernieuwd access token de claim `mfa_at` houdt. Step-up (`/auth/reauth`) werkt dit moment bij.
- **`auth_events`** logt registraties, inloggen, mislukte pogingen (met het opgegeven e-mailadres, ook als er geen account bij hoort), uitloggen, hergebruikte refresh tokens, 2FA en wachtwoordwijzigingen. Samen met het audit log van ATN-03 legt dit vast wie wat heeft gedaan.
- **Migratie:** bestaande gebruikers houden hun `id`, strategieën, backtests en sessies, maar hebben nog geen login. Met `scripts/create_user.py --claim-user-id 1` krijgt de bestaande testgebruiker een e-mailadres en wachtwoord. Dit gebeurt bewust via de command line en niet via het registratieformulier, zodat een willekeurige nieuwe gebruiker de gegevens van gebruiker 1 niet kan overnemen. Nieuwe registraties maken altijd een nieuwe gebruiker aan.

#### 8.6.4 Frontend

| Onderdeel | Wijziging |
| --------- | --------- |
| `App.jsx`, `main.jsx` | De regel `localStorage.setItem("user-id", "1")` is vervallen. `main.jsx` omringt de app met een `AuthProvider` (React context), die bij het opstarten `POST /auth/refresh` aanroept, en een `AuthGate`, die zonder login de `LoginPage` toont en zonder ingestelde 2FA de `TwoFactorSetupPage`. Pas daarna wordt de app geladen. Daarnaast toont `main.jsx` de `CookieNotice`: een melding rechtsonder die de app niet blokkeert. De header toont de naam van de gebruiker en een uitlogknop. |
| Nieuwe pagina's | `LoginPage` (met registreren), een 2FA-stap, de verplichte `TwoFactorSetupPage` en de cookiemelding `CookieNotice` (rechtsonder, weg te klikken met *OK*). Niet-ingelogde gebruikers worden naar `LoginPage` gestuurd. |
| `helpers/auth.js` (nieuw) | Bewaart het access token in het geheugen en bevat `apiFetch`: één fetch-functie voor de hele app. Voegt `Authorization: Bearer …` en `credentials: "include"` toe. Bij `401` wordt eenmalig het token vernieuwd en het verzoek herhaald. |
| `PaperTradePage.jsx`, `SlippageSensitivity.jsx`, `StrategyPage.jsx` | De `user-id`-header, de `?user_id=`-query-parameter en `user_id: 1` in de request body zijn vervallen. Alle verzoeken gaan via `apiFetch`. |
| `SettingsPage.jsx` (`components/AccountSettings.jsx`) | Drie nieuwe blokken bovenaan. *Account*: naam, e-mailadres en de uitlogknop. *Two-step verification*: 2FA instellen (QR-code, handmatige sleutel en bevestigingscode), herstelcodes eenmalig tonen met kopiëren en downloaden, en nieuwe herstelcodes maken. 2FA uitschakelen is niet mogelijk. *Change password*: huidig wachtwoord, nieuw wachtwoord en een code. |
| `LoginPage.jsx` | Na een juist wachtwoord volgt bij 2FA een tweede stap voor de code, met de optie een herstelcode te gebruiken. |
| Header / navigatie | Ongewijzigd: alleen het profielicoon, dat naar de Settings-pagina leidt. |

Er wordt niets met betrekking tot de identiteit van de gebruiker in de localStorage opgeslagen (OWASP, z.d.-c). Alleen het wegklikken van de cookiemelding staat erin.

#### 8.6.5 Testen

De bestaande unit tests met een nagebootste repository zijn uitgebreid met:

- het hashen en controleren van wachtwoorden en de wachtwoordregels;
- verlopen, gewijzigde of verkeerd ondertekende tokens (moeten `401` geven);
- rotation van refresh tokens, waarbij het hergebruik van een oud token de hele sessie intrekt;
- het eenmalige gebruik van TOTP-codes en herstelcodes;
- eigendom: gebruiker A krijgt `404` bij het opvragen of stoppen van een sessie of strategie van gebruiker B;
- rate limiting na 5 mislukte pogingen;
- een sessie zonder 2FA-controle krijgt `403` op alle endpoints behalve het instellen van 2FA.

Na de realisatie is een Security Test uitgevoerd (6.3.7).

### 8.7 Gebruikersflow

Paragraaf 8.3 beschrijft wat er in de worker gebeurt bij een signaal. Deze paragraaf beschrijft de gerealiseerde flow vanuit de gebruiker:

1. **Uitleg.** De gebruiker opent de Automated Trading-pagina. Zonder gekoppeld account toont de pagina hoe een API-sleutel bij Kraken wordt aangemaakt, welke rechten nodig zijn (6.3.6) en een link naar de API-instellingen van Kraken.
2. **Sleutel aanmaken.** Bij Kraken maakt de gebruiker een sleutel aan zonder opnamerechten en met een IP-beperking tot de server.
3. **Sleutel koppelen.** De gebruiker vult de sleutel in en bevestigt met een 2FA-code (AUTH-06). De API controleert de sleutel met `Balance` en `WithdrawInfo`, versleutelt hem en slaat hem op. Daarna zijn alleen de laatste vier tekens zichtbaar (6.3.6).
4. **Sessie starten.** De gebruiker kiest *Ga live* bij een Paper Trading-sessie, of kiest direct een strategie in de wizard. Na het instellen van het bedrag en de limieten volgt een bevestigingsscherm met de kosten op basis van het actuele fee-tarief (`TradeVolume`), de Paper Trading-resultaten, de checklist en, bij minder dan 30 afgeronde trades, een waarschuwing (6.5.1). Bij een strategie met short posities bevestigt de gebruiker apart het gebruik van margin (AT-12). De gebruiker bevestigt expliciet en met een 2FA-code. De API start geen sessie als de worker een andere versie draait (RISK-27). De sessie, de instellingen-snapshot, het mandaat (ATN-09) en de schaduwsessie worden opgeslagen.
5. **Sessie draait.** De worker voert de strategie uit zoals in 8.3. De frontend toont de status, orders en equity, net als bij Paper Trading.
6. **Pauzeren en hervatten.** Pauzeren stopt nieuwe orders; posities blijven staan. Hervatten vraagt een 2FA-code en gebeurt pas na een reconciliatie zonder verschillen (RISK-08).
7. **Stoppen.** De worker verkoopt de eigen positie van de sessie met één market order, na de spreadcontrole (een short wordt teruggekocht). De schaduwsessie stopt tegelijk.
8. **Prestaties bekijken.** Equity curve, metrics, kosten en de vergelijking met de schaduwsessie, berekend met `SessionAnalytics`.
9. **Noodstop.** Op ieder moment, zonder 2FA-controle, met twee niveaus (6.5.4).

![Sequentiediagram: gebruikersflow van Automated Trading](at-sequence-gebruikersflow.svg)

*De PlantUML-bron van dit diagram staat in [sequence-start-automatic-trading.puml](../../../docs/c4/sequence-start-automatic-trading.puml).*

De noodstop en de uitval van de worker staan in een apart diagram. Het laat zien dat de noodstop via de database werkt, ook als de worker niet draait, en hoe de API uitval van de worker meldt.

![Sequentiediagram: noodstop en uitval van de worker](at-sequence-noodstop.svg)

*De PlantUML-bron van dit diagram staat in [sequence-emergency-stop.puml](../../../docs/c4/sequence-emergency-stop.puml).*

**Meerdere strategieën op dezelfde munt.** Een Kraken-account heeft één saldo per munt. Een aparte portefeuille bij Kraken is niet nodig: StratForge houdt per sessie een eigen positie bij, de hoeveelheid die de sessie zelf heeft gekocht, en verkoopt bij een exit alleen die hoeveelheid (6.4.5). Sessies op verschillende handelsparen, zoals BTC/USD en ETH/USD, kunnen naast elkaar draaien. Ze delen het usd-saldo: iedere sessie gebruikt alleen het bedrag dat de gebruiker ervoor kiest (6.5.2), en controle 11 weigert een order als het saldo niet volstaat. Meerdere live sessies op hetzelfde handelspaar zijn niet toegestaan (AT-15): als de gebruiker zelf munten verkoopt, is bij een tekort niet te bepalen bij welke sessie het hoort. In een latere versie kan dit op twee manieren: een tekort pauzeert alle sessies op dat handelspaar, of iedere sessie krijgt een eigen subaccount bij Kraken. Of subaccounts hiervoor bruikbaar zijn, is niet gecontroleerd (6.4.7, punt 7).

## 9. Requirements

De requirements zijn opgesteld op basis van de analyse van de bestaande applicatie en het onderzoek uit hoofdstuk 6. Voor de prioritering wordt dezelfde indeling als in het Paper Trading-onderzoek gebruikt. De kolom *Status* geeft aan of een requirement is gerealiseerd. *Niet met echte orders getest* betekent dat de functionaliteit is gebouwd en getest met een nagebootste exchange en contracttests, maar niet met een echte order: de praktijktest (fase 6) loopt, maar heeft nog geen order geplaatst.

### 9.1 Functionele requirements

| ID    | Requirement                                                                                                            | Prioriteit | Status |
| ----- | ---------------------------------------------------------------------------------------------------------------------- | ---------- | ------ |
| AT-01 | Het systeem moet gebruikers laten inloggen en ieder verzoek koppelen aan een geverifieerde gebruiker. Uitgewerkt in 9.3. | Must       | Gerealiseerd |
| AT-02 | Het systeem moet een gebruiker een Kraken-account laten koppelen met een API-sleutel zonder opnamerechten.               | Must       | Gerealiseerd |
| AT-03 | Het systeem moet een live sessie kunnen starten met dezelfde strategie, parameters en instellingen als een Paper Trading-sessie. | Must | Gerealiseerd |
| AT-04 | Het systeem moet signalen van een live sessie omzetten naar echte market orders via Kraken.                            | Must       | Gerealiseerd; niet met echte orders getest |
| AT-05 | Het systeem moet iedere order vóór het versturen controleren op de risicolimieten van de sessie. Uitgewerkt in 9.4.    | Must       | Gerealiseerd |
| AT-06 | Het systeem moet de volledige order lifecycle verwerken, inclusief gedeeltelijke uitvoering en weigering.              | Must       | Gerealiseerd; niet met echte orders getest |
| AT-07 | Het systeem moet saldo en posities na een herstart en periodiek vergelijken met de werkelijke stand bij Kraken.         | Must       | Gerealiseerd; in de praktijktest uitgevoerd zonder verschillen, nog niet na een eigen order |
| AT-08 | Het systeem moet een noodstop bieden die alle live sessies stopt en open orders annuleert. Uitgewerkt in 9.4.          | Must       | Gerealiseerd |
| AT-09 | Het systeem moet een live sessie automatisch pauzeren bij verouderde marktdata, herhaalde fouten of een verschil bij de reconciliatie. Uitgewerkt in 9.4. | Must | Gerealiseerd |
| AT-10 | Het systeem moet de werkelijke uitvoeringsprijs en fee vergelijken met de verwachte prijs volgens het fill model.      | Should     | Gerealiseerd; niet met echte orders getest |
| AT-11 | Het systeem moet de gebruiker in de app informeren bij een uitgevoerde order, een weigering of een automatische stop. Uitgewerkt in 9.4 (RISK-13). | Should     | Gerealiseerd |
| AT-12 | Het systeem moet strategieën met short posities live uitvoeren via spot margin met `leverage` 2 en hooguit 1× blootstelling, de openings- en rollover fee meenemen in het kostenmodel, en de gebruiker het gebruik van margin apart laten bevestigen (6.2.2). | Should | Gerealiseerd; niet met echte orders getest |
| AT-13 | Het systeem moet limit orders kunnen gebruiken om kosten te verlagen.                                                  | Could      | Niet gerealiseerd |
| AT-14 | Het systeem moet bij iedere live sessie een schaduwsessie in Paper Trading uitvoeren en per order de prijs-, fee- en volume-afwijking en het equity-verschil tonen (6.6.2). | Should | Gerealiseerd |
| AT-15 | Het systeem moet per gebruiker maximaal één live sessie per handelspaar toestaan (6.4.5).                              | Must       | Gerealiseerd |

### 9.2 Niet-functionele requirements

| ID     | Requirement                                                                                                    | Prioriteit | Status |
| ------ | -------------------------------------------------------------------------------------------------------------- | ---------- | ------ |
| ATN-01 | Een signaal mag nooit tot meer dan één echte order leiden, ook niet na een storing of herstart.                | Must       | Gerealiseerd; niet met echte orders getest |
| ATN-02 | API-sleutels moeten versleuteld worden opgeslagen en mogen nooit naar de frontend of in logs terechtkomen.    | Must       | Gerealiseerd |
| ATN-03 | Iedere verstuurde order, bevestiging en fout moet met tijdstempel worden vastgelegd (audit log).              | Must       | Gerealiseerd |
| ATN-04 | De exchange is leidend: bij een verschil wordt de stand van Kraken overgenomen. Een verschil dat niet met een eigen order kan worden verklaard, pauzeert de sessie (6.4.4). | Must       | Gerealiseerd; niet met echte orders getest |
| ATN-05 | Orders worden alleen verstuurd door de worker op de server, niet door de API of de frontend.                   | Must       | Gerealiseerd |
| ATN-06 | De gebruiker moet vóór het starten de risico's, kosten en limieten te zien krijgen en expliciet bevestigen.   | Must       | Gerealiseerd |
| ATN-07 | Latency tussen candle close, het versturen van de order en de uitvoering moet worden gelogd (vervolg op NFR-09). | Should   | Gerealiseerd: tijdstippen van candle close, versturen, bevestiging en eerste uitvoering; latency in de schaduwvergelijking |
| ATN-08 | De rate limits van Kraken mogen niet worden overschreden, ook niet bij meerdere gebruikers.                   | Should     | Gerealiseerd: handelen op candle close en een pauze bij een rate-limitfout; geen eigen teller (6.5.7) |
| ATN-09 | De bevestiging waarmee de gebruiker een live sessie start (het mandaat voor automatische uitvoering), wordt met tijdstempel, strategie en limieten vastgelegd (6.1.3). | Must | Gerealiseerd |
| ATN-10 | Resultaten uit backtests en Paper Trading mogen niet worden gepresenteerd als verwachting voor live trading; bij iedere live sessie staat een risicowaarschuwing (6.1.3). | Must | Gerealiseerd |
| ATN-11 | Een order wordt opgeslagen vóórdat hij wordt verstuurd, en met een `deadline` verstuurd. Bij een onduidelijke uitkomst wordt hij nooit automatisch opnieuw verstuurd, maar na de deadline opgezocht op de eigen order-ID (6.4.3). | Must | Gerealiseerd |
| ATN-12 | Een sessie verstuurt geen nieuwe order zolang een eerdere order van die sessie nog niet is afgerond (6.4.2). | Must | Gerealiseerd |
| ATN-13 | De positie van een live sessie wordt bijgewerkt op basis van de uitvoeringen van Kraken, niet op basis van de verstuurde order (6.4.2). | Must | Gerealiseerd; niet met echte orders getest |

### 9.3 Requirements authenticatie

Deze requirements zijn het resultaat van het onderzoek in paragraaf 6.3 en werken AT-01 uit.

| ID      | Type | Requirement | Bron | Prioriteit | Status |
| ------- | ---- | ----------- | ---- | ---------- | ------ |
| AUTH-01 | F  | Het systeem moet gebruikers laten registreren en inloggen met een e-mailadres en wachtwoord. | 6.3.1 | Must | Gerealiseerd |
| AUTH-02 | F  | Het systeem moet wachtwoorden van minimaal 8 en maximaal 128 tekens accepteren, zonder samenstellingsregels, en wachtwoorden weigeren die voorkomen op een lijst van veelgebruikte of gelekte wachtwoorden. De ondergrens van 8 tekens geldt omdat 2FA verplicht is (AUTH-05). | NIST (2025); OWASP (2025) | Must | Gerealiseerd |
| AUTH-03 | NF | Wachtwoorden en herstelcodes moeten met Argon2id worden gehasht met minimaal 19 MiB geheugen, 2 iteraties en een parallelisme van 1, met een unieke salt per wachtwoord. | Lukic (2024); OWASP (z.d.-a) | Must | Gerealiseerd |
| AUTH-04 | F  | Het systeem moet gebruikers tweestapsverificatie met een authenticator-app (TOTP) laten instellen, en daarbij eenmalige herstelcodes geven. | Solomon (2026); OWASP (z.d.-b) | Must | Gerealiseerd |
| AUTH-05 | F  | Het systeem moet 2FA voor ieder account verplichten: zonder ingestelde 2FA is alleen het instellen ervan mogelijk, en 2FA kan niet worden uitgeschakeld. | NIST (2025); OWASP (2025) | Must | Gerealiseerd |
| AUTH-06 | F  | Het systeem moet bij gevoelige acties (Kraken-sleutel koppelen, live sessie starten, wachtwoord of e-mail wijzigen) opnieuw een 2FA-code vragen als de laatste controle ouder is dan 10 minuten. | OWASP (z.d.-b) | Must | Gerealiseerd voor sleutel koppelen, live sessie starten en hervatten, noodstop opheffen en wachtwoord wijzigen; e-mail wijzigen bestaat niet |
| AUTH-07 | NF | Access tokens moeten 15 minuten geldig zijn. Refresh tokens moeten bij ieder gebruik worden vervangen, maximaal 24 uur geldig zijn, na 1 uur zonder gebruik vervallen en bij uitloggen worden ingetrokken. | Mizrachi (2026); NIST (2025) | Must | Gerealiseerd |
| AUTH-08 | NF | Tokens mogen niet in de localStorage worden opgeslagen. Het refresh token staat in een `httpOnly`-, `Secure`- en `SameSite=Strict`-cookie. | OWASP (z.d.-c) | Must | Gerealiseerd |
| AUTH-09 | NF | De backend mag de gebruiker alleen bepalen op basis van een gecontroleerd token, en moet bij ieder object controleren of het van die gebruiker is. | Mizrachi (2026) | Must | Gerealiseerd |
| AUTH-10 | NF | Inlog-, 2FA- en step-up-endpoints moeten na 5 mislukte pogingen per account, of 20 per IP-adres, per 15 minuten tijdelijk worden geblokkeerd. | Mizrachi (2026); OWASP (z.d.-b) | Must | Gerealiseerd |
| AUTH-11 | NF | Al het verkeer tussen frontend en backend moet in productie via HTTPS lopen. | Mizrachi (2026) | Must | Niet gerealiseerd: geen productie-deployment; de API draait op de laptop van de ontwikkelaar |
| AUTH-12 | NF | Inloggen, mislukte pogingen, 2FA-wijzigingen en ingetrokken sessies moeten met tijdstempel worden gelogd. | 6.3.5, ATN-03 | Should | Gerealiseerd |
| AUTH-13 | F  | Het systeem moet passkeys (WebAuthn) aanbieden als phishing-bestendige tweede factor. | NIST (2025) | Could | Niet gerealiseerd |
| AUTH-14 | F  | Het systeem moet inloggen via een externe identity provider (OIDC), zoals Google, ondersteunen. | Mizrachi (2026) | Could | Niet gerealiseerd |
| AUTH-15 | F  | Het systeem moet de gebruiker bij het eerste bezoek met een melding die met één klik kan worden gesloten informeren over de functionele inlogcookie. Toestemming is niet nodig; de melding blokkeert de app niet. | Overheid.nl (2026) | Must | Gerealiseerd |

### 9.4 Requirements risicobeheersing

Deze requirements zijn het resultaat van het Expert Interview (6.5, Bijlage B) en werken AT-05, AT-08, AT-09 en AT-11 uit. De genoemde waarden zijn standaardwaarden; ze zijn niet geëvalueerd, omdat de praktijktest (fase 6) nog geen order heeft geplaatst. De bovengrenzen gelden alleen in de Proof of Concept. De prioriteit volgt de indeling van de expert in maatregelen voor de eerste versie en voor later (6.5.8).

| ID      | Type | Requirement | Bron | Prioriteit | Status |
| ------- | ---- | ----------- | ---- | ---------- | ------ |
| RISK-01 | F  | De Risk Manager moet iedere order vóór het versturen controleren met de elf controles uit 6.5.2, in de daar genoemde volgorde. Een geweigerde order wordt met de reden gelogd (`order_rejected_risk`). | B 2.1, 2.4, 7.2 | Must | Gerealiseerd |
| RISK-02 | F  | De gebruiker moet het maximale bedrag per sessie, de ordergrootte, het aantal orders per uur en per 24 uur en de verlieslimieten zelf kunnen instellen. In de Proof of Concept gelden vaste bovengrenzen die de gebruiker niet kan verhogen; in de geïntegreerde functionaliteit gelden alleen de minimale ordergroottes van Kraken (6.5.2). | B 2.3 | Must | Gerealiseerd |
| RISK-03 | F  | In de Proof of Concept moet het systeem een maximaal bedrag per gebruiker over alle live sessies samen afdwingen. Het niet-uitgevoerde deel van lopende kooporders telt mee. In de geïntegreerde functionaliteit is er geen maximum per gebruiker. | B 2.1; 6.5.10 | Must | Gerealiseerd in de Proof of Concept; vervallen in de geïntegreerde functionaliteit |
| RISK-04 | F  | Het systeem moet een order weigeren als de mid-prijs meer dan 2% afwijkt van de close van de signaalcandle, of als de spread groter is dan 0,5% van de mid-prijs. | B 2.1, 2.4 | Must | Gerealiseerd |
| RISK-05 | F  | Het systeem moet een verlieslimiet per dag en per sessie hanteren, als percentage van het bedrag van de sessie en gemeten op de equity. Bij het bereiken wordt de sessie gepauzeerd en krijgt de gebruiker een melding. | B 2.2 | Must | Gerealiseerd |
| RISK-06 | F  | Het systeem moet een live sessie automatisch pauzeren in de situaties uit de tabel in 6.5.3. Een fout met de sleutel of de rechten pauzeert alle live sessies van de gebruiker. | B 3.1, 3.3, 5.4 | Must | Gerealiseerd |
| RISK-07 | F  | Een automatische pauze mag nooit posities sluiten. | B 3.2, 5.1 | Must | Gerealiseerd |
| RISK-08 | F  | Een gepauzeerde sessie mag alleen door de gebruiker worden hervat, na een reconciliatie zonder verschillen en met een recente 2FA-controle. | B 3.4, 7.3; AUTH-06 | Must | Gerealiseerd |
| RISK-09 | F  | Het systeem moet een noodstop bieden met twee niveaus: (1) geen nieuwe orders en eigen open orders annuleren, (2) daarnaast de eigen posities verkopen. De noodstop annuleert alleen orders met een eigen `cl_ord_id` en vraagt geen extra 2FA-controle. | B 4.1, 4.2 | Must | Gerealiseerd |
| RISK-10 | NF | De noodstop moet ook werken als de worker niet draait: de vlag wordt door de API in de database gezet, en de worker controleert die vóór iedere order en bij het opstarten. | B 7.2 | Must | Gerealiseerd |
| RISK-11 | NF | Uitval van de worker moet binnen één candle, en uiterlijk binnen 60 seconden, door de API worden opgemerkt en gemeld. | B 5.1 | Must | Gerealiseerd |
| RISK-12 | F  | Bij een verschil na een herstart van de worker moet het systeem de stand van Kraken overnemen en de sessie pauzeren. | B 5.3 | Must | Gerealiseerd |
| RISK-13 | F  | Het systeem moet de gebeurtenissen uit de tabel in 6.5.6 in de app melden, en de meldingen die actie vragen als zodanig markeren. | B 6.1 | Should | Gerealiseerd (alleen in de app) |
| RISK-14 | F  | Vóór het starten van een live sessie moet de gebruiker het bedrag, het maximale verlies, het actuele fee-tarief, de round-trip kosten, de Paper Trading-resultaten met hun beperkingen en het gedrag bij storingen zien en expliciet bevestigen. | B 6.2; ATN-06 | Must | Gerealiseerd |
| RISK-15 | F  | Een live sessie moet via *Ga live* vanuit een Paper Trading-sessie of direct vanuit een strategie kunnen worden gestart. Bij minder dan 30 afgeronde trades in Paper Trading met dezelfde strategie toont het systeem een waarschuwing en vraagt het een expliciete bevestiging. | B 1.3 | Must | Gerealiseerd |
| RISK-16 | F  | Bij het starten van een live sessie moet het systeem een checklist tonen (minimaal 14 dagen, netto resultaat positief, drawdown binnen 1,5 × de backtest) en bij een niet gehaald criterium een expliciete bevestiging vragen. | B 1.3 | Should | Gerealiseerd |
| RISK-17 | F  | Het systeem moet bij backtests, Paper Trading en live sessies het resultaat vóór en na kosten, de bruto-opbrengst per trade tegenover de round-trip kosten, de geschatte kosten per jaar en een waarschuwing bij een opbrengst onder 2 × de round-trip kosten tonen. | B 1.2 | Should | Gerealiseerd |
| RISK-18 | F  | Het systeem moet bij het starten van een live sessie het actuele fee-tarief van de gebruiker opvragen via `TradeVolume` en vastleggen in de instellingen-snapshot van de live sessie en de schaduwsessie. | 6.2.3 | Must | Gerealiseerd |
| RISK-19 | NF | Het systeem moet ruwe API-verzoeken en antwoorden loggen zonder sleutel en handtekening, met alle tijdstippen in UTC met milliseconden, op een met NTP gesynchroniseerde server. | B 6.3; ATN-02 | Must | Gerealiseerd |
| RISK-20 | NF | Het systeem moet de slippage als verdeling (mediaan, 75e en 90e percentiel), het percentage geweigerde orders en het geschatte gebruik van de rate limit bijhouden. | B 1.1, 1.4, 6.3 | Should | Deels: slippage als verdeling en geweigerde orders in de schaduwvergelijking; geen teller voor de rate limit |
| RISK-21 | F  | Het systeem moet per sessie optioneel een beschermende stop-loss bij Kraken kunnen plaatsen. | B 5.2 | Could | Niet gerealiseerd |
| RISK-22 | F  | Het systeem moet een noodstop voor het hele platform bieden. In de eerste versie volstaat de instelling `LIVE_TRADING_ENABLED`. | B 4.3, 7.3 | Could | Gerealiseerd als `LIVE_TRADING_ENABLED` |
| RISK-23 | F  | Het systeem moet een sessie die alleen door een tijdelijke technische oorzaak is gepauzeerd, automatisch hervatten als de oorzaak weg is. | B 3.4, 7.3 | Could | Niet gerealiseerd |
| RISK-24 | F  | Het systeem moet de spreadgrens relatief aan de normale spread bepalen (3 × de mediaan van de afgelopen 24 uur), met een absolute bovengrens. | B 2.4, 7.3 | Could | Niet gerealiseerd |
| RISK-25 | F  | Het systeem moet posities bij een noodstop gespreid afbouwen in plaats van met één market order. | B 4.2, 7.3 | Could | Niet gerealiseerd |
| RISK-26 | F  | Een order bij Kraken met een UUID als `cl_ord_id` die niet in de database staat, moet alle live sessies van de gebruiker pauzeren. | 6.5.10 | Must | Gerealiseerd |
| RISK-27 | NF | De API en de worker moeten dezelfde versie draaien. De worker legt zijn versie vast in de heartbeat; bij een verschil start of hervat de API geen live sessie. Een bestaande vlag, status of instelling krijgt nooit een nieuwe betekenis. | 6.5.10 | Should | Gerealiseerd |
| RISK-28 | NF | Vóór de praktijktest (fase 6) moet er een geschreven logboek voor incidenten zijn: wanneer de noodstop wordt gebruikt, wat tijdens een incident niet wordt gedaan, en hoe een sessie daarna wordt hervat. | 6.5.10 | Should | Niet gerealiseerd |

*B x.y verwijst naar de vraag in Bijlage B.*

## 10. Implementatieaanpak

De implementatie wordt in fases uitgevoerd. Iedere fase kan afzonderlijk worden getest en levert een werkend geheel op. De eerste twee fases zijn ook zonder echte orders waardevol. Fase 3 en 4 vormen samen de **Proof of Concept**: de vraag is of de koppeling met Kraken werkt, en dat begint al bij het ondertekenen van verzoeken en het opvragen van het saldo. De Proof of Concept is alleen backend en plaatst geen echte orders; sessies worden gestart en beheerd via de API-endpoints, zonder eigen pagina. Daarna wordt de backend in StratForge geïntegreerd en krijgt Automated Trading een eigen pagina (fase 5). Echte orders worden pas geplaatst in de praktijktest (fase 6), via die geïntegreerde functionaliteit.

| Fase | Inhoud                                                                                                                                                   | Afhankelijk van onderzoek |
| ---- | -------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------- |
| 1a   | Authenticatie voor de hele applicatie: registreren, inloggen, JWT en refresh tokens, en het vervangen van de `user_id` in headers, query-parameters en request bodies door de gebruiker uit het token (8.6). **Gerealiseerd op 07 december 2026.** | 6.3 (uitgevoerd)          |
| 1b   | Tweestapsverificatie met TOTP, herstelcodes en step-up voor gevoelige acties (8.6). **Gerealiseerd op 07 december 2026.** De dependency `require_recent_mfa` staat klaar voor de live trading-endpoints in fase 3. Op 08 december 2026 is 2FA verplicht gemaakt voor ieder account, is de minimale wachtwoordlengte naar 8 tekens gegaan en is de cookiemelding toegevoegd. | 6.3 (uitgevoerd)          |
| 2    | Uitvoering loskoppelen via de execution venue-interface. Paper Trading gaat via de SimulatedVenue; het gedrag blijft hetzelfde en de bestaande tests blijven slagen. **Gerealiseerd op 08 december 2026** (`modules/execution/venue.py`). Een venue die `None` teruggeeft (order nog niet afgerond) laat de portfolio ongewijzigd, en een omkering opent pas een nieuwe positie als de sluitorder bekend is. | -                |
| 2b   | Kostenweergave bij backtests en Paper Trading: resultaat vóór en na kosten, bruto-opbrengst per trade tegenover de round-trip kosten, kosten per jaar en een waarschuwing (RISK-17). De standaard taker fee van 0% naar 0,80% zetten en vermelden dat dit het hoogste tarief is (6.2.3). Kan direct worden gebouwd, zonder live functionaliteit. **Gerealiseerd op 09 december 2026** (`modules/execution/costs.py`, `CostBreakdown.jsx`). Bestaande gebruikers houden hun opgeslagen fee; alleen de standaardwaarde is gewijzigd (migratie `2026-12-09_default_taker_fee.sql`). | 6.2.3, 6.5.1 (uitgevoerd) |
| 3    | *Proof of Concept, deel 1.* Kraken Trading Client, account koppelen en sleutelbeheer. Het actuele fee-tarief opvragen via `TradeVolume` (RISK-18). Orders alleen valideren, nog niet plaatsen. **Gerealiseerd op 10 december 2026** als apart project dat de backend hergebruikt (`eindproduct/automated_trading_poc`): Kraken Trading Client, controle van de rechten bij het koppelen, versleutelde opslag, opdrachten via `exchange_jobs`, API-log (RISK-19) en een command line tool. Getest met een nagebootste exchange (36 tests) en op 10 december 2026 met een echte sleutel: alle endpoints werken. | 6.2, 6.3.6                |
| 4    | *Proof of Concept, deel 2.* Order lifecycle, Execution Listener, Risk Manager (controles, automatisch pauzeren, noodstop), heartbeat, Notification Service en reconciliatie. Testen met de scenario's 1 tot en met 19 (6.6.3), met een nagebootste exchange (testniveau 1) en contracttests met `validate` (testniveau 2). Vóór de bouw worden RISK-01 tot en met RISK-25 getoetst aan RTS 6, de FIA-checklist en de casus Knight Capital (6.5.10). **Deel 4a en 4b gerealiseerd op 10 december 2026:** live sessies op de engine van Paper Trading (`mode = 'live'` in dezelfde tabellen), de order lifecycle (opslaan vóór versturen, nooit automatisch opnieuw versturen, opzoeken na de deadline), de Execution Listener op `executions` en het boeken van uitvoeringen. De tabellen en de gedeelde backend-module van Paper Trading hebben een neutrale naam gekregen (`trading_*`, `modules/trading`). Getest met een nagebootste exchange (39 tests) en op 10 december 2026 met de echte database en Kraken, zonder echte orders (`LIVE_TRADING_ENABLED` uit): sessie starten en weigeren, signaal naar order, pauzeren, hervatten, stoppen en herstart werken. **Deel 4c gerealiseerd op 10 december 2026:** de Risk Manager met de 11 controles vóór iedere order, limieten per sessie (lager te kiezen, nooit boven de bovengrens), automatisch pauzeren volgens 6.5.3 (ook bij een verlieslimiet of ontbrekende marktdata zonder order, en bij een gat in de candles) en de noodstop met twee niveaus. Getest met een nagebootste exchange (35 tests). **Deel 4d gerealiseerd op 10 december 2026:** de reconciliatie met de vier controles uit 6.4.4 (bij het opstarten, na het opnieuw verbinden, na iedere afgeronde order, iedere 5 minuten en vóór het hervatten), de heartbeat van de worker met een melding vanuit de API na 60 seconden, en de Notification Service met meldingen in de app. Meldingen die actie vragen zijn als zodanig gemarkeerd. Getest met een nagebootste exchange (23 tests). Externe stortingen en opnames worden nog niet apart herkend; een tekort komt via controle 3 naar voren. **Gerealiseerd op 10 december 2026:** de scenario's 1 tot en met 19 hebben ieder een test met de nagebootste exchange, behalve scenario 13, dat alleen met echte orders kan. Daarbij zijn het aanvullen van een gedeeltelijke uitvoering bij de volgende candle (scenario 2, 6.4.2) en de herstarts uit scenario 6 en 7 toegevoegd. De contracttests met `validate` (testniveau 2) zijn gebouwd als opdracht `contract` en op 10 december 2026 met een echte sleutel uitgevoerd: alle 17 controles slagen. Kraken accepteert de order zoals de worker hem opbouwt (UUID als `cl_ord_id`, `deadline`, `fciq`), en weigert een order onder het minimum, een verlopen deadline en een ongeldige `cl_ord_id`. De toetsing aan RTS 6, FIA en Knight Capital staat in 6.5.10; de twee aanpassingen daaruit zijn gebouwd. In totaal 150 tests. Hiermee is de Proof of Concept afgerond. | 6.4, 6.5 (uitgevoerd), 6.6; Literature Study (6.5.10, uitgevoerd) |
| 5    | *Integratie en frontend.* De backend uit de Proof of Concept wordt opgenomen in de backend van StratForge, met de worker als apart proces. Automated Trading krijgt een eigen pagina (8.5, 8.7): uitleg en het koppelen van de sleutel, starten via de wizard of *Ga live* met checklist, bevestigingsstap met kosten, limieten zonder bovengrenzen (alleen de minimale ordergroottes van Kraken, 6.5.2), noodstop met twee niveaus, meldingen en vergelijking met de verwachte prijs. Echte orders blijven uit (`LIVE_TRADING_ENABLED`). **Gerealiseerd op 11 december 2026:** de code van de Proof of Concept is overgenomen in `modules/live_trading`, met de router `/live-trading` in de API van StratForge; de Proof of Concept zelf is ongewijzigd gebleven. Eén worker (`run_live_trading.py`) voert Paper Trading en de live sessies uit op dezelfde verbinding voor marktdata. De vaste bovengrenzen zijn vervallen; de standaardwaarden zijn gebleven. Vóór het starten toont de API de kosten op het werkelijke fee-tarief, de standaardlimieten, de Paper Trading-resultaten en de checklist (`start-preview`). Een criterium dat niet is gehaald, moet expliciet worden bevestigd en wordt samen met de Paper Trading-sessie in het mandaat vastgelegd. De pagina Automated Trading bevat het koppelen van de sleutel, een wizard in drie stappen, *Ga live* vanuit Paper Trading, een 2FA-controle bij gevoelige acties, de noodstop, meldingen in de navigatiebalk en per order de afwijking van de verwachte prijs. Getest met 177 tests voor Automated Trading in de backend (338 in totaal). | 6.5.6, 8.5, 8.7 |
| 6    | *Praktijktest.* Echte, kleine orders via de geïntegreerde Automated Trading-functionaliteit op het eigen account van de ontwikkelaar, eerst voor rule-based strategieën op de spotmarkt (alleen long), met een schaduwsessie (6.6.4). Daarna volgen mean reversion, trend following en pairs trading met short posities via spot margin (6.2.2, AT-12). **Voorbereiding gerealiseerd op 11 december 2026:** alle strategy principles kunnen live starten. Een short wordt opgeslagen als margin order (`leverage` 2, sluiten met `reduce_only`), en pairs trading plaatst per poot een order. Daarnaast zijn gebouwd: controle 11 op de vrije marge (`TradeBalance`), reconciliatie van shorts met `OpenPositions`, het terugkopen van een short bij stoppen en bij de noodstop, de margin kosten in het kostenmodel van backtest, Paper Trading en live, en een aparte bevestiging van margin in de wizard en het mandaat. Getest met 38 tests met een nagebootste exchange; de contracttests met `validate` controleren nu ook de margin orders, `OpenPositions` en `TradeBalance`. **Gerealiseerd op 12 en 13 december 2026:** RISK-27 (de worker legt de versie van zijn code vast in de heartbeat; bij een andere versie start of hervat de API geen live sessie en toont de pagina een melding) en de schaduwsessie (AT-14): bij iedere live sessie start een Paper Trading-sessie met dezelfde instellingen, die pauzeert, hervat en stopt met de live sessie. De vergelijking per order en het equity-verschil staan in de sessiedetails, en de schaduwsessie staat met een markering in de lijst van Paper Trading. Daarnaast zijn bevinding 1 en 3 uit de Security Test opgelost (6.3.7). Getest met 431 tests in de backend. **Uitgevoerd:** een test van begin tot eind in de browser met de echte database en de worker op de server, zonder echte orders (`LIVE_TRADING_ENABLED` uit). **Praktijktest gestart op 13 december 2026:** een live sessie op BTC/EUR met € 10 en een schaduwsessie (6.6.4). Tot en met 14 december 2026 heeft de strategie geen signaal gegeven, dus is er nog geen order geplaatst; de 274 reconciliaties met Kraken gaven geen verschillen. **Niet uitgevoerd:** de strategie in Paper Trading met het werkelijke fee-tarief tot minimaal 30 afgeronde trades (RISK-15; bij de start bevestigd), het controleren van de punten uit 6.4.7 en het bijstellen van de standaardwaarden van de limieten, de spreadgrens en de slippage (6.5.2, 6.6.2). Een geschreven procedure voor incidenten en deployment (RISK-28) is niet gerealiseerd. | 6.1, 6.4.7, 6.6.4 |
| 7    | Uitbreiden naar andere gebruikers, afhankelijk van de juridische uitkomst. **Niet uitgevoerd.**          | 6.1, 6.2                  |

**Betekenis voor StratForge:** fase 1, 2 en 2b verbeteren ook de applicatie zonder echte orders. De Proof of Concept (fase 3 en 4) en de integratie in StratForge met een eigen pagina (fase 5) zijn gerealiseerd. Van fase 6 is de voorbereiding gerealiseerd, is de test in de browser zonder echte orders uitgevoerd en loopt de praktijktest sinds 13 december 2026, nog zonder order. De praktijktest vraagt volgens 6.1.5 geen vergunning, omdat de ontwikkelaar alleen op het eigen account handelt. Automated Trading kan pas breder worden ingezet als de praktijktest aan de succescriteria voldoet (6.6.4). Fase 7 is niet uitgevoerd en kan pas worden uitgevoerd na een Expert Interview, contact met Kraken en schriftelijke toestemming van Kraken (6.1.5, 6.2.1).
## 11. Risico's en aandachtspunten

| Risico                                                      | Gevolg                                              | Maatregel                                                                                     |
| ----------------------------------------------------------- | --------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| Dubbele order na een storing                                | Een te grote positie en onverwacht verlies          | Eigen UUID als order-ID, eerst opslaan en dan versturen met een `deadline`, nooit automatisch opnieuw versturen, na de deadline opzoeken (ATN-01, ATN-11) |
| Gelekte API-sleutel                                         | Ongewenste orders op het account van de gebruiker   | Versleutelde opslag, geen opnamerechten, sleutel alleen in de worker                         |
| Gestolen of geraden wachtwoord                              | Iemand anders logt in en start een live sessie      | Verplichte 2FA voor ieder account, step-up bij gevoelige acties, rate limiting, blocklist van gelekte wachtwoorden (AUTH-02, AUTH-05, AUTH-06, AUTH-10) |
| Gelekte database                                            | Wachtwoorden en sessies van gebruikers op straat    | Argon2id met salt, alleen hashes van refresh tokens en herstelcodes, versleuteld TOTP-secret (AUTH-03) |
| Gestolen token via XSS                                      | Verzoeken uit naam van de gebruiker                 | Geen tokens in localStorage, refresh token in `httpOnly`-cookie, access token 15 minuten geldig (AUTH-07, AUTH-08) |
| Telefoon met authenticator-app kwijt                        | Gebruiker kan niet meer inloggen                    | Eenmalige herstelcodes bij het instellen van 2FA (AUTH-04)                                    |
| Worker valt uit terwijl een positie open staat              | Positie wordt niet gesloten bij een exit-signaal    | Heartbeat met melding vanuit de API binnen één candle, automatische herstart (systemd), reconciliatie bij het opstarten en daarna pauzeren (RISK-11, RISK-12). Een stop-loss bij Kraken (RISK-21) is niet gerealiseerd |
| Verouderde of ontbrekende marktdata                         | Order op basis van een verkeerde prijs              | Geen orders bij quotes ouder dan de bestaande grens van 30 seconden; sessie pauzeren bij data die langer dan 5 minuten verouderd is of bij een gat in de candles (6.5.3) |
| Fout in de strategie of de ordergrootte, waardoor veel of te grote orders worden verstuurd | Groot verlies in korte tijd (vergelijk Knight Capital) | Maximale ordergrootte en bedrag per sessie (door de gebruiker gekozen; in de Proof of Concept met vaste bovengrenzen), maximaal aantal orders per uur en per dag, pauzeren bij overschrijding, pauzeren bij een onbekende eigen order (6.5.2, 6.5.10) |
| Kosten hoger dan verwacht                                   | Strategie is na kosten verliesgevend                | Werkelijk fee-tarief via `TradeVolume`, kostenweergave met break-even en waarschuwing (6.2.3, 6.5.1) |
| Noodstop werkt niet op het moment dat hij nodig is          | Verlies loopt door                                  | Noodstop via een vlag in de database, ook zonder worker; als laatste middel de sleutel bij Kraken intrekken (6.5.4) |
| Gebruiker handelt zelf op hetzelfde account                 | Database en exchange lopen uit elkaar               | Reconciliatie, de exchange is leidend, StratForge beheert alleen de eigen positie van de sessie, sessie pauzeren bij een tekort (6.4.4, 6.4.5) |
| Strategie gedraagt zich live anders dan in Paper Trading    | Verlies voor de gebruiker                           | Waarschuwing en expliciete bevestiging bij minder dan 30 trades in Paper Trading, checklist, verlieslimieten per dag en per sessie, schaduwsessie, duidelijke waarschuwingen (6.5.1, 6.5.2) |
| Vergunningplicht                                            | Functionaliteit mag niet worden aangeboden          | Automatisch handelen voor anderen is naar verwachting vergunningplichtig (6.1.5). Alleen voor eigen gebruik: de Proof of Concept en de praktijktest op het eigen account; echte orders staan uit (`LIVE_TRADING_ENABLED`) |

## 12. Conclusie

**Hoofdvraag.** Automated Trading kan verantwoord worden geïntegreerd binnen StratForge door de strategie-uitvoering van Paper Trading ongewijzigd te hergebruiken en alleen de uitvoeringslaag te vervangen. Dit is het principe *gedeelde strategie, gescheiden uitvoering* uit het Paper Trading-onderzoek. Een live sessie draait op dezelfde candles, met dezelfde engine en dezelfde candle claim als een Paper Trading-sessie. Alleen de order gaat, na een controle door de Risk Manager, naar Kraken in plaats van naar de simulatie. Daaromheen zijn vier voorzieningen nodig gebleken, en die zijn gerealiseerd: authenticatie met verplichte tweestapsverificatie, API-sleutels die alleen de worker kan gebruiken, een order lifecycle die een order eerst opslaat en nooit automatisch opnieuw verstuurt, en risicobeheersing met limieten, automatisch pauzeren, een noodstop en reconciliatie. *Verantwoord* betekent daarnaast dat StratForge echte orders alleen op het eigen account van de ontwikkelaar plaatst. Automatisch handelen voor andere gebruikers is naar verwachting vergunningplichtig.

**Deelvragen.**

1. *Hergebruik.* De realtime marktdata, de Strategy Module, de execution-kern, de candle claim, de row locks, het sessiebeheer, de instellingen-snapshot, het activiteitenlog, `SessionAnalytics` en de onderdelen van de Paper Trading-pagina zijn hergebruikt (hoofdstuk 7). Nieuw zijn alleen de onderdelen aan het einde van de keten: versturen, verwerken van de reactie van Kraken en bewaken van de risico's.
2. *Wettelijke en contractuele voorwaarden.* Het automatisch plaatsen van orders voor andere gebruikers is naar verwachting een vergunningplichtige cryptoactivadienst, waarschijnlijk portefeuillebeheer (EUR-Lex, 2023; ESMA, 2023; ESMA, 2025). De vergunning van Kraken dekt de dienst van StratForge niet vanzelf (Kraken, 2026d), en de voorwaarden van Kraken vragen schriftelijke toestemming voor een applicatie die voor anderen handelt (Kraken, 2026a). Voor het eigen account van de ontwikkelaar is geen vergunning nodig. Short posities gaan via spot margin, een dienst die in de EER niet gereguleerd is (Kraken, 2026a). Een Expert Interview met een jurist en contact met Kraken zijn bewust niet uitgevoerd.
3. *Veilige toegang.* Gebruikers loggen in met e-mail en wachtwoord, met kortlevende JWT access tokens en intrekbare refresh tokens in een `httpOnly`-cookie (Mizrachi, 2026; OWASP, z.d.-c). Wachtwoorden worden met Argon2id gehasht (Lukic, 2024; OWASP, z.d.-a), en tweestapsverificatie met een authenticator-app is verplicht (OWASP, z.d.-b), zodat een wachtwoord van minimaal 8 tekens volstaat (NIST, 2025; OWASP, 2025). De Kraken-sleutel heeft geen opnamerechten; dat wordt bij het koppelen gecontroleerd. De sleutel wordt asymmetrisch versleuteld, zodat alleen de worker hem kan gebruiken. De Security Test vond geen manier om de authenticatie te omzeilen; de bevindingen over de productie-deployment (security headers, reverse proxy) zijn niet gerealiseerd, omdat er geen productie-deployment is.
4. *Kraken API.* Nodig zijn `AddOrder` (met `cl_ord_id`, `deadline`, `oflags=fciq` en voor een short `leverage` of `reduce_only`), `CancelOrder`, `QueryOrders`, `OpenOrders` en `ClosedOrders`, `BalanceEx`, `TradeBalance`, `OpenPositions`, `TradeVolume`, `AssetPairs` en de WebSocket-feed `executions` (Kraken, z.d.-a; Kraken, z.d.-d). De beperkingen: er is geen testomgeving voor spot, alleen `validate`; er gelden minimale ordergroottes (€ 0,45 of $ 0,50); de taker fee is 0,80% bij weinig volume en daalt met het volume over 30 dagen (Kraken, z.d.-g); de rate limits zijn bij handelen op candle close geen knelpunt.
5. *Order lifecycle.* Een order wordt opgeslagen vóórdat hij wordt verstuurd, met een eigen UUID en een `deadline`. Bij een onduidelijke uitkomst wordt hij nooit automatisch opnieuw verstuurd, maar na de deadline opgezocht (Kraken, z.d.-a; Kraken, z.d.-s). De positie volgt uit de uitvoeringen van Kraken, en een reconciliatie met vier controles neemt bij een verschil de stand van Kraken over.
6. *Risicomaatregelen.* De Risk Manager controleert iedere order met elf controles op limieten die de gebruiker zelf instelt. Bij een storing of twijfel pauzeert een sessie zonder posities te sluiten, en alleen de gebruiker hervat, na een reconciliatie zonder verschillen. Een noodstop met twee niveaus werkt via de database, dus ook als de worker niet draait. De kosten bleken de belangrijkste factor; StratForge vraagt het werkelijke fee-tarief op en toont de kosten naast het bruto resultaat. Niet gerealiseerd zijn de maatregelen die de expert naar later verschoof (relatieve spreadgrens, gespreid afbouwen, automatisch hervatten, stop-loss bij Kraken) en een geschreven procedure voor incidenten.
7. *Testen zonder onnodig risico.* De testaanpak combineert een nagebootste exchange, contracttests met `validate`, kleine echte orders en een schaduwsessie in Paper Trading. De eerste twee niveaus zijn uitgevoerd (431 tests in de backend; de contracttests slagen met een echte sleutel), en de applicatie is van begin tot eind in de browser getest zonder echte orders. De praktijktest loopt sinds 13 december 2026 met € 10 op BTC/EUR en een schaduwsessie; de reconciliatie met Kraken werkt zonder verschillen, maar er is nog geen order geplaatst, dus de vergelijking met de schaduwsessie is nog niet beschikbaar.

**Gerealiseerd en niet gerealiseerd.** Fase 1 tot en met 5 zijn gerealiseerd: de authenticatie, de losse uitvoeringslaag, de kostenweergave, de Proof of Concept en de integratie in StratForge met een eigen pagina, voor alle vier de strategy principles en voor USD- en EUR-paren. Van fase 6 zijn de voorbereiding (shorts via margin, de schaduwsessie, de versiecontrole) en de test in de browser uitgevoerd, en de praktijktest is gestart. Niet uitgevoerd zijn een echte order, het controleren van de tien punten uit 6.4.7, het bijstellen van de standaardwaarden van de limieten en de slippage, het raadplegen van de bronnen over overfitting en fase 7.

**Advies.** De praktijktest loopt door tot er genoeg orders zijn om de succescriteria uit 6.6.4 te toetsen, eerst long en daarna short. Een strategie die vaker een signaal geeft, zoals de opzet uit 6.6.4 met een timeframe van 1 minuut, levert sneller orders op. De uitkomsten beantwoorden 6.4.7 en bepalen de standaardwaarden. Pas wanneer de praktijktest aan de succescriteria voldoet, de applicatie met HTTPS en security headers in productie draait en de juridische randvoorwaarden duidelijk zijn, kan Automated Trading aan andere gebruikers worden aangeboden.

## 13. Bronnen

Bailey, D. H., Borwein, J. M., López de Prado, M., & Zhu, Q. J. (2017, 4 april). The probability of backtest overfitting. *Journal of Computational Finance, 20*(4), 39–69. Geraadpleegd op 10 december 2026, van https://doi.org/10.21314/JCF.2016.322

Bailey, D. H., & López de Prado, M. (2014). The deflated Sharpe ratio: Correcting for selection bias, backtest overfitting, and non-normality. *The Journal of Portfolio Management, 40*(5), 94–107. Geraadpleegd op 10 december 2026, van https://doi.org/10.3905/jpm.2014.40.5.094

CMD Methods. (z.d.-a). *Expert interview*. https://cmdmethods.nl/cards/library/expert-interview

CMD Methods. (z.d.-b). *Literature study*. https://cmdmethods.nl/cards/library/literature-study

CMD Methods. (z.d.-c). *Proof of concept*. https://cmdmethods.nl/cards/workshop/proof-of-concept

CMD Methods. (z.d.-d). *Requirements list*. https://cmdmethods.nl/cards/stepping-stones/requirements-list

EUR-Lex. (2023, 31 mei). *Verordening (EU) 2023/1114 van het Europees Parlement en de Raad van 31 mei 2023 betreffende markten in cryptoactiva (MiCA)*. Geraadpleegd op 8 december 2026, van https://eur-lex.europa.eu/eli/reg/2023/1114/oj

European Securities and Markets Authority [ESMA]. (2023, 30 maart). *Supervisory briefing on supervisory expectations in relation to firms offering copy trading services* (ESMA35-42-1428). Geraadpleegd op 8 december 2026, van https://www.esma.europa.eu/sites/default/files/2023-03/ESMA35-42-1428_Supervisory_Briefing_on_Copy_Trading.pdf

European Securities and Markets Authority [ESMA]. (2025, 7 april). *Questions and answers: ESMA_QA_2463 – Autotrading (MiCA)*. Geraadpleegd op 8 december 2026, van https://www.esma.europa.eu/publications-data/questions-answers/2463

Europese Commissie. (2017). *Gedelegeerde Verordening (EU) 2017/589 van 19 juli 2016 tot aanvulling van Richtlijn 2014/65/EU met technische reguleringsnormen voor de organisatorische eisen voor beleggingsondernemingen die zich met algoritmische handel bezighouden (RTS 6)*. Geraadpleegd op 10 december 2026, van https://www.legislation.gov.uk/eur/2017/589/contents

FIA. (2024, juli). *Best practices for automated trading risk controls and system safeguards*. Geraadpleegd op 10 december 2026, van https://fia.org/sites/default/files/2024-07/FIA_WP_AUTOMATED%20TRADING%20RISK%20CONTROLS_FINAL_0.pdf

ICT Research Methods. (z.d.-a). *Available product analysis*. https://ictresearchmethods.nl/library/available-product-analysis/

ICT Research Methods. (z.d.-b). *Security test*. https://ictresearchmethods.nl/lab/security-test/

Kraken. (z.d.-a). *Spot REST API – Add Order*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/rest-api/add-order

Kraken. (z.d.-b). *Spot REST API – Get WebSockets Token*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/rest-api/get-websockets-token

Kraken. (z.d.-c). *Spot WebSocket API v2 – add_order*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/websocket-v2/add_order

Kraken. (z.d.-d). *Spot WebSocket API v2 – executions*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/websocket-v2/executions

Kraken. (z.d.-e). *Kraken Broker Program | API-partner voor Spot, Futures & xStocks*. Geraadpleegd op 8 december 2026, van https://www.kraken.com/institutions/api-partner

Kraken. (z.d.-f). *Crypto margin trading*. Geraadpleegd op 8 december 2026, van https://www.kraken.com/features/margin-trading

Kraken. (z.d.-g). *Kosten Kraken Pro: spot, futures, stablecoins, marge, xStocks*. Geraadpleegd op 9 december 2026, van https://www.kraken.com/pro/fees

Kraken. (z.d.-h). *Spot REST rate limits*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/guides/spot-rest-ratelimits

Kraken. (z.d.-i). *Get tradable asset pairs*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/rest-api/get-tradable-asset-pairs

Kraken. (z.d.-j). *Start building with Kraken*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/

Kraken. (z.d.-k). *Spot REST API – Get Open Orders*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/rest-api/get-open-orders

Kraken. (z.d.-l). *Spot REST API – Get Closed Orders*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/rest-api/get-closed-orders

Kraken. (z.d.-m). *Spot REST API – Query Orders Info*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/rest-api/get-orders-info

Kraken. (z.d.-n). *Spot REST API – Cancel Order*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/rest-api/cancel-order

Kraken. (z.d.-o). *Spot REST API – Cancel All Orders After X*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/rest-api/cancel-all-orders-after

Kraken. (z.d.-p). *Spot REST API – Get Trades History*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/rest-api/get-trade-history

Kraken. (z.d.-q). *Spot REST API – Get Extended Balance*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/rest-api/get-extended-balance

Kraken. (z.d.-r). *Spot REST authentication*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/guides/spot-rest-auth

Kraken. (z.d.-s). *Spot API errors*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/guides/spot-errors

Kraken. (z.d.-t). *Spot WebSocket API v2 – balances*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/websocket-v2/balances

Kraken. (z.d.-u). *WebSocket reconnection en Spot WebSocket API v2-introductie*. Kraken API Center. Geraadpleegd op 8 december 2026, van https://docs.kraken.com/api/docs/guides/spot-ws-intro en https://docs.kraken.com/exchange/guides/websockets/reconnection.md

Kraken. (z.d.-v). *Spot REST API – Get Trade Volume*. Kraken API Center. Geraadpleegd op 9 december 2026, van https://docs.kraken.com/api/docs/rest-api/get-trade-volume

Kraken. (z.d.-w). *Short selling op Kraken Pro*. Geraadpleegd op 11 december 2026, van https://www.kraken.com/nl/pro/short-selling

Kraken. (z.d.-x). *Crypto margin trading op Kraken Pro*. Geraadpleegd op 11 december 2026, van https://www.kraken.com/pro/margin

Kraken. (z.d.-y). *Spot REST API – Get Open Positions*. Kraken API Center. Geraadpleegd op 11 december 2026, van https://docs.kraken.com/api/docs/rest-api/get-open-positions

Kraken. (z.d.-z). *Spot REST API – Get Trade Balance*. Kraken API Center. Geraadpleegd op 11 december 2026, van https://docs.kraken.com/api/docs/rest-api/get-trade-balance

Kraken. (2026a, 2 december). *EEA terms of service*. Geraadpleegd op 8 december 2026, van https://www.kraken.com/legal/eea-terms

Kraken. (2026b, 29 oktober). *Een API-sleutel aanmaken op Kraken Pro*. Kraken Support. Geraadpleegd op 8 december 2026, van https://support.kraken.com/articles/360000919966-how-to-create-an-api-key

Kraken. (2026c, 3 december). *Opties, kosten, minimale bedragen en verwerkingstijden voor cash-stortingen*. Kraken Support. Geraadpleegd op 8 december 2026, van https://support.kraken.com/hc/en-us/articles/360000381846-Cash-deposit-options-fees-minimums-and-processing-times-

Kraken. (2026d, 9 juli). *Waarom Kraken de meest gereguleerde crypto-exchange ter wereld is*. Kraken Learn. Geraadpleegd op 8 december 2026, van https://www.kraken.com/learn/how-kraken-is-regulated

Kraken. (2026e, 11 september). *Klanten die in aanmerking komen voor margehandelsdiensten*. Kraken Support. Geraadpleegd op 11 december 2026, van https://support.kraken.com/hc/en-us/articles/4402532394260-Client-eligibility-for-margin-trading-services-

López de Prado, M. (2018). *Advances in financial machine learning*. Wiley.

Lukic, D. (2024, 25 juni). *What is password hashing and why is it important? (2026 guide)*. SuperTokens. Geraadpleegd op 7 december 2026, van https://supertokens.com/blog/password-hashing-salting

Mizrachi, A. (2026, 16 september). *API authentication and authorization: 6 methods and tips for success*. Frontegg. Geraadpleegd op 7 december 2026, van https://frontegg.com/guides/api-authentication-api-authorization#What_are_6_common_API_authentication_and_authorization_methods

National Institute of Standards and Technology [NIST]. (2025). *Digital identity guidelines: Authentication and authenticator management* (NIST SP 800-63B-4). Geraadpleegd op 7 december 2026, van https://pages.nist.gov/800-63-4/sp800-63b.html

Overheid.nl. (2026, 15 augustus). *Telecommunicatiewet, artikel 11.7a*. Wettenbank. Geraadpleegd op 8 december 2026, van https://wetten.overheid.nl/jci1.3:c:BWBR0009950&hoofdstuk=11&artikel=11.7a

OWASP Foundation. (z.d.-a). *Password storage cheat sheet*. OWASP Cheat Sheet Series. Geraadpleegd op 7 december 2026, van https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html

OWASP Foundation. (z.d.-b). *Multifactor authentication cheat sheet*. OWASP Cheat Sheet Series. Geraadpleegd op 7 december 2026, van https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html

OWASP Foundation. (z.d.-c). *HTML5 security cheat sheet*. OWASP Cheat Sheet Series. Geraadpleegd op 7 december 2026, van https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html

OWASP Foundation. (2025, mei). *Application security verification standard* (versie 5.0.0). Geraadpleegd op 8 december 2026, van https://sth.sh/assets/documents/sth-source-owasp-asvs-5.0.pdf

Perold, A. F. (1988). The implementation shortfall: Paper versus reality. *The Journal of Portfolio Management, 14*(3), 4–9.

Solomon, S. (2026, 26 november). *2FA vs MFA: 5 key differences and how to choose*. Frontegg. Geraadpleegd op 7 december 2026, van https://frontegg.com/blog/2fa-vs-mfa

StratForge. (2026a, 3 december). *Haalbaarheid van het integreren van Paper Trading binnen StratForge* [Onderzoeksdocument, bijgewerkt op 7 december 2026]. [papertrading onderzoek.md](./papertrading%20onderzoek.md)

StratForge. (2026b, 18 november). *Interview – Haalbaarheid Paper Trading binnen StratForge* [Bijlage A, expertinterview]. [interviewpt.md](./interviewpt.md)

StratForge. (2026c, 13 december). *Interview – Risicobeheersing bij Automated Trading binnen StratForge* [Bijlage B, expertinterview]. [interview risicobeheersing.md](./interview%20risicobeheersing.md)

U.S. Securities and Exchange Commission [SEC]. (2013, 16 oktober). *In the matter of Knight Capital Americas LLC: Order instituting administrative and cease-and-desist proceedings* (Release No. 34-70694). Geraadpleegd op 10 december 2026, van https://www.sec.gov/files/litigation/admin/2013/34-70694.pdf

*Toelichting op de bronnen:* Lukic (2024), Mizrachi (2026) en Solomon (2026) zijn blogs van leveranciers van authenticatiesoftware. Waar mogelijk zijn hun adviezen daarom gecontroleerd met OWASP en NIST. OWASP is een onafhankelijke non-profitorganisatie waarvan de cheat sheets doorlopend worden bijgewerkt. NIST SP 800-63B-4 is de herziene Amerikaanse overheidsrichtlijn voor digitale identiteit. Waar de bronnen verschillen, zoals bij de minimale Argon2id-instellingen, is de actuelere en strengere waarde van OWASP aangehouden.
