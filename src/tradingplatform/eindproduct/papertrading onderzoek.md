# Haalbaarheid van het integreren van Paper Trading binnen StratForge

**Onderzoeksdocument – StratForge**  
**Onderzoeksdatum:** 03 december 2026  
**Onderzoeksgebied:** Technische haalbaarheid, architectuur en realisatie van Paper Trading

> **Leeswijzer:** Hoofdstuk 5 tot en met 14 beschrijven het onderzoek: de afbakening, het expertinterview, de requirements, de voorgestelde architectuur, de keuze voor een exchange, de database-indeling en de technische verkenning. Hoofdstuk 15 beschrijft wat daarvan is gerealiseerd, met per requirement of die is gerealiseerd. Waar de realisatie afwijkt van het voorstel, staat dat in de betreffende paragraaf.

---

## 1. Inleiding

StratForge is een cryptocurrency backtestingplatform waarmee gebruikers tradingstrategieën kunnen configureren en evalueren op basis van historische marktdata. Gebruikers kunnen een cryptocurrency selecteren, een strategy principle kiezen, de bijbehorende features en parameters instellen en vervolgens een backtest uitvoeren. De resultaten worden onder andere weergegeven met grafieken, performance-indicatoren en een overzicht van uitgevoerde trades.

De huidige applicatie richt zich volledig op historische backtesting. Een mogelijke uitbreiding is het toevoegen van **Paper Trading**. Hiermee kunnen gebruikers hun strategieën testen op basis van actuele marktdata, zonder daadwerkelijk cryptocurrency te kopen of verkopen. Orders en transacties worden intern gesimuleerd met virtueel kapitaal.

Paper Trading kan een waardevolle aanvulling zijn op backtesting. Een strategie die goede resultaten behaalt op historische data, hoeft namelijk niet automatisch hetzelfde gedrag te vertonen wanneer deze wordt toegepast op actuele marktdata. Met Paper Trading kunnen gebruikers onderzoeken hoe een strategie zich onder actuele marktomstandigheden gedraagt.

Dit onderzoek richt zich op de technische en functionele haalbaarheid van deze uitbreiding binnen StratForge.

## 2. Probleemstelling

StratForge biedt momenteel alleen de mogelijkheid om tradingstrategieën te evalueren op historische marktdata. Hierdoor ontbreekt de mogelijkheid om te onderzoeken hoe dezelfde strategieën zich gedragen wanneer ze worden toegepast op actuele marktdata.

Hierdoor kan de technische werking van een automatisch handelssysteem worden onderzocht en getest, zonder de financiële risico's die bij echt handelen komen kijken. Eventuele fouten in de strategie-uitvoering, orderverwerking of risicobeheersing kunnen worden ontdekt voordat echte transacties mogelijk worden gemaakt. Daarnaast biedt Paper Trading de mogelijkheid om te onderzoeken hoe het systeem zich gedraagt onder actuele marktomstandigheden, die niet altijd volledig overeenkomen met historische backtestresultaten.

Ook voor gebruikers vormt Paper Trading een waardevolle toevoeging. Zij kunnen hun zelf samengestelde strategieën in de praktijk testen en ervaren hoe deze reageren op veranderende marktomstandigheden, zonder kapitaal te riskeren. Dit geeft gebruikers meer inzicht en vertrouwen in de werking en prestaties van hun strategie voordat zij eventueel overstappen naar automatisch handelen met echt geld.

Om dit te kunnen realiseren moet onderzocht worden hoe realtime marktdata kan worden geïntegreerd, hoe strategieën continu kunnen worden uitgevoerd en hoe orders en portfolioveranderingen realistisch kunnen worden gesimuleerd.

Daarnaast moet worden bepaald welke exchange geschikt is voor het leveren van realtime marktdata. Hierbij zijn onder andere de beschikbare handelsparen, API-functionaliteit, WebSocket-ondersteuning, toegankelijkheid vanuit Nederland en eventuele kosten relevant.

## 3. Onderzoeksdoel

Het doel van dit onderzoek is om vast te stellen hoe Paper Trading technisch en functioneel kan worden geïntegreerd binnen StratForge.

Het onderzoek moet leiden tot:

1. Inzicht in de technische mogelijkheden van verschillende cryptocurrency exchanges.
2. Een onderbouwde keuze voor een geschikte exchange en bijbehorende API.
3. Inzicht in de benodigde architectuur voor realtime marktdata en Paper Trading.
4. Een ontwerp voor het simuleren van orders, transacties en portfolioveranderingen.
5. Inzicht in de technische haalbaarheid op basis van een gerichte WebSocket-verkenning met de gekozen API, uitgevoerd binnen de bestaande StratForge-applicatie.

## 4. Onderzoeksvraag

**Hoofdvraag**

Hoe kan Paper Trading worden geïntegreerd binnen StratForge, zodat gebruikers hun bestaande tradingstrategieën kunnen testen op actuele cryptocurrency-marktdata zonder daadwerkelijk financiële transacties uit te voeren?

**Deelvragen**

1. Welke technische en functionele vereisten zijn noodzakelijk om Paper Trading binnen StratForge te realiseren?
2. Welke cryptocurrency exchanges bieden geschikte API's voor het ophalen van realtime marktdata?
3. Welke exchange is het meest geschikt voor de applicatie, rekening houdend met API-functionaliteit, handelsparen en toegankelijkheid vanuit Nederland?
4. Hoe kan de bestaande strategiefunctionaliteit worden hergebruikt voor het continu verwerken van realtime marktdata?
5. Hoe kunnen orders, transacties, kosten en portfolioveranderingen realistisch worden gesimuleerd?
6. Welke aanpassingen zijn nodig aan de bestaande softwarearchitectuur en database?
7. Hoe kan de WebSocket-integratie met de gekozen exchange technisch worden onderzocht en binnen de bestaande applicatie worden toegepast?

## 5. Onderzoeksafbakening

Om het onderzoek beheersbaar te houden, richt de technische uitwerking zich op het onderzoeken en integreren van een WebSocket-verbinding met één exchange binnen de bestaande StratForge-applicatie.

| Onderdeel              | Afbakening                                          |
| ---------------------- | --------------------------------------------------- |
| Cryptocurrency         | Bitcoin (BTC)                                       |
| Market data            | Realtime marktdata                                  |
| Exchange Platform      | Eén geselecteerde exchange platform                 |
| Trading                | Uitsluitend Paper Trading                           |
| Kapitaal               | Virtueel startkapitaal                              |
| Uitvoering             | Interne simulatie, geen echte orders                |

De keuze voor Bitcoin beperkt de technische verkenning tot een concrete markt. In de realisatie is dit uitgebreid naar BTC, ETH en SOL, in USD en in EUR (hoofdstuk 15). De nadruk ligt op het tot stand brengen van de realtime dataverbinding en het bepalen van een passende plaats voor deze verbinding binnen de bestaande architectuur. Het onderzoek beschrijft daarnaast de benodigde architectuur en requirements voor Paper Trading. De volledige Paper Trading-functionaliteit is na de technische verkenning gerealiseerd (hoofdstuk 15).

---

## 6. Onderzoeksmethode

Voor het onderzoek worden verschillende CMD- en ICT-onderzoeksmethoden gecombineerd.
### 6.1 Expert Interview

Het Expert Interview wordt gebruikt om kennis te verzamelen van iemand met relevante ervaring op het gebied van cryptocurrency trading, quantitative modeling, machine learning en backtesting.

**Doel**

Inzicht verkrijgen in de technische en praktische aandachtspunten bij het ontwikkelen van een Paper Trading-systeem.

**Selectie van een expert**

De geselecteerde expert heeft ervaring met econometrie, quantitative modeling, machine learning en statistiek. Daarnaast heeft de expert onderzoek gedaan naar cryptocurrency trading-systemen en ervaring met het bouwen van backtesting-systemen.

De expert heeft onder andere gebruikgemaakt van de Hyperliquid API om een database met ongeveer 250 miljoen crypto-tickdata-observaties op te bouwen. Hierdoor beschikt de expert over relevante kennis van marktdata, tradingstrategieën en de technische uitdagingen van backtesting.

**Uitvoering**

Het interview is gestructureerd uitgevoerd. De vragen zijn vooraf opgesteld en verdeeld over verschillende onderwerpen. Tijdens het interview was ruimte om door te vragen op relevante antwoorden.

De onderzoeksvragen en volledige antwoorden zijn te vinden in [Bijlage A](./interviewpt).

### 6.2 Requirements list
De Requirements List wordt gebruikt om de functionele en niet-functionele eisen voor de Paper Trading-uitbreiding systematisch vast te leggen.

**Doel**

Het doel is om duidelijk te bepalen welke functionaliteit noodzakelijk is voor Paper Trading, welke kwaliteitseisen gelden en welke onderdelen binnen de eerste implementatie moeten worden gerealiseerd.

**Input voor requirements**

De requirements worden opgesteld op basis van drie onderdelen:

- **Expert Interview**: inzichten over onder andere orderuitvoering, marktdata, architectuur, betrouwbaarheid en portfolio-opslag.
- **Analyse van de bestaande applicatie**: bestaande functionaliteit, architectuur en mogelijkheden om de Strategy Module en Backtesting Module te hergebruiken.

**Werkwijze**

De requirements worden in verschillende stappen opgesteld:
1. Onderzoeksresultaten verzamelen uit het Expert Interview en de documentanalyse.
2. De relevante inzichten vertalen naar concrete systeemvereisten.
3. Onderscheid maken tussen functionele en niet-functionele requirements.
4. De requirements prioriteren op basis van noodzakelijkheid voor de Proof of Concept.
5. De requirements vertalen naar controleerbare acceptatiecriteria.
6. Tijdens de Proof of Concept controleren of aan de requirements wordt voldaan.

**Prioritering**

Voor de prioritering wordt gebruikgemaakt van de volgende indeling:

| Prioriteit | Betekenis                                                                |
| ---------- | ------------------------------------------------------------------------ |
| Must       | Noodzakelijk voor een werkende Proof of Concept.                         |
| Should     | Belangrijk, maar niet noodzakelijk om de basiswerking aan te tonen.      |
| Could      | Een mogelijke verbetering die buiten de eerste implementatie kan vallen. |

**Traceability**

Om te kunnen controleren waar requirements vandaan komen en hoe ze worden getest, wordt iedere requirement gekoppeld aan een bron en een acceptatiecriterium. Hierdoor kan tijdens de evaluatie worden vastgesteld of de oorspronkelijke onderzoeksbevindingen daadwerkelijk zijn vertaald naar werkende functionaliteit.

### 6.3 Available Product Analysis

De technische mogelijkheden van de verschillende exchanges worden onderzocht aan de hand van officiële API-documentatie (Library onderzoek).

Hierbij wordt onder andere gekeken naar:

- Beschikbare BTC-markten.
- REST API-functionaliteit.
- WebSocket-functionaliteit.
- Realtime tickerdata.
- Trades en orderboekdata.
- Authenticatievereisten.
- Rate limits.
- Beschikbaarheid vanuit Nederland.
- Eventuele kosten.

De vergelijking is bedoeld om een geschikte databron voor de applicatie te kiezen. Het feit dat een exchange een API aanbiedt, betekent niet automatisch dat alle functionaliteit of accountdiensten in Nederland beschikbaar zijn.

### 6.4 Technische verkenning en integratie in de bestaande applicatie

De gekozen exchange API  wordt onderzocht en er wordt binnen de bestaande StratForge-applicatie verkend hoe een WebSocket-verbinding tot stand kan worden gebracht.

De technische verkenning richtte zich op de volgende onderdelen:
- Het bestuderen van de officiële exchange WebSocket-documentatie.
- Het onderzoeken van de benodigde stappen om een WebSocket-verbinding op te zetten.
- Het bekijken welke realtime marktdata via de verbinding beschikbaar kan worden gemaakt.
- Het onderzoeken waar de verbinding binnen de bestaande architectuur het beste kan draaien.
- Het verwerken van de bevindingen in de bestaande applicatie.

De verkenning wordt uitgevoerd binnen de bestaande StratForge-applicatie. Er wordt dus geen nieuw, losstaand product of afzonderlijke Proof of Concept ontwikkeld. De technische bevindingen zijn gebruikt om de architectuurkeuzes voor de verdere ontwikkeling van Paper Trading te onderbouwen.

De verkenning toont specifiek inzicht in de WebSocket-integratie en de gewenste uitvoeringsomgeving. Zij bewijst op zichzelf nog niet dat de volledige Paper Trading-keten, inclusief strategie-uitvoering, order simulatie, portfolio-opslag en foutafhandeling, volledig is gerealiseerd of gevalideerd.

---

## 7. Resultaten expert interview
Het Expert Interview is uitgevoerd met een expert met een achtergrond in econometrie, quantitative modeling, machine learning en statistiek. De expert heeft ervaring met cryptocurrency trading-systemen, het verzamelen van grote hoeveelheden marktdata en het ontwikkelen van backtesting-systemen.

De antwoorden zijn thematisch geanalyseerd. Hierbij zijn de belangrijkste inzichten gegroepeerd en vertaald naar aandachtspunten voor de ontwikkeling van Paper Trading binnen StratForge.

### 7.1 Realtime marktdata en strategie-uitvoering

De expert geeft aan dat de benodigde frequentie van marktdata afhankelijk is van de gebruikte strategie en timeframe. Wanneer een strategie bijvoorbeeld gebaseerd is op de marktbewegingen van de afgelopen twee uur, hoeft de data niet noodzakelijk iedere seconde opnieuw te worden verwerkt. Bij strategieën met een lager timeframe kan een hogere updatefrequentie wel noodzakelijk zijn.

Daarnaast geeft de expert aan dat candledata voor relatief eenvoudige strategieën, zoals Trend Following en Mean Reversion, voldoende kan zijn om signalen te genereren. Voor het simuleren van de daadwerkelijke orderuitvoering is alleen de candle close echter onvoldoende, omdat hierdoor onder andere slippage buiten beschouwing blijft.

**Betekenis voor StratForge**

De technische verkenning gebruikt Bitcoin als marktvoorbeeld. De bestaande strategiefunctionaliteit vormt de context voor de toekomstige verwerking van realtime marktdata; het onderzoek claimt niet dat een volledige strategie-uitvoering als afzonderlijk prototype is gerealiseerd. De verwerking van marktdata moet aansluiten op de timeframe en de manier waarop deze strategie signalen genereert. Het is belangrijk om onderscheid te maken tussen de marktdata die nodig is voor de strategie en de prijsinformatie die nodig is voor de orderuitvoering.

De expert heeft niet alle technische vragen over WebSocket-verbindingen en verbindingsproblemen kunnen beantwoorden. Deze onderwerpen worden daarom verder onderzocht aan de hand van de officiële exchange-documentatie en tijdens de implementatie en testfase.

### 7.2 Realistische orderuitvoering

Een belangrijk onderdeel van het interview ging over het simuleren van orders. Volgens de expert zijn de volgende factoren relevant:

- **Latency**: de tijd tussen het genereren van een signaal en de daadwerkelijke uitvoering
- **Slippage**: het verschil tussen de verwachte en de uiteindelijke uitvoeringsprijs.
- **Bid-ask spread**: het verschil tussen de beste koop- en verkoopprijs.
- **Trading fees**: de transactiekosten die een exchange in rekening brengt.
- **Order-book depth**: de beschikbare hoeveelheid op verschillende prijsniveaus.
- **Partial fills**: het gedeeltelijk uitvoeren van een order wanneer niet voldoende liquiditeit beschikbaar is.

De expert adviseert om bij een market buy de ask-prijs te gebruiken en bij een market sell de bid-prijs. Daarnaast kan slippage worden gemodelleerd met een percentage of een aantal basispunten (BPS). Eén basispunt staat gelijk aan 0,01%.

De expert verwacht dat trading fees een belangrijke invloed hebben op de resultaten en adviseert om deze factor nadrukkelijk mee te nemen. Spread en slippage moeten daarnaast niet volledig worden genegeerd.

Order-book depth en partial fills zijn volgens de expert vooral belangrijk bij markten met een lagere liquiditeit of bij grotere orders. Voor een eerste versie hoeft echter niet direct een volledige matching engine te worden gebouwd.

**Betekenis voor StratForge**

Voor een eerste volledige implementatie wordt gekozen voor een beheersbare execution simulation. Hierbij worden minimaal de bid-ask spread, trading fees en een instelbare slippage-aanname meegenomen.

Een uitgebreidere simulatie op basis van orderboekdiepte en partial fills kan later worden toegevoegd. Dit voorkomt dat de eerste implementatie onnodig complex wordt, terwijl de belangrijkste uitvoeringskosten wel worden meegenomen.

### 7.3 Beperkingen van Paper Trading en validatie

De expert benadrukt dat een interne simulatie nooit volledig kan voorspellen hoe een echte order op een exchange zou worden uitgevoerd. De simulator heeft bijvoorbeeld geen volledige kennis van de marktimpact van een virtuele order.

Hierdoor kunnen Paper Trading-resultaten positiever uitvallen dan resultaten die met echte transacties zouden worden behaald.

Als mogelijke validatiemethode stelt de expert voor om gesimuleerde trades te vergelijken met historische micro-tickdata. Daarbij kan worden onderzocht of er daadwerkelijk voldoende handelsvolume beschikbaar was op de gesimuleerde prijs in de seconden na het uitvoeren van een virtuele order.

**Betekenis voor StratForge**

De resultaten van Paper Trading moeten worden geïnterpreteerd als een simulatie en niet als een garantie voor toekomstige handelsresultaten. De aannames voor fees, spread en slippage moeten inzichtelijk zijn.

De voorgestelde vergelijking met micro-tickdata is een mogelijke uitbreiding voor een latere, uitgebreidere validatie. Dit valt buiten de eerste implementatiefase.

### 7.4 Architectuur: gedeelde strategie en gescheiden uitvoering

Een belangrijk advies van de expert is om exact dezelfde strategielogica te gebruiken voor backtesting en Paper Trading.

De expert maakt hierbij onderscheid tussen twee verantwoordelijkheden:

- **Strategy execution**: het verwerken van marktdata en bepalen of een BUY- of SELL-signaal moet worden gegenereerd.
- **Order execution**: het controleren van de huidige positie en het beschikbare kapitaal, het verwerken van kosten en het bijwerken van de portfolio.

Volgens de expert moet de Paper Trading-module verantwoordelijk zijn voor het beheren van het virtuele saldo, open posities, uitvoeringsaannames, execution logs en PnL.

**Betekenis voor StratForge**

Dit bevestigt dat de bestaande Strategy Module moet zoveel mogelijk worden hergebruikt. De uitvoering van signalen wordt ondergebracht in een afzonderlijke Paper Trading Module.

Hierdoor kan dezelfde strategie in de bestaande Backtesting Module en de nieuwe Paper Trading Module worden uitgevoerd, zonder dat de strategielogica dubbel wordt geïmplementeerd.

### 7.5 Portfolio-opslag en betrouwbaarheid

De expert geeft aan dat de actuele portfolio-status persistent moet worden opgeslagen. Hierbij gaat het onder andere om:

- Beschikbaar virtueel saldo.
- Open posities.
- De currency en de omvang van een positie.
- De entry price en het tijdstip van openen.
- De actuele trade history.

De expert benadrukt dat deze gegevens in de database moeten worden opgeslagen, zodat de huidige status na een backend-herstart kan worden hersteld.

Daarnaast noemt de expert verschillende betrouwbaarheidsrisico's. Denk aan latency, lookahead bias, niet-gesynchroniseerde marktdata en dubbele signalen. Om dubbele orderuitvoering te voorkomen, adviseert de expert om ieder strategiesignaal een unieke ID te geven en deze ID door te geven aan de bijbehorende order.

Ook execution logs en monitoring van datagaten en latency worden genoemd als belangrijke aandachtspunten.

**Betekenis voor StratForge**

De database moet worden uitgebreid met tabellen voor virtuele accounts, strategieën, orders, fills, posities en transacties. Daarnaast moet het systeem unieke signal IDs gebruiken om dubbele orderuitvoering te voorkomen.

Voor een volledige implementatie moet worden getest of portfolio- en transactiedata correct worden opgeslagen en of een onderbroken verbinding niet leidt tot inconsistente gegevens. Deze validatie valt buiten de WebSocket-verkenning.

### 7.6 Prioriteiten voor de eerste versie

De expert adviseert om de eerste versie overzichtelijk te houden. De volgende onderdelen worden als belangrijk voor een eerste implementatie genoemd:

1. Een duidelijke scheiding tussen strategy execution en order execution.
2. Marktdata ontvangen via WebSockets.
3. Market orders intern simuleren.
4. Trading fees en een slippage-aanname verwerken.
5. Trades en de virtuele portfolio persistent opslaan.

Als mogelijke uitbreidingen voor een latere versie noemt de expert:

- Order-book simulation.
- Limit orders.
- Meerdere strategieën binnen één portfolio.

De expert adviseert daarnaast om *event-driven backtesting* te bestuderen.

**Betekenis voor StratForge**

Voor een eerste volledige implementatie adviseert het expertinterview een beperkte scope: realtime BTC-marktdata, één strategie, virtuele market orders, een onderbouwde execution simulation en persistent portfolio management. Dit beschrijft een mogelijke vervolgstap en niet de omvang van de uitgevoerde technische verkenning.

Event-driven verwerking is een relevant architectuuronderwerp voor de verdere uitwerking. De complexere ordertypes en uitgebreide orderboeksimulatie worden niet opgenomen in de eerste versie.

### 7.7 Conclusie expertinterview

Het Expert Interview bevestigt dat Paper Trading technisch haalbaar is, mits de architectuur duidelijk onderscheid maakt tussen het genereren van strategiesignalen en het uitvoeren van orders.

De belangrijkste aandachtspunten zijn:

- Dezelfde strategielogica hergebruiken voor backtesting en Paper Trading.
- Realtime marktdata verwerken op een frequentie die aansluit bij de strategie.
- Spread, fees en slippage meenemen in de execution simulation.
- Unieke signal IDs gebruiken om dubbele orders te voorkomen.
- Portfolio- en transactiedata persistent opslaan.
- Rekening houden met beperkingen van een interne simulatie.

De antwoorden vormen een belangrijke basis voor de requirements en voor de afbakening van de technische uitwerking en een toekomstige implementatie.

Het interview vertegenwoordigt één expertperspectief. De bevindingen worden daarom gecombineerd met officiële documentatie, de analyse van de bestaande applicatie en de resultaten van de WebSocket-verkenning.

## 8. Requirements

### 8.1 Functionele requirements

De functionele requirements zijn opgesteld op basis van de bevindingen uit het Expert Interview en analyse van de huidige architectuur. Hierbij is rekening gehouden met de benodigde realtime marktdata, het hergebruik van bestaande strategieën, het simuleren van orderuitvoering en het beheren van de virtuele portfolio.

| ID    | Requirement                                                                                                                                          | Prioriteit |
| ----- | ---------------------------------------------------------------------------------------------------------------------------------------------------- | ---------- |
| FR-01 | Het systeem moet realtime BTC-marktdata kunnen ontvangen via een WebSocket-verbinding met een exchange.                                              | Must       |
| FR-02 | Het systeem moet realtime marktdata kunnen verwerken op basis van de timeframe die door de strategie wordt gebruikt.                                 | Must       |
| FR-03 | Het systeem moet dezelfde strategielogica gebruiken voor Backtesting en Paper Trading.                                                               | Must       |
| FR-04 | Het systeem moet BUY- en SELL-signalen kunnen genereren op basis van de ontvangen marktdata.                                                         | Must       |
| FR-05 | Ieder gegenereerd strategiesignaal moet een unieke ID krijgen die aan de bijbehorende order wordt gekoppeld.                                         | Must       |
| FR-06 | Het systeem moet op basis van een geldig strategiesignaal een virtuele market order kunnen aanmaken.                                                 | Must       |
| FR-07 | Het systeem moet bij een virtuele market buy de ask-prijs en bij een virtuele market sell de bid-prijs gebruiken als basis voor de uitvoeringsprijs. | Must       |
| FR-08 | Het systeem moet trading fees verwerken in de berekening van virtuele orders en de portfolio.                                                        | Must       |
| FR-09 | Het systeem moet een instelbare slippage-aanname kunnen toepassen op virtuele orders.                                                                | Must       |
| FR-10 | Het systeem moet een virtueel saldo en open BTC-posities beheren.                                                                                    | Must       |
| FR-11 | Het systeem moet bijhouden welke posities zijn geopend, inclusief de entry price, positieomvang en het tijdstip van openen.                          | Must       |
| FR-12 | Het systeem moet gerealiseerde en ongerealiseerde PnL kunnen berekenen.                                                                              | Must       |
| FR-13 | Het systeem moet strategiesignalen, virtuele orders, uitgevoerde transacties en relevante uitvoeringsgegevens opslaan.                               | Must       |
| FR-14 | Het systeem moet de actuele portfolio-status opslaan en kunnen herstellen na een backend-herstart.                                                   | Must       |
| FR-15 | De gebruiker moet een Paper Trading-sessie kunnen starten, pauzeren en stoppen.                                                                      | Should     |
| FR-16 | De gebruiker moet de actuele portfolio, inclusief beschikbaar saldo en open posities, kunnen bekijken.                                               | Should     |
| FR-17 | De gebruiker moet de uitgevoerde transacties en bijbehorende uitvoeringsgegevens kunnen bekijken.                                                    | Should     |
| FR-18 | Het systeem moet de resultaten van Paper Trading kunnen visualiseren, waaronder de ontwikkeling van de portfolio en PnL.                             | Should     |
| FR-19 | Het systeem moet op basis van orderboekdiepte de beschikbare liquiditeit kunnen meenemen in de simulatie van orderuitvoering.                        | Could      |
| FR-20 | Het systeem moet gedeeltelijke orderuitvoeringen (partial fills) kunnen simuleren.                                                                   | Could      |
| FR-21 | Het systeem moet op termijn limit orders kunnen ondersteunen.                                                                                        | Could      |

### 8.2 Niet-functionele requirements

De niet-functionele requirements zijn gericht op de betrouwbaarheid, consistentie en uitbreidbaarheid van Paper Trading. Hierbij zijn met name de aandachtspunten uit het Expert Interview rondom latency, dubbele signalen, dataverwerking en persistentie meegenomen.

| ID     | Requirement                                                                                                                             | Prioriteit |
| ------ | --------------------------------------------------------------------------------------------------------------------------------------- | ---------- |
| NFR-01 | Het systeem moet realtime marktdata betrouwbaar kunnen verwerken en de bijbehorende tijdstempels behouden.                              | Must       |
| NFR-02 | Het systeem moet tijdelijke WebSocket-verbindingsproblemen kunnen opvangen en de verbinding opnieuw kunnen opbouwen.                    | Must       |
| NFR-03 | Het systeem moet dubbele orderuitvoering op basis van hetzelfde strategiesignaal voorkomen.                                             | Must       |
| NFR-04 | Het systeem moet signal IDs gebruiken om de relatie tussen een strategiesignaal en de bijbehorende order te kunnen controleren.         | Must       |
| NFR-05 | Portfolio-, positie- en transactiedata moeten persistent worden opgeslagen, zodat gegevens niet verloren gaan bij een backend-herstart. | Must       |
| NFR-06 | De uitvoering van strategieën moet onafhankelijk zijn van de frontend.                                                                  | Must       |
| NFR-07 | De Strategy Execution en Order Execution moeten afzonderlijke verantwoordelijkheden hebben binnen de architectuur.                      | Must       |
| NFR-08 | De verwerking van marktdata en het genereren van signalen mag geen gebruikmaken van toekomstige marktinformatie (lookahead bias).       | Must       |
| NFR-09 | Het systeem moet relevante uitvoeringsgegevens, datagaten en eventuele latency kunnen registreren in execution logs.                    | Should     |
| NFR-10 | De Paper Trading-functionaliteit mag nooit onbedoeld echte orders naar een exchange versturen.                                          | Must       |
| NFR-11 | De aannames voor trading fees en slippage moeten inzichtelijk en aanpasbaar zijn.                                                       | Should     |
| NFR-12 | De architectuur moet uitbreidbaar blijven naar andere cryptocurrencies en strategy principles.                                          | Should     |


## 9. Aanvankelijke en voorgestelde architectuur

### 9.1 Aanvankelijke architectuur

De historische marktdata is verzameld en in de PostgreSQL database geplaatst met behulp van eenmalig uitgevoerde scripts. Er is momenteel geen doorlopende service die automatisch nieuwe marktdata ophaalt of verwerkt.

De huidige architectuur bestaat uit een frontend, backend en database container. De frontend dient als gebruikersinterface en de backend verwerkt onder andere strategieconfiguraties en backtestverzoeken. De historische marktdata wordt uit de database opgehaald en gebruikt voor het uitvoeren van backtests.

De huidige gegevensstroom kan als volgt worden weergegeven:

1. De gebruiker configureert een strategie in de React-frontend.
2. De frontend verstuurt de configuratie d.m.v. REST naar de Python-backend.
3. De backend verwerkt het verzoek en haalt de benodigde historische marktdata uit de PostgreSQL database.
4. De backtestingfunctionaliteit voert de strategie uit op de historische data.
5. De resultaten worden teruggestuurd naar de frontend en gevisualiseerd.

Er is geen realtime dataverzameling aanwezig. Ook bestaat er nog geen afzonderlijke Paper Trading- of Automated Trading-module.
![context-diagram](context-diagram.svg)
![container-diagram](container-diagram.svg)
![initial component-diagram](initial-component-diagram.svg)

### 9.2 Voorgestelde architectuur

Voor de uitbreiding met Paper Trading zijn nieuwe componenten nodig. De bestaande functionaliteit voor strategieconfiguratie en backtesting blijft behouden. Deze architectuur is gerealiseerd; de uitwerking staat in hoofdstuk 15.

De voorgestelde architectuur bestaat uit:

**Container Frontend (bestaand)**

De frontend wordt uitgebreid met een Paper Trading-interface. Gebruikers kunnen een strategie starten, pauzeren en stoppen en de resultaten van de virtuele portfolio bekijken.

**Container Backend (bestaand)**

De bestaande backend wordt uitgebreid met API-endpoints en services voor Paper Trading, realtime marktdata en portfolio-informatie.

**Container PostgreSQL (bestaand, uit te breiden)**

De bestaande database wordt uitgebreid met relevante tabellen voor Paper Trading, zoals actieve sessies en geplaatste orders.

**Component Strategy Module (bestaand, uit te breiden waar nodig)**

De bestaande strategiefunctionaliteit wordt hergebruikt. De strategie moet niet alleen historische candles kunnen verwerken, maar ook nieuwe marktdata ontvangen en op basis daarvan signalen genereren.

**Component Backtesting Module (bestaand)**

De bestaande backtestingfunctionaliteit blijft verantwoordelijk voor het uitvoeren van strategieën op historische marktdata.

**Component Market Data Module (nieuw)**

Deze module wordt verantwoordelijk voor het ophalen en verwerken van realtime marktdata via een exchange-API. Voor realtime updates kan gebruik worden gemaakt van WebSockets.

**Component Paper Trading Module (nieuw)**

Deze module ontvangt realtime signalen en verwerkt deze via een interne execution simulator. Er worden geen echte orders naar de exchange verstuurd.

### 9.3 Architectuurdiagram

Het volgende diagram beschrijft de voorgestelde situatie na implementatie van de Paper Trading Module en de daarvoor benodigde Market Data Module. Beide componenten zijn gerealiseerd (hoofdstuk 15).

![pt implemented component-diagram](pt-implemented-component-diagram.svg)

### 9.4 Belangrijk architectuurprincipe: gedeelde strategie, gescheiden uitvoering

Een belangrijk uitgangspunt is dat de bestaande strategiefunctionaliteit zoveel mogelijk hergebruikt wordt.

De logica die bepaalt wanneer een strategie een BUY- of SELL-signaal genereert, moet onafhankelijk zijn van de manier waarop een order wordt uitgevoerd.

Daarom wordt onderscheid gemaakt tussen:

- **Strategy Module:** bepaalt op basis van marktdata welke signalen worden gegenereerd.
- **Backtesting Module:** simuleert de uitvoering van signalen op historische data.
- **Paper Trading Module:** simuleert de uitvoering van signalen op realtime marktdata.

Hiermee kan dezelfden strategie in beide omgevingen worden gebruikt. Alleen de marktdata en de executionomgeving verschillen.

Dit voorkomt dat dezelfde strategielogica op twee verschillende plaatsen moet worden onderhouden.

### 9.5 Verbetering architectuur
Tijdens de technische verkenning werd duidelijk dat het niet wenselijk is om de WebSocket-verbinding afhankelijk te maken van een lokale ontwikkelcomputer. Wanneer de verbinding lokaal draait, is de beschikbaarheid van de datastroom afhankelijk van het apparaat en de actieve ontwikkelsessie. Voor een applicatie die continu realtime marktdata moet ontvangen en in de toekomst meerdere gebruikers moet ondersteunen, is het daarom logischer om de verbinding als backendproces op een server te laten draaien. Daarom is de conclusie dat de WebSocket-verbinding bij voorkeur als backendproces op een server moet draaien. 

![pt implemented component diagram revised](pt-implemented-component-diagram-revised.svg)

### 9.6 Technische werking van Paper trading

### 9.6.1 Verwerking van realtime marktdata

De Market Data Module moet realtime marktdata ontvangen via een WebSocket-verbinding met de geselecteerde exchange. Een WebSocket-verbinding maakt het mogelijk om continu updates te ontvangen zonder telkens nieuwe HTTP-verzoeken te hoeven versturen, waardoor de latency laag is.

Voor de eerste implementatie is minimaal de volgende informatie nodig:

- Currency
- Laatst verhandelde prijs
- Best bid
- Best ask
- Tijdstip van de update
- Eventueel recente trades

De ontvangen data wordt verwerkt en aangeboden aan de Paper Trading Module.

### 9.6.2 Strategy execution

De bestaande strategie moet continu kunnen worden uitgevoerd wanneer nieuwe marktdata beschikbaar komt.

Het proces ziet er als volgt uit:

1. De Market Data Module ontvangt een nieuwe marktdata-update.
2. De data wordt verwerkt tot de benodigde prijsinformatie en indicatoren.
3. De Strategy Engine berekent de relevante indicatoren.
4. De strategie bepaalt of een BUY- of SELL-signaal wordt gegenereerd.
5. Het signaal wordt doorgestuurd naar de Paper Trading Module.
6. De Paper Trading Module bepaalt hoe de order virtueel wordt uitgevoerd.
7. De portfolio wordt bijgewerkt.

Hierbij moet worden voorkomen dat hetzelfde signaal meerdere keren tot een order leidt. Ook moet worden bepaald op welk moment de strategie een signaal genereert. Als de strategie bijvoorbeeld op candle-close werkt, moet de realtime marktdata worden verwerkt tot candles voordat de strategie wordt uitgevoerd.

### 9.6.3 Execution simulation

Een belangrijk onderdeel van Paper Trading is het simuleren van orderuitvoering.

Het simuleren van een order tegen uitsluitend de laatst bekende prijs is eenvoudig, maar geeft niet altijd een realistisch beeld van de daadwerkelijke uitvoering.

Voor een betere simulatie moeten verschillende factoren worden meegenomen.

**Bid-ask spread**

De bid-ask spread is het verschil tussen de hoogste koopprijs en de laagste verkoopprijs. Bij een market buy wordt de ask-prijs gebruikt en bij een market sell de bid-prijs. Hierdoor wordt het verschil tussen koop- en verkoopprijzen meegenomen.

**Trading fees**

Exchanges rekenen handelskosten. Deze kosten moeten worden verwerkt in de virtuele portfolio. Voor nu worden de kosten gerekend van de gekozen exchange die wordt gebruikt voor het ophalen van de real-time marktdata.

**Slippage**

Slippage ontstaat wanneer een order tegen een andere prijs wordt uitgevoerd dan de verwachte prijs.  Voor een eerste simulatie kan een vaste of percentagegebaseerde slippage worden toegepast. Een uitgebreidere versie kan rekening houden met de beschikbare liquiditeit in het orderboek.

**Order book depth**

Het orderboek geeft inzicht in de beschikbare hoeveelheid cryptocurrency op verschillende prijsniveaus.

Wanneer een order groter is dan de beschikbare hoeveelheid op het beste prijsniveau, kan deze over meerdere prijsniveaus worden uitgevoerd.

**Partial fills**

Een order hoeft niet altijd volledig tegen één prijs uitgevoerd te worden. De simulator moet eventueel gedeeltelijke uitvoeringen kunnen verwerken.

### 9.6.4 Niveaus van execution simulation

| Niveau | Beschrijving                                                   | Complexiteit |
| ------ | -------------------------------------------------------------- | ------------ |
| 1      | Laatst bekende marktprijs                                      | Laag         |
| 2      | Bid/ask, fees en eenvoudige slippage                           | Gemiddeld    |
| 3      | Orderboekdiepte en slippage op basis van liquiditeit           | Hoog         |
| 4      | Orderboek, partial fills, latency en volledige order lifecycle | Zeer hoog    |

Voor een eerste volledige implementatie is niveau 2 een realistisch startpunt. Hiermee kunnen de belangrijkste kosten van een market order worden meegenomen zonder dat direct een volledige matching engine hoeft te worden ontwikkeld.

Niveau 3 kan worden toegevoegd wanneer blijkt dat dit noodzakelijk is voor een voldoende realistische simulatie. Gerealiseerd is niveau 2 (paragraaf 15.7).

### 9.6.5 Portfolio management

De Paper Trading Module moet een virtuele portfolio beheren.

De portfolio bevat onder andere:

- Startkapitaal.
- Beschikbaar saldo.
- Open posities.
- Uitgevoerde transacties.
- Gerealiseerde winst en verlies.
- Ongerealiseerde winst en verlies.
- Totale portfoliowaarde.

Wanneer een BUY-order wordt uitgevoerd, wordt het virtuele saldo verlaagd en ontstaat een positie in BTC. Wanneer een SELL-order wordt uitgevoerd, wordt de positie geheel of gedeeltelijk gesloten en wordt het saldo bijgewerkt. De berekeningen moeten rekening houden met de handelskosten en de gebruikte uitvoeringsprijzen.

---

## 10. Vergelijking van cryptocurrency exchanges

Voor Paper Trading is een exchange nodig die betrouwbare realtime marktdata beschikbaar stelt. Daarnaast kan de keuze voor een exchange relevant zijn voor de toekomstige commerciële mogelijkheden van StratForge. Omdat de uitgevoerde verkenning zich richt op het ontvangen van marktdata en Paper Trading geen echte orders verstuurt, is publieke marktdata voldoende voor deze technische stap. Voor een toekomstige commerciële integratie kunnen aanvullende account- en partnervereisten gelden.

### 10.1 Kraken

Kraken biedt REST- en WebSocket-API's.

De publieke WebSocket-API ondersteunt onder andere:

- Tickerdata.
- Trade-updates.
- OHLC-data.
- Orderboekdata.
- Spread-informatie.

Een belangrijk voordeel is dat de publieke WebSocket-marktdata zonder authenticatie toegankelijk is (Kraken Developers, 2026). De REST API kan daarnaast worden gebruikt voor historische marktgegevens.

**Beoordeling:** Kraken is technisch geschikt voor de realtime marktdata-integratie en sluit aan op het BTC/USD-handelspaar. Het API Partner Program vormt daarnaast een mogelijke commerciële meerwaarde voor een toekomstige handelsintegratie(Kraken, z.d.).

### 10.2 Bitvavo

Bitvavo biedt REST- en WebSocket-API's voor marktdata en tradingfunctionaliteit.

De relevante mogelijkheden zijn onder andere:

- Realtime tickerdata.
- Best bid/ask.
- Orderboekupdates.
- Trades.
- Marktinformatie.

Voor Bitcoin gebruikt Bitvavo onder andere het handelspaar BTC-EUR.

Een voordeel van Bitvavo is de Nederlandse marktcontext. Dit maakt de exchange interessant wanneer de applicatie primair op gebruikers in Nederland is gericht. 

Bitvavo hanteert ook een betaalde WebSocket API, waarbij de prijsgevoeligheid niet vertraagd is, een hogere update freqeuncy en een lagere delay (Introduction | BitVavo API Docs, z.d.).

**Beoordeling:** Bitvavo is een sterke kandidaat wanneer BTC-EUR de voorkeur heeft.

### 10.3 Coinbase

Coinbase biedt een WebSocket-feed voor realtime marktdata.

De API ondersteunt onder andere:

- Tickerupdates.
- Tradegegevens.
- Level 2 orderboekdata.

Dit maakt Coinbase technisch interessant voor een Paper Trading-systeem waarin realtime prijsinformatie en orderboekdata belangrijk zijn.

Coinbase heeft limieten op het aantal requests per seconde, per IP, en op het aantal subscripties per product, per channel. Deze limieten zijn te omzuilen door een betaald abonnement af te sluiten (Coinbase Developer Documentation, 2026).

**Beoordeling:** Coinbase is een relevante kandidaat vanwege de beschikbare realtime marktdata en orderboekfunctionaliteit, maar heeft websocket limieten.

### 10.4 Hyperliquid

Hyperliquid biedt API-functionaliteit voor spotmarkten en perpetual futures (Hyperliquid 101 For Non-crypto Audiences | Hyperliquid Docs, z.d.).

Een belangrijk onderscheid is dat de spotmarkt en perpetualmarkt verschillende instrumenten en handelsmechanismen gebruiken.

Voor Bitcoin geldt:

- De spotmarkt wordt in de interface weergegeven als BTC/USDC.
- Intern wordt de spotmarkt op HyperCore aangeduid met het tokenpaar `UBTC/USDC`.
- De perpetualmarkt gebruikt BTC als instrument en USDC als onderpand.

Hyperliquid biedt dus wel Bitcoin-marktdata, maar geen conventioneel BTC/USD fiat-spotpaar.

Voor een Paper Trading-systeem moet bovendien duidelijk worden bepaald of de applicatie een spotstrategie of een perpetualstrategie simuleert. Deze hebben verschillende eigenschappen, bijvoorbeeld door het gebruik van funding payments bij perpetual futures.

**Beoordeling:** Hyperliquid is een interessante kandidaat wanneer BTC/USDC of BTC-perpetuals gewenst zijn, maar minder geschikt wanneer de Proof of Concept specifiek op BTC/USD-spot gericht is.

### 10.5 Vergelijking

| Exchange    | BTC-markt                                              | API       | Realtime data             | Relevantie                           |
| ----------- | ------------------------------------------------------ | --------- | ------------------------- | ------------------------------------ |
| Kraken      | XBT/USD, BTC/EUR                                       | REST + WS | Ticker, trades, orderboek | Zeer geschikt                        |
| Bitvavo     | BTC-EUR                                                | REST + WS | Ticker, trades, orderboek | Zeer geschikt                        |
| Coinbase    | BTC-markten, exacte productbeschikbaarheid controleren | REST + WS | Ticker, Level 2           | Geschikt                             |
| Hyperliquid | BTC/USDC spot en BTC perpetual                         | REST + WS | Marktdata en orderboek    | Geschikt voor crypto-quote/perpetual |

*Deze vergelijking is een beoordeling op basis van de beschikbare documentatie.*

### 10.6 Conclusie exchangekeuze

Op basis van de huidige vergelijking zijn Kraken en Bitvavo de meest voor de hand liggende kandidaten voor de technische verkenning.

- Kraken is interessant vanwege het BTC/USD-handelspaar, de publieke WebSocket-marktdata en het API Partner Program, dat voor geschikte platformen een mogelijke commerciële samenwerking biedt.
- Bitvavo is interessant vanwege BTC-EUR, de Nederlandse context en de beschikbare realtime API-functionaliteit. Het BTC-EUR-handelspaar wordt momenteel echter niet ondersteund binnen de bestaande selectie van StratForge.
- Coinbase is een alternatief vanwege de realtime ticker- en Level 2-functionaliteit.
- Hyperliquid is vooral relevant wanneer BTC/USDC of perpetual futures onderdeel worden van de scope.

---

## 11. Database-uitbreiding

De bestaande PostgreSQL-database bevat historische marktdata en gegevens die nodig zijn voor de huidige backtestingfunctionaliteit.

Voor Paper Trading zijn aanvullende gegevens nodig.

Een mogelijke database-indeling is:

| Tabel                    | Doel                                               |
| ------------------------ | -------------------------------------------------- |
| `paper_accounts`         | Virtuele accounts en startkapitaal                 |
| `paper_strategies`       | Actieve Paper Trading-strategieën en configuraties |
| `trading_orders`           | Aangemaakte virtuele orders                        |
| `paper_fills`            | Uitgevoerde of gedeeltelijk uitgevoerde orders     |
| `trading_positions`        | Open posities                                      |
| `trading_trades`           | Afgeronde transacties                              |
| `paper_transactions`     | Saldoveranderingen en kosten                       |
| `paper_equity_snapshots` | Historische portfolio- en equitywaarden            |

De bestaande historische marktdata blijft behouden.

Real-time marktdata hoeft niet noodzakelijk volledig te worden opgeslagen. Dit hangt af van de gewenste analyse- en herstelmogelijkheden. Voor de Proof of Concept kan worden begonnen met het opslaan van relevante signalen, orders, fills en portfolioveranderingen.

Het is belangrijk dat actieve Paper Trading-sessies na een backend-herstart kunnen worden hersteld. Hiervoor moeten de actuele posities, saldi en actieve strategieconfiguraties persistent worden opgeslagen.

Deze indeling is niet in deze vorm gerealiseerd. Gerealiseerd is een compactere indeling, waarin een sessie de rol van het virtuele account en de actieve strategie combineert (paragraaf 15.4).

---

## 12. Technische verkenning van de Kraken WebSocket-integratie

In dit onderzoek is geen afzonderlijke Proof of Concept gebouwd. In plaats daarvan is de Kraken API onderzocht en is binnen de bestaande StratForge-applicatie gekeken hoe de WebSocket-verbinding tot stand kan worden gebracht en waar deze verbinding architectonisch het beste kan draaien.

Deze aanpak sluit aan bij het doel van het onderzoek: inzicht verkrijgen in de technische haalbaarheid van realtime marktdata binnen de bestaande applicatie, zonder een tweede of losstaande applicatie te ontwikkelen.

### 12.1 Keuze voor Kraken

Kraken is geselecteerd als exchange voor de technische verkenning. De exchange biedt REST- en WebSocket-API's waarmee marktdata kan worden opgevraagd en realtime kan worden ontvangen. De publieke WebSocket-marktdata is geschikt om de ontvangst van onder andere ticker-, trade-, OHLC- en orderboekupdates te onderzoeken.

Naast de technische mogelijkheden speelde ook een commercieel argument mee in de keuze. Kraken biedt een API Partner Program waarmee geschikte platformen hun gebruikers via Kraken-API's toegang kunnen geven tot handelsdiensten. Volgens Kraken kunnen goedgekeurde API-partners een doorlopende commissie verdienen op basis van de waarde die hun platform toevoegt en de activiteit die via de integratie wordt gegenereerd. Kraken vermeldt op de officiële partnerpagina een mogelijke commissie tot 50% lifetime commission (Kraken, z.d.).

Dit is een potentiële commerciële kans voor StratForge, maar geen gegarandeerde opbrengst. Deelname vereist een aanvraag en beoordeling door Kraken. De uiteindelijke voorwaarden en commissie zijn afhankelijk van de partnerstatus, de integratie, het product en de gemaakte commerciële afspraken. Bovendien verstuurt Paper Trading zelf geen echte orders. Een commissie via het API Partner Program zou daarom pas relevant worden wanneer StratForge in een toekomstige fase een goedgekeurde handelsintegratie aanbiedt en gebruikers daadwerkelijk via die integratie handelen.

### 12.2 Onderzoek naar het opzetten van de WebSocket-verbinding

De officiële Kraken-documentatie is gebruikt om te onderzoeken hoe de WebSocket-verbinding kan worden opgezet. Daarbij is gekeken naar de verbinding met de WebSocket-server, het abonneren op relevante marktdata en het ontvangen van updates.

Voor de beoogde Paper Trading-functionaliteit is het belangrijk dat de verbinding niet alleen eenmalig tot stand komt, maar gedurende een sessie beschikbaar blijft. De backend moet daarom verantwoordelijk zijn voor het beheren van de verbinding en het verwerken van de ontvangen berichten. Ook moet in een volledige implementatie rekening worden gehouden met verbindingsverlies, opnieuw verbinden, foutafhandeling en het voorkomen van dubbele verwerking.

De technische verkenning en het werken met de Kraken WebSocket API zijn uitgevoerd binnen de bestaande StratForge-applicatie. Er is dus geen aparte applicatie of losstaand prototype gemaakt. Hierdoor konden de bevindingen direct worden beoordeeld in de context van de huidige React-frontend, Python-backend en PostgreSQL-database.

### 12.3 Architectuurkeuze: WebSocket-verbinding op een server

Een belangrijke uitkomst van de verkenning is dat de WebSocket-verbinding bij voorkeur op een server moet draaien en niet afhankelijk moet zijn van een lokale laptop of ontwikkelomgeving.

Wanneer de verbinding lokaal wordt gestart, is de ontvangst van realtime marktdata afhankelijk van het feit dat de computer aanstaat, verbonden blijft met internet en het proces actief blijft. Dit is ongeschikt voor een applicatie die continu beschikbaar moet zijn. Het maakt de oplossing bovendien minder geschikt voor meerdere gebruikers en toekomstige schaalvergroting.

Door de verbinding als onderdeel van de backend op een server uit te voeren, kan de dataverzameling onafhankelijk van de computer van de gebruiker blijven draaien. De frontend hoeft dan niet zelf rechtstreeks met Kraken verbonden te zijn. De backend kan de marktdata centraal ontvangen, verwerken en beschikbaar stellen aan actieve Paper Trading-sessies.

Deze keuze betekent niet automatisch dat één WebSocket-verbinding alle toekomstige schaalbaarheidsvraagstukken oplost. Bij groei moet onder andere worden onderzocht of één gedeelde marktdata-verbinding meerdere gebruikers kan bedienen, hoe subscriptions worden beheerd en hoe de backend horizontaal kan schalen.

### 12.4 Reikwijdte en beperkingen van de technische verkenning

De uitgevoerde technische verkenning richtte zich op de Kraken API, het opzetten van een WebSocket-verbinding en de keuze om deze verbinding server-side te laten draaien.

De volgende onderdelen zijn in dit onderzoek als benodigde onderdelen van een volledige Paper Trading-implementatie geïdentificeerd, maar mogen niet worden beschouwd als bewezen resultaten van de WebSocket-verkenning:
- Het continu uitvoeren van bestaande strategieën op realtime marktdata.
- Het genereren en verwerken van BUY- en SELL-signalen gedurende een volledige sessie.
- Het simuleren van market orders met bid/ask, trading fees en slippage.
- Het beheren en persistent opslaan van virtuele posities en portfolio's.
- Het herstellen van sessies na een backend-herstart.
- Het volledig afhandelen van verbindingsproblemen en dubbele marktdata- of signaalverwerking.

Deze onderdelen zijn na de technische verkenning gerealiseerd en met unit tests gecontroleerd (hoofdstuk 15). Alleen het inhalen van candles die tijdens een verbindingsverlies zijn gemist, is niet gerealiseerd.

## 13. Risico's en aandachtspunten

| Risico                          | Gevolg                                                           | Mogelijke oplossing                                                 |
| ------------------------------- | ---------------------------------------------------------------- | ------------------------------------------------------------------- |
| WebSocket-verbinding valt weg   | Marktdata wordt tijdelijk niet ontvangen.                        | Reconnect-mechanisme en controle op ontbrekende data.               |
| Dubbele marktdata-updates       | Dezelfde informatie kan meerdere keren worden verwerkt.          | Unieke timestamps of event-identificatie en idempotente verwerking. |
| Dubbele signalen                | Meerdere virtuele orders kunnen ontstaan.                        | Signaal- en orderstatussen bijhouden.                               |
| Onrealistische orderuitvoering  | Paper Trading-resultaten wijken af van de werkelijke markt.      | Bid/ask, fees en slippage meenemen.                                 |
| Databaseproblemen               | Portfolioresultaten kunnen verloren gaan of inconsistent worden. | Transacties en persistentie zorgvuldig implementeren.               |
| Exchange-specifieke verschillen | Marktdata en instrumenten kunnen anders worden aangeduid.        | Een gestandaardiseerd intern marktdataformaat gebruiken.            |
| Verkeerde quote currency        | Saldo- en PnL-berekeningen zijn onjuist.                         | Quote currency expliciet vastleggen in de configuratie.             |
| Backend-herstart                | Actieve sessies kunnen worden onderbroken.                       | Actieve sessies en portfolio's persistent opslaan.                  |

Een belangrijk aandachtspunt is dat Paper Trading geen exacte voorspelling geeft van daadwerkelijke handelsresultaten. De simulatie blijft afhankelijk van de aannames die worden gebruikt voor orderuitvoering, liquiditeit, latency en kosten.

---

## 14. Evaluatie van de haalbaarheid

De haalbaarheid van Paper Trading wordt beoordeeld op basis van vier onderdelen.

| Onderdeel                     | Beoordeling                                                                       | Onderbouwing                                                                                                                                                                                                                                   |
| ----------------------------- | --------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Exchange-integratie           | Technisch haalbaar                                                                | Kraken biedt REST- en WebSocket-API's voor realtime marktdata. De WebSocket-verbinding is binnen de context van de bestaande applicatie onderzocht.                                                                                            |
| WebSocket-uitvoeringsomgeving | Server-side aanbevolen                                                            | De verkenning heeft duidelijk gemaakt dat een lokale verbinding afhankelijk is van de beschikbaarheid van de ontwikkelcomputer. Een serverproces past beter bij continue beschikbaarheid en toekomstige ondersteuning van meerdere gebruikers. |
| Strategie-integratie          | Nog verder te realiseren en testen                                                | De bestaande strategiefunctionaliteit kan als uitgangspunt worden hergebruikt. De volledige verwerking van realtime updates en strategie-uitvoering moet nog integraal worden gevalideerd.                                                     |
| Execution simulation          | Ontwerp is onderbouwd, implementatie vereist verdere validatie                    | Het expertinterview benoemt bid/ask, fees, slippage, orderboekdiepte en partial fills als relevante factoren. De volledige simulatie is niet aangetoond met de WebSocket-verkenning.                                                           |
| Portfolio management          | Vereist verdere implementatie en tests                                            | Persistent opslaan en herstellen van saldi, posities, orders en transacties is noodzakelijk voor een betrouwbare Paper Trading-omgeving.                                                                                                       |
| Commerciële mogelijkheden     | Potentieel aanwezig, afhankelijk van goedkeuring en toekomstige handelsintegratie | Kraken biedt een API Partner Program met mogelijke lifetime commissions. Deelname en voorwaarden zijn niet gegarandeerd en vereisen goedkeuring door Kraken.                                                                                   |
| Architectuur                  | Server-side dataverwerking is de meest passende richting                          | De bestaande React-frontend, FastAPI-backend en PostgreSQL-database kunnen worden uitgebreid. De WebSocket-verbinding hoort bij voorkeur in de backendomgeving op een server.                                                                  |

De technische verkenning geeft onderbouwing voor de keuze om Kraken te gebruiken en de WebSocket-verbinding server-side te laten draaien. De volledige haalbaarheid van Paper Trading hangt daarnaast af van de verdere realisatie en het testen van strategie-uitvoering, order simulatie, portfolio-opslag, foutafhandeling en schaalbaarheid.

Deze evaluatie beschrijft de haalbaarheid op basis van het onderzoek. De beoordeling na de realisatie staat in paragraaf 15.7.

---

## 15. Realisatie

Paper Trading is gerealiseerd binnen de bestaande StratForge-applicatie. Dit hoofdstuk beschrijft wat er is gebouwd, geeft per requirement uit hoofdstuk 8 aan of die is gerealiseerd en noemt wat niet is gerealiseerd. Daarna is op dezelfde basis Automated Trading gebouwd (zie het onderzoek *Haalbaarheid van het integreren van Automated Trading binnen StratForge*). Het containerdiagram hieronder toont de huidige architectuur, inclusief de onderdelen voor Automated Trading.

![Containerdiagram StratForge](at-container-diagram.svg)

*De PlantUML-bron van dit diagram staat in [c4-container-v3.puml](../../../docs/c4/c4-container-v3.puml).*

### 15.1 Market Data Module

De Market Data Module draait als afzonderlijk backendproces op de server, als systemd-service. Hiermee is de architectuurkeuze uit paragraaf 9.5 en 12.3 doorgevoerd: de ontvangst van realtime marktdata is niet afhankelijk van een lokale ontwikkelcomputer of van de frontend. Sinds de realisatie van Automated Trading draait de module in de Trading Worker (`run_live_trading.py`), die in één proces de marktdata ontvangt en Paper Trading en live trading uitvoert.

Het proces maakt via de publieke Kraken WebSocket API (v2) verbinding en abonneert zich op:

- **OHLC-data** voor de timeframes 1m, 5m, 15m, 1h, 4h en 1d. Deze candles worden gebruikt voor de strategie-uitvoering.
- **Tickerdata** (best bid en best ask). Deze prijsinformatie wordt gebruikt voor de orderuitvoering.

Hiermee wordt het onderscheid uit het expertinterview (paragraaf 7.1) gevolgd: de candles zijn nodig voor de strategie, de bid/ask-prijzen voor de uitvoering. De markten zijn uitgebreid van alleen Bitcoin naar BTC, ETH en SOL, in USD en in EUR. De historische data voor deze markten is geïmporteerd uit de bestanden van Kraken, en de langere timeframes worden uit de 1m-candles opgebouwd.

Bij verbindingsverlies wordt de verbinding automatisch opnieuw opgebouwd, met een oplopende wachttijd (exponential backoff) tot maximaal 60 seconden. Bid/ask-prijzen ouder dan 30 seconden worden niet gebruikt. In dat geval wordt teruggevallen op de candleprijs met een geschatte spread. Daarnaast wordt per minuut de gemiddelde en maximale spread vastgelegd. De standaardinstelling voor de spread is de mediane spread per markt over de afgelopen 30 dagen.

Het volgende sequentiediagram toont hoe een candle close wordt verwerkt, van de Kraken WebSocket tot de opgeslagen orders.

![Sequentiediagram: verwerking van een candle close in Paper Trading](pt-sequence-candle.svg)

*De PlantUML-bron van dit diagram staat in [sequence-paper-trading-candle.puml](../../../docs/c4/sequence-paper-trading-candle.puml).*

### 15.2 Gedeelde strategie en gescheiden uitvoering

Het advies uit het expertinterview om exact dezelfde strategielogica te gebruiken voor backtesting en Paper Trading (paragraaf 7.4) is doorgevoerd. Er is een gedeelde execution-kern gebouwd die door zowel de Backtesting Module als de Paper Trading Module wordt gebruikt. Deze bevat:

- Het omzetten van strategiesignalen naar een gewenste positie (long, short of geen positie).
- Het fill model: bij een market buy de ask-prijs, bij een market sell de bid-prijs, plus de ingestelde slippage.
- De portfolioberekening, inclusief trading fees, gerealiseerde en ongerealiseerde PnL.
- De berekening van performance-indicatoren, zoals drawdown, profit factor en Sharpe ratio.
- De kostenberekening, met fees, slippage, spread en bij short posities de margin kosten van Kraken, en de weergave van het resultaat vóór en na kosten.
- De minimale ordergroottes van Kraken: een order onder het minimum wordt niet geplaatst en gemeld.
- Positionsizing: een vaste of meegroeiende (compounding) ordergrootte met een positieallocatie, opgeslagen bij de strategie.

Ook de backtest is hierop aangepast en werkt nu event-driven: het signaal ontstaat bij de candle close en de order wordt uitgevoerd bij de open van de volgende candle. Dit sluit aan bij het advies van de expert om *event-driven backtesting* te bestuderen (paragraaf 7.6) en voorkomt lookahead bias. Backtest en Paper Trading verschillen daardoor alleen nog in de marktdata en de uitvoeringsomgeving, zoals beschreven in paragraaf 9.4.

### 15.3 Paper Trading Module

De Paper Trading Module beheert per gebruiker één of meerdere sessies. Een sessie koppelt een opgeslagen strategie aan een virtueel startkapitaal. Iedere keer dat een candle van de gekozen timeframe sluit, wordt de strategie uitgevoerd. Wanneer de strategie een signaal geeft, wordt een virtuele market order aangemaakt en wordt de portfolio bijgewerkt.

Belangrijke onderdelen zijn:

- **Unieke signal IDs:** iedere verwerkte candle wordt per sessie eenmalig vastgelegd. Het ID van deze vastlegging wordt als signal ID aan de bijbehorende order gekoppeld. Een unieke databaseconstraint en een row lock op de sessie voorkomen dat hetzelfde signaal meerdere keren tot een order leidt.
- **Execution simulation op niveau 2** (paragraaf 9.6.4): bid/ask, trading fees en een instelbare slippage. Bij iedere order worden de bid, ask, uitvoeringsprijs, fee, slippage en de prijsbron opgeslagen.
- **Sessiebeheer:** een sessie kan worden gestart, gepauzeerd, hervat en gestopt. Tijdens een pauze worden geen nieuwe orders geplaatst, maar wordt de waarde van open posities wel bijgewerkt. Een gestopte sessie sluit de open posities en wordt een definitief, vastgelegd resultaat. Met *Run again* kan een gestopte sessie opnieuw worden gestart met dezelfde strategie en aannames.
- **Inzichtelijke aannames:** de fee-, slippage-, spread- en kapitaalinstellingen worden bij de start van een sessie vastgelegd. Ze worden in de interface alleen-lezen getoond en kunnen worden aangepast via de instellingenpagina. Latere wijzigingen beïnvloeden een lopende sessie niet.
- **Actuele waarde van open posities:** bij iedere gesloten 1m-candle worden open posities van sessies op een langere timeframe opnieuw gewaardeerd, zodat het resultaat ook tussen twee candle closes klopt.
- **Schaduwsessie:** bij iedere live sessie loopt een Paper Trading-sessie met dezelfde instellingen mee. De vergelijking per order laat zien hoe realistisch de simulatie is (validatie van Paper Trading met echte uitvoeringen). Sinds 13 december 2026 loopt een schaduwsessie mee met de praktijktest van Automated Trading. Die heeft tot en met 14 december 2026 nog geen order geplaatst, dus er is nog geen vergelijking per order.

### 15.4 Database

In plaats van de voorgestelde indeling uit hoofdstuk 11 is gekozen voor de volgende tabellen. Bij de realisatie van Automated Trading zijn de tabellen `paper_*` hernoemd naar `trading_*`, omdat paper en live sessies ze delen (kolom `mode`):

| Tabel                     | Doel                                                                                     |
| ------------------------- | ---------------------------------------------------------------------------------------- |
| `trading_sessions`          | Sessie met strategie, parameters, vastgelegde aannames, status, saldo en equity; bij een schaduwsessie de koppeling naar de live sessie |
| `trading_candle_executions` | Eenmalige verwerking per candle; het ID dient als signal ID                              |
| `trading_orders`            | Virtuele orders inclusief bid, ask, uitvoeringsprijs, fees, slippage en signal ID        |
| `trading_positions`         | Open posities met entry price, omvang en tijdstip van openen                             |
| `trading_trades`            | Afgeronde transacties met gerealiseerde PnL                                              |
| `trading_session_activity`  | Activiteitenlog per sessie, zoals starten, pauzeren, stoppen en fouten                   |
| `market_quotes`           | Laatst ontvangen best bid en best ask per markt                                          |
| `market_spread_stats`     | Gemiddelde en maximale spread per minuut, voor de spreadschatting                        |

Omdat er geen partial fills worden gesimuleerd, worden fills direct bij de order opgeslagen en is een aparte tabel `paper_fills` niet nodig. De ontwikkeling van de portfolio (equity curve) wordt berekend uit de opgeslagen orders en candles en hoeft daardoor niet als afzonderlijke snapshots te worden opgeslagen.

Alle portfolio-, positie- en transactiedata wordt persistent opgeslagen. Hierdoor kunnen actieve sessies na een herstart van de backend of de Trading Worker verder worden uitgevoerd.

### 15.5 Frontend

De frontend is uitgebreid met een Paper Trading-pagina. Deze is opgebouwd rond vier stappen: een strategie kiezen, de aannames controleren, de sessie starten en volgen, en de sessie beheren. De pagina is in de browser getest met de echte database en de worker op de server. Een gebruiker kan hier:

- Via een wizard een nieuwe sessie starten met een opgeslagen strategie.
- De actieve portfolio bekijken, met equity, beschikbaar saldo en gerealiseerde en ongerealiseerde PnL.
- Per sessie de koersgrafiek met signalen, de ontwikkeling van de equity en drawdown (met Buy & Hold als vergelijking), open posities, trades, orders en het activiteitenlog bekijken.
- Op een order klikken om het bijbehorende signaal in de koersgrafiek te tonen.
- Zien wanneer de volgende evaluatie plaatsvindt, op basis van de timeframe van de strategie.
- De kosten van de sessie bekijken: resultaat vóór en na kosten en de bruto-opbrengst per trade tegenover de round-trip kosten.
- Met *Go live* een live sessie starten op basis van de sessie (Automated Trading), en schaduwsessies herkennen aan een markering.

Onder de resultaten staat een melding dat het om een simulatie gaat waarbij wordt aangenomen dat orders de markt niet beïnvloeden en volledig worden uitgevoerd. Hiermee wordt de beperking uit paragraaf 7.3 zichtbaar gemaakt voor de gebruiker.

### 15.6 Status van de requirements

| ID     | Status                 | Toelichting                                                                                                       |
| ------ | ---------------------- | ----------------------------------------------------------------------------------------------------------------- |
| FR-01  | Gerealiseerd           | Kraken WebSocket API (v2), OHLC- en tickerdata; naast BTC ook ETH en SOL, in USD en EUR.                          |
| FR-02  | Gerealiseerd           | De strategie wordt uitgevoerd bij iedere candle close van de gekozen timeframe (1m, 5m, 15m, 1h, 4h of 1d).       |
| FR-03  | Gerealiseerd           | Gedeelde execution-kern voor Backtesting en Paper Trading.                                                        |
| FR-04  | Gerealiseerd           | Long-, short- en exitsignalen; bij rule-based strategieën BUY- en SELL-acties.                                    |
| FR-05  | Gerealiseerd           | Iedere verwerkte candle krijgt een ID dat als signal ID aan de order wordt gekoppeld.                             |
| FR-06  | Gerealiseerd           | Virtuele market orders op basis van een geldig signaal.                                                           |
| FR-07  | Gerealiseerd           | Ask bij een buy, bid bij een sell; terugval op de candleprijs met geschatte spread bij verouderde prijzen.        |
| FR-08  | Gerealiseerd           | De taker fee wordt bij iedere order verwerkt, bij shorts ook de margin kosten.                                    |
| FR-09  | Gerealiseerd           | Slippage is instelbaar via de instellingen.                                                                       |
| FR-10  | Gerealiseerd           | Virtueel saldo en open posities per sessie.                                                                       |
| FR-11  | Gerealiseerd           | Entry price, positieomvang en tijdstip van openen worden opgeslagen.                                              |
| FR-12  | Gerealiseerd           | Gerealiseerde en ongerealiseerde PnL, ook tijdens een pauze bijgewerkt.                                           |
| FR-13  | Gerealiseerd           | Signalen, orders, transacties en uitvoeringsgegevens worden opgeslagen.                                           |
| FR-14  | Gerealiseerd           | De portfolio-status staat in de database en blijft behouden na een herstart.                                      |
| FR-15  | Gerealiseerd           | Starten, pauzeren, hervatten en stoppen; daarnaast *Run again*.                                                   |
| FR-16  | Gerealiseerd           | Actieve portfolio met saldo en open posities.                                                                     |
| FR-17  | Gerealiseerd           | Trades en orders met bid, ask, uitvoeringsprijs, fees en slippage.                                                |
| FR-18  | Gerealiseerd           | Equity curve, drawdown en performance-indicatoren.                                                                |
| FR-19  | Niet gerealiseerd      | Orderboekdiepte valt buiten de huidige versie.                                                                    |
| FR-20  | Niet gerealiseerd      | Partial fills vallen buiten de huidige versie.                                                                    |
| FR-21  | Niet gerealiseerd      | Limit orders vallen buiten de huidige versie.                                                                     |
| NFR-01 | Gerealiseerd           | Candles en prijzen worden met de tijdstempel van Kraken verwerkt.                                                 |
| NFR-02 | Gerealiseerd           | Automatisch opnieuw verbinden met oplopende wachttijd; ontbrekende candles worden niet ingehaald.                 |
| NFR-03 | Gerealiseerd           | Unieke vastlegging per candle en een row lock op de sessie.                                                       |
| NFR-04 | Gerealiseerd           | De relatie tussen signaal en order is via het signal ID te controleren.                                           |
| NFR-05 | Gerealiseerd           | Alle portfolio-, positie- en transactiedata staat in PostgreSQL.                                                  |
| NFR-06 | Gerealiseerd           | De strategie-uitvoering draait in de worker op de server, los van de frontend.                                    |
| NFR-07 | Gerealiseerd           | Strategy execution en order execution zijn afzonderlijke onderdelen.                                              |
| NFR-08 | Gerealiseerd           | Signalen ontstaan pas bij de candle close; de uitvoering gebruikt de prijs daarna.                                |
| NFR-09 | Gedeeltelijk           | Er is een activiteitenlog en de prijsbron per order wordt vastgelegd; latency en datagaten worden voor Paper Trading niet gelogd. |
| NFR-10 | Gerealiseerd           | Een Paper Trading-sessie gaat altijd via de gesimuleerde uitvoering (SimulatedVenue). Alleen een live sessie van Automated Trading kan orders naar Kraken sturen; dat vraagt een gekoppelde sleutel, een aparte bevestiging met 2FA en `LIVE_TRADING_ENABLED`. |
| NFR-11 | Gerealiseerd           | Aannames zijn zichtbaar bij het starten en per sessie, en aanpasbaar via de instellingen.                         |
| NFR-12 | Gerealiseerd           | Drie munten in USD en EUR en alle vier strategy principles, inclusief pairs trading.                              |

### 15.7 Bijgewerkte evaluatie van de haalbaarheid

| Onderdeel                     | Beoordeling na realisatie        | Onderbouwing                                                                                                                                  |
| ----------------------------- | -------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| Exchange-integratie           | Gerealiseerd                     | De Kraken WebSocket-verbinding draait als backendproces op de server en verbindt automatisch opnieuw.                                        |
| WebSocket-uitvoeringsomgeving | Gerealiseerd                     | De worker draait server-side als systemd-service, onafhankelijk van de computer van de gebruiker.                                            |
| Strategie-integratie          | Gerealiseerd                     | Dezelfde strategielogica en execution-kern worden gebruikt voor backtesting en Paper Trading.                                                 |
| Execution simulation          | Gerealiseerd op niveau 2         | Bid/ask, fees en slippage worden meegenomen. Orderboekdiepte en partial fills (niveau 3 en 4) zijn niet gerealiseerd.                         |
| Portfolio management          | Gerealiseerd                     | Saldi, posities, orders en transacties worden persistent opgeslagen en blijven behouden na een herstart.                                      |
| Commerciële mogelijkheden     | Ongewijzigd                      | Afhankelijk van goedkeuring door Kraken en een toekomstige handelsintegratie.                                                                 |
| Architectuur                  | Gerealiseerd                     | De bestaande React-frontend, FastAPI-backend en PostgreSQL-database zijn uitgebreid met een Market Data Module en een Paper Trading Module. |
| Validatie met echte orders    | Gebouwd, nog geen uitkomst       | De schaduwsessie vergelijkt Paper Trading per order met een live sessie. Een schaduwsessie loopt sinds 13 december 2026 mee, maar er is nog geen echte order geplaatst. |

De werking is gecontroleerd met unit tests voor onder andere de execution-kern, het voorkomen van dubbele orders, het koppelen van signal IDs, het bijwerken van gepauzeerde sessies en het opnieuw starten van een gestopte sessie.

### 15.8 Niet gerealiseerd

- Het registreren van latency en datagaten in execution logs voor Paper Trading (NFR-09).
- Het inhalen van candles die tijdens een verbindingsverlies zijn gemist.
- Orderboekdiepte, partial fills en limit orders (FR-19, FR-20 en FR-21).
- De validatie van gesimuleerde trades met historische micro-tickdata, zoals voorgesteld door de expert (paragraaf 7.3).
- De validatie met echte uitvoeringen via de schaduwsessie: gebouwd en gestart, maar nog zonder echte order.
- Het onderzoeken van schaalbaarheid bij meerdere gebruikers, zoals beschreven in paragraaf 12.3.

---

## 16. Conclusie

Dit onderzoek had als doel te bepalen hoe Paper Trading binnen StratForge kan worden geïntegreerd, zodat gebruikers hun bestaande tradingstrategieën kunnen testen op actuele cryptocurrency-marktdata zonder daadwerkelijk financiële transacties uit te voeren.

Uit de analyse van de bestaande applicatie blijkt dat StratForge al beschikt over een React-frontend, een FastAPI-backend, een PostgreSQL-database en functionaliteit voor het configureren en backtesten van strategieën op historische marktdata. Deze bestaande functionaliteit vormt een goede basis voor Paper Trading. De belangrijkste uitbreiding is het toevoegen van een voorziening voor realtime marktdata en een afzonderlijke component voor het simuleren van orderuitvoering en het beheren van een virtuele portfolio.

Op basis van de vergelijking van verschillende cryptocurrency exchanges is Kraken geselecteerd voor de technische verkenning. Kraken biedt publieke WebSocket-functionaliteit waarmee onder andere ticker-, trade-, OHLC- en orderboekgegevens realtime kunnen worden ontvangen. Daarnaast sluit het BTC/USD-handelspaar aan op de huidige onderzoeksafbakening. Ook het Kraken API Partner Program speelde mee in de keuze, vanwege de mogelijke commerciële kansen voor een toekomstige handelsintegratie. Deelname aan dit programma en eventuele commissies zijn echter afhankelijk van goedkeuring door Kraken en vormen geen gegarandeerde inkomstenbron.

De technische verkenning van de Kraken API is uitgevoerd binnen de bestaande StratForge-applicatie. Hierbij is onderzocht hoe een WebSocket-verbinding tot stand kan worden gebracht en waar deze binnen de architectuur het beste kan draaien. Een belangrijke uitkomst is dat de verbinding bij voorkeur als backendproces op een server moet draaien. Hierdoor is de ontvangst van realtime marktdata niet afhankelijk van de computer van een gebruiker en ontstaat een betere basis voor continue verwerking en ondersteuning van meerdere gebruikers.

Voor de integratie van Paper Trading is de bestaande strategielogica hergebruikt. De strategie genereert op basis van binnenkomende marktdata signalen. Een afzonderlijke Paper Trading-component verwerkt deze signalen door virtuele orders uit te voeren, rekening houdend met de bid-ask spread, trading fees en slippage. De virtuele portfolio wordt daarbij bijgewerkt en persistent opgeslagen, zodat saldi, posities en transacties behouden blijven.

**Antwoord op de hoofdvraag:** Paper Trading is binnen StratForge geïntegreerd door realtime marktdata via de Kraken WebSocket in een backendproces op de server te ontvangen, de bestaande strategiefunctionaliteit te hergebruiken voor het genereren van handelssignalen en een afzonderlijke Paper Trading-component verantwoordelijk te maken voor het simuleren van orders en het beheren van een virtuele portfolio. Op deze manier kunnen gebruikers hun strategieën testen onder actuele marktomstandigheden, zonder financieel risico te lopen.

**Gerealiseerd en niet gerealiseerd.** De voorgestelde architectuur is gerealiseerd. De strategielogica en execution-kern worden gedeeld tussen backtesting en Paper Trading, orders worden gesimuleerd op basis van bid/ask, trading fees en slippage, en ieder signaal heeft een unieke ID, waardoor dubbele orders worden voorkomen. Alle Must- en Should-requirements zijn gerealiseerd, met uitzondering van het volledig registreren van latency en datagaten (NFR-09). De Could-requirements (orderboekdiepte, partial fills en limit orders) zijn niet gerealiseerd. De applicatie ondersteunt drie munten in USD en EUR, zes timeframes en alle vier strategy principles, en is in de browser getest.

Paper Trading is daarmee ook de technische tussenstap naar automatisch handelen met echt geld gebleken. Automated Trading gebruikt dezelfde engine, dezelfde candle claim en dezelfde portfolioberekening, en voegt alleen een echte uitvoeringslaag toe. De schaduwsessie maakt het mogelijk de simulatie met echte uitvoeringen te valideren; een schaduwsessie loopt sinds 13 december 2026 mee met de praktijktest, maar die heeft nog geen order geplaatst.

## 17. Bronnen

### CMD Methods

- CMD Methods – Expert Interview: https://cmdmethods.nl/cards/library/expert-interview
- CMD Methods – Interview: https://cmdmethods.nl/cards/library/interview
- CMD Methods - Proof of Concept: https://cmdmethods.nl/cards/workshop/proof-of-concept
- CMD Methods - Requirements List: https://cmdmethods.nl/cards/stepping-stones/requirements-list
- ICT Methods - Available Product Analysis https://ictresearchmethods.nl/library/available-product-analysis/

### Exchange-documentatie

**Kraken**
- Kraken Developers. (2026, 13 november). Spot WebSocket Introduction. https://docs.kraken.com/exchange/guides/websockets/introduction
- Kraken. (z.d.). Kraken Broker Program. https://www.kraken.com/institutions/api-partner

**Bitvavo**
- Introduction | BitVavo API Docs. (z.d.). https://docs.bitvavo.com/docs/ws-market-data-pro-api/introduction/

**Coinbase**
- Coinbase Developer Documentation. (2026, 10 november). Exchange WebSocket Rate Limits. https://docs.cdp.coinbase.com/exchange/websocket-feed/rate-limits

**Hyperliquid**
- Hyperliquid 101 for non-crypto audiences | Hyperliquid Docs. (z.d.). Hyperliquid Docs. https://hyperliquid.gitbook.io/hyperliquid-docs/about-hyperliquid/hyperliquid-101-for-non-crypto-audiences 
