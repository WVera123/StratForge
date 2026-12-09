# Interview – Haalbaarheid Paper Trading binnen StratForge

**Afgenomen op:** 18 november, gedurende 1 uur fysiek op Papendal.

## Introductie

Bedankt dat u tijd wilt vrijmaken voor dit interview.

Voor mijn minor onderzoek ik de technische haalbaarheid van het toevoegen van een Paper Trading-functionaliteit aan StratForge. StratForge is een platform waarop gebruikers cryptocurrency tradingstrategieën kunnen configureren en backtesten.

Het doel is om te onderzoeken of bestaande strategieën ook continu kunnen worden uitgevoerd op basis van realtime marktdata, zonder dat er daadwerkelijk financiële transacties plaatsvinden.

Voor de Proof of Concept wordt één cryptocurrency gebruikt, in combinatie met het  strategieprincipe als Trend Following worden orders binnen StratForge gesimuleerd.

Ik wil graag uw expertise gebruiken om inzicht te krijgen in de technische mogelijkheden, aandachtspunten en mogelijke valkuilen.

## Thema 1 – Ervaring en achtergrond

**1.1 Kunt u iets vertellen over uw ervaring met cryptocurrency trading, exchange-integraties of algorithmic trading?**
   
Als econometrist heb ik veel kennis van kwantitatief modelleren, machine learning en statistiek. Voor wat betreft algorithmic trading heb ik zelf onderzoek gedaan naar diverse crypto currency trading systemen, met behulp van machine learning. Hiervoor heb ik een gradient boosting model gebruikt, wat een model is dat complexe patronen in data kan herkennen.

**1.2 Met welke exchanges en API-integraties heeft u gewerkt?**

Ik heb met behulp van de API van de gedecentraliseerde exchange hyperliquid een database gebouwd waarmee ik onderzoek heb kunnen doen. Deze database bestond uit ongeveer 250 miljoen observaties van crypto tick-data met een tijdsinterval van 1 minuut.

**1.3 Heeft u ervaring met het ontwikkelen of gebruiken van backtesting- of paper trading-systemen?**

Ja, met het ontwikkelen en gebruiken van een backtest systeem. Ik heb zelf diverse backtests gecodeerd om hypotheses te testen met behulp van crypto-currency data. Door mijn opleiding heb ik veel kennis van correcte methodiek hiervoor, met name om overfitting en lookahead bias te voorkomen. Dit zijn twee factoren waardoor backtests vaak resultaten opleveren die te mooi om waar lijken te zijn. Verder heb ik door vakken over portfolio optimalisatie kennis over waarover de backtest beoordeeld moet worden. Het is erg belangrijk voor een backtest om te weten wat relevante metrics zijn, om de backtest goed te kunnen interpreteren.

## Thema 2 – Realtime market data

**2.1 Welke marktgegevens zijn minimaal noodzakelijk om een tradingstrategie betrouwbaar op live data uit te voeren?**

Dat ligt heel erg aan je strategie. Stel de strategie neemt alleen de prijsdata van de vorige 2 uren als input, dan is het voor een live implementatie alleen nodig om elk uur de live data te verversen, en vervolgens het model op basis van de live data een beslissing te laten nemen. Bij strategieen die op lagere timeframes opereren, is het ook nodig om het livesysteem sneller data op te laten halen en vaker te verversen.

**2.2 Is het voor een eerste implementatie voldoende om candle-data te gebruiken, of zijn trades en order-book data noodzakelijk?**

Voor een simpele Trend Following of Mean Reversion strategie is candle-data waarschijnlijk voldoende, maar het kan wel moeilijk zijn om hier een edge (voordeel op de markt) uit te kunnen halen. Voor de order execution is het wel belangrijk dat er niet alleen naar de close-prijs van candles wordt gekeken, omdat er mogelijk nog extra kosten kunnen komen door slippage 

## Thema 3 – Trade execution simulation

**3.1 Welke factoren zijn belangrijk om een gesimuleerde order zo realistisch mogelijk uit te voeren?**

De latency: tijd tussen het signaal om te handelen, en wanneer de handeling daadwerkelijk wordt uitgevoerd. Verder; de slippage: het verschil in prijs wat ontstaat door de latency of bij lage liquiditeit, waardoor je mogelijk minder winst dan gepland maakt op die transactie. Als je handeling langzamer uitgevoerd wordt dan verwacht, kan je meer betalen dan gepland. Als er lage liquiditeit is, kan het zijn dat jouw order de prijs opdrijft waardoor je op een deel van je order een hogere prijs moet betalen. Ook de spread is belangrijk; dit is het verschil in de prijs waarvoor de asset is te kopen en te verkopen, de bid and ask. Verder is het erg belangrijk om rekening te houden met transactiekosten. Een model dat zonder transactiekosten winst maakt doet dit met transactiekosten lang niet altijd.

**3.2 Hoe zou u de uitvoeringsprijs van een market BUY- of SELL-order bepalen?**

Op de beurs kan je een asset kopen voor de 'ask'-prijs en verkopen tegen de 'bid'-prijs. Om een accurate uitvoeringsprijs te krijgen zou ik een aanname doen op de hoeveelheid slippage die je verwacht te hebben. Dit zou ik definieren in de vorm van basis points, 1 BPS = 0.01%. Ik zou dan als je een strategie aan het onderzoeken bent een sensitivity analysis uitvoeren; wat doet een bepaald slipapge percentage met mijn backtest?

**3.3 Hoe belangrijk zijn spread, slippage en transaction fees voor de betrouwbaarheid van Paper Trading?**

Heel erg belangrijk. Voor de Proof of concept zou ik me focussen op transaction fees, aangezien deze het meeste effect zullen hebben op je resultaten. Met name als er met niet extreem hoge bedragen wordt gehandeld. Spread and slippage zou ik wel rekening mee houden, en kijken wat voor effect het heeft op je resultaat.

**3.4 Wanneer is het noodzakelijk om order-book depth en partial fills te simuleren?**

Dit is met name belangrijk bij crypto coins met lage liquiditeit. Als niet je gehele order uitvoerbaar is, omdat er te weinig aanbod is, moet daar rekening mee gehouden worden in een live test. Als je slechts de helft van je order kan uitvoeren, kan dit grote effecten hebben op de resultaten van je strategie.

**3.5 Welke beperkingen blijven bestaan wanneer orders uitsluitend intern worden gesimuleerd?**

Je weet niet wat de market impact is; hoe erg jouw orders de prijs van de asset beinvloeden. Verder zijn de entries van je posities in een live test vaak perfect zoals gepland, terwijl dit in praktijk niet altijd gebeurt.

**3.6 Hoe zou u de betrouwbaarheid van de gesimuleerde uitvoering testen?**

Dit kan door de trades van de paper trading engine te plotten op micro-tick niveau, met historische data. Dan kan vervolgens achteraf worden gekeken of er in de seconden na de gesimuleerde trade daadwerkelijk volume op de exchange was verhandeld tegen de gesimuleerde prijs.

## Thema 4 – Architectuur en integratie

**4.1 Zou u de bestaande strategie-logica hergebruiken voor zowel Backtesting als Paper Trading? Waarom wel of niet?**

Ja, eigenlijk moet de strategie met dezelfde code kunnen worden uitgevoerd voor zowel de backtest als voor het paper traden. Hiermee voorkom je inconsequenties tussen de geteste strategie en de strategie voor het papertraden. Als de strategieen verschillen, kan je niet goed beoordelen wat voor effect slippage en spreads op je resultaten hebben.

**4.2 Hoe zou u de scheiding tussen Strategy Execution en Order Execution ontwerpen?**

De strategy execution is vooral de achterkant van de strategie; op basis van de prijsdata worden koop en verkoopsignalen bedacht. De order execution houdt rekening met je openstaande posities, hoeveelheid beschikbaar kapitaal, transactiekosten en past je positie aan.

**4.3 Welke verantwoordelijkheden moeten volgens u binnen een afzonderlijke Paper Trading Module vallen?**

Het beheren van de virtuele balans (cash, open posities in assets), het toepassen van aannames rondom slippage/transactiekosten/spreads, het genereren van execution logs (wanneer een trade wordt gefilled), en het bijhouden van de open posities en daarmee de totale profit/loss.

**4.4 Welke gegevens moeten persistent worden opgeslagen om Paper Trading betrouwbaar te laten functioneren?**

De huidige staat van het portfolio (balans), de open posities (asset, entry price, size, timestamp, long/short), en een trade log.

**4.5 Hoe kan het systeem ervoor zorgen dat actieve strategieën en open posities behouden blijven na een backend restart?**

Ik zou zeggen door de state van het portfolio bij te houden in een database.
## Thema 5 – Betrouwbaarheid en risico's

**5.1 Wat zijn volgens u de grootste technische risico's bij het bouwen van een Paper Trading-systeem?**

Latency issues en lookahead bias. Ook moet de database in sync blijven met de daadwerkelijke marktdata.

**5.2 Welke situaties kunnen ertoe leiden dat de gesimuleerde resultaten sterk afwijken van echte handelsresultaten?**

Verkeerde aannames rondom slippage en transactiekosten, periodes met extreem lage liquiditeit waardoor er veel slippage ontstaat, en andere extreme marktomstandigheden.

**5.3 Hoe zou u voorkomen dat een strategie meerdere keren dezelfde order uitvoert door dubbele of vertraagde signalen?**

Door elk signaal van een strategie een uniek label te geven en dit label terug te laten keren bij de order, en te zorgen dat er geen dubbele labels ontstaan.

**5.4 Welke monitoring en logging zijn noodzakelijk?**

Execution logs, monitoring van gaten in de data en een latency tracker.
## Thema 6 – Advies en prioriteiten

**5.5 Welke functionaliteiten zou u absoluut opnemen in een eerste werkende versie?**

Scheiding van de strategie en de executie, data invoer via de websockets, market orders op de candles, een procentuele aanname voor transactiekosten en slippage, en opslag van trades en een virtueel portefeuille in een database.

**5.6 Welke functionaliteiten zou u pas in een latere fase ontwikkelen?**

Simulatie van orderbook data, limit orders en meerdere strategieen in 1 portfolio.

**5.7  Welke documentatie, bronnen of technische onderwerpen zou u aanraden om verder te onderzoeken?**

Het concept 'event-driven backtesting'.