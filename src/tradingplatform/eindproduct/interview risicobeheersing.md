# Interview – Risicobeheersing bij Automated Trading binnen StratForge

*Vervolginterview op Bijlage A (Paper Trading). Methode: Expert Interview, zie paragraaf 6.5 van het onderzoek naar Automated Trading.*

## Introductie

Bedankt dat u opnieuw tijd wilt vrijmaken. In het vorige interview hebben we het gehad over Paper Trading. Die functionaliteit is inmiddels gerealiseerd: strategieën draaien continu op live candle-data van Kraken, met gesimuleerde orders, fees en slippage.

De volgende stap is Automated Trading: dezelfde strategieën plaatsen echte orders via de API van Kraken. In de eerste versie is dat een Proof of Concept op mijn eigen Kraken-account, met kleine bedragen, alleen long op de spotmarkt en met market orders op candle close. De API-sleutel heeft geen recht om geld op te nemen.

Bij Paper Trading heeft een fout geen financiële gevolgen. Bij echte orders moet het systeem zichzelf en de gebruiker beschermen. Ik wil graag uw ervaring gebruiken om te bepalen welke limieten, automatische stops en noodmaatregelen nodig zijn.

## Thema 1 – Van Paper Trading naar echt geld

**1.1 Welke verschillen tussen Paper Trading en live trading verwacht u bij een strategie die op candle close met market orders handelt?**

**1.2 Kraken rekent in het laagste niveau 0,80% taker fee per trade. Hoe beïnvloedt dat volgens u welke strategieën live zinvol zijn, en hoe zou u dat de gebruiker laten zien?**

**1.3 Hoe lang en onder welke voorwaarden zou een strategie in Paper Trading moeten draaien voordat u hem live zou zetten?**
*Denk aan: minimaal aantal trades, minimale periode, welke metrics (bijvoorbeeld maximale drawdown) moeten binnen welke grens blijven?*

**1.4 Hoe zou u de live resultaten vergelijken met een Paper Trading-sessie met dezelfde strategie, om de simulatie te valideren?**

## Thema 2 – Limieten per order, sessie en gebruiker

**2.1 Welke limieten zou u minimaal instellen voordat een order wordt verstuurd?**
*Denk aan: maximale ordergrootte, maximaal deel van het saldo per sessie, maximaal aantal orders per uur of per dag.*

**2.2 Hoe zou u een maximaal verlies vastleggen: per dag, per sessie of beide? Als bedrag of als percentage? En wat moet er gebeuren als die grens wordt bereikt?**

**2.3 Moet de gebruiker deze limieten zelf kunnen kiezen, of moet het systeem vaste bovengrenzen hebben die de gebruiker niet kan verhogen?**

**2.4 Hoe zou u omgaan met slippage bij market orders? Zou u een order weigeren als de bid/ask-spread op het moment van versturen te groot is, en zo ja, vanaf welke spread?**

## Thema 3 – Automatisch stoppen

**3.1 In welke situaties moet een live sessie automatisch pauzeren of stoppen?**
*Voorbeelden om voor te leggen: verouderde marktdata (bij Paper Trading geldt nu een grens van 30 seconden), herhaaldelijk geweigerde orders, een verschil tussen de database en het saldo bij Kraken, onverwachte fouten van de API.*

**3.2 Wanneer is pauzeren genoeg (geen nieuwe orders, posities blijven staan) en wanneer moeten open posities ook worden gesloten?**

**3.3 Na hoeveel opeenvolgende fouten of geweigerde orders zou u stoppen? Is één keer genoeg, of zijn er fouten waarbij een nieuwe poging verstandig is?**

**3.4 Mag een gepauzeerde sessie vanzelf hervatten, bijvoorbeeld als de marktdata weer actueel is, of moet de gebruiker altijd zelf hervatten?**

## Thema 4 – Noodstop (kill switch)

**4.1 Wat moet een noodstop precies doen?**
*Doorvragen: alleen nieuwe orders blokkeren, open orders annuleren, of ook alle posities sluiten met een market order?*

**4.2 Hoe voorkomt u dat een noodstop zelf schade aanricht, bijvoorbeeld door in een illiquide markt alles tegelijk met een market order te verkopen?**

**4.3 Moet er naast een noodstop per gebruiker ook een noodstop voor het hele platform zijn, bijvoorbeeld bij een storing bij Kraken?**

## Thema 5 – Storingen en open posities

**5.1 De worker op de server voert de strategieën uit. Wat moet er gebeuren met open posities als de worker uitvalt, en hoe snel moet dat worden opgemerkt?**

**5.2 Zou u bij Kraken een beschermende order (bijvoorbeeld een stop-loss) laten staan, zodat een positie ook beschermd is als StratForge niet draait? Wat zijn daarvan de nadelen?**

**5.3 Na een herstart vergelijkt StratForge de database met het werkelijke saldo en de open orders bij Kraken (reconciliatie). Wat moet er gebeuren bij een verschil: de stand van Kraken overnemen, de sessie pauzeren, of de gebruiker laten kiezen?**

**5.4 Hoe gaat u om met een order waarvan na een verbroken verbinding niet bekend is of hij is geplaatst?**

## Thema 6 – Monitoring en informatie aan de gebruiker

**6.1 Welke gebeurtenissen moeten direct aan de gebruiker worden gemeld, en via welk kanaal (in de app, e-mail)?**

**6.2 Welke risico's en kosten moet een gebruiker volgens u zien en bevestigen voordat een live sessie start?**

**6.3 Welke logging en monitoring zijn bij echte orders nodig, bovenop wat u in het vorige interview noemde (execution logs, gaten in de data, latency)?**

## Thema 7 – Eigen ervaring en afsluiting

**7.1 Hoe heeft u risicobeheersing opgelost in de trading-systemen waar u zelf mee heeft gewerkt? Wat ging daar mis of bijna mis?**

**7.2 Als u drie maatregelen moet kiezen die er in de Proof of Concept zeker in moeten zitten, welke zijn dat?**

**7.3 Welke maatregelen kunnen wachten tot een latere versie?**

**7.4 Zijn er bronnen of onderwerpen die u aanraadt om verder te onderzoeken?**

