# Interview – Risicobeheersing bij Automated Trading binnen StratForge

**Afgenomen op:** 13 december, gedurende 1 uur fysiek op Papendal.

*Vervolginterview op Bijlage A (Paper Trading). Methode: Expert Interview, zie paragraaf 6.5 van het onderzoek naar Automated Trading.*

## Introductie

Bedankt dat u opnieuw tijd wilt vrijmaken. In het vorige interview hebben we het gehad over Paper Trading. Die functionaliteit is inmiddels gerealiseerd: strategieën draaien continu op live candle-data van Kraken, met gesimuleerde orders, fees en slippage.

De volgende stap is Automated Trading: dezelfde strategieën plaatsen echte orders via de API van Kraken. In de eerste versie is dat een Proof of Concept op mijn eigen Kraken-account, met kleine bedragen, alleen long op de spotmarkt en met market orders op candle close. De API-sleutel heeft geen recht om geld op te nemen.

Bij Paper Trading heeft een fout geen financiële gevolgen. Bij echte orders moet het systeem zichzelf en de gebruiker beschermen. Ik wil graag uw ervaring gebruiken om te bepalen welke limieten, automatische stops en noodmaatregelen nodig zijn.

## Thema 1 – Van Paper Trading naar echt geld

**1.1 Welke verschillen tussen Paper Trading en live trading verwacht u bij een strategie die op candle close met market orders handelt?**
Bij market orders op candle close verwacht ik vooral verschillen in de executie. 
Qua timing: het signaal wordt pas berekend nadat de candle sluit, en daarna gaat de order de deur uit. Hier zit dus altijd vertraging tussen. Paper trading rekent vaak met de close-prijs zelf, zonder rekening te houden met deze vertraging. In de praktijk zal dit tot een te optimistisch resultaat leiden.
Spread en diepte: een market order betaalt de halve spread plus market impact. Bij kleine bedragen is de impact verwaarloosbaar, maar bij kleine coins en buiten Europese en Amerikaanse handelsuren kan de spread al gauw wel groter worden.
Selectie-effect: signalen vanuit een strategie ontstaan vaak juist bij grote prijsbewegingen. Op deze momenten is de spread vaak groter en de slippage ook groter dan gemiddeld. Een gemiddeld slippage-percentage in de simulatie onderschat deze kosten, juist van de trades die het meeste meetellen in je resultaten.
Gedrag: met echt geld gaan mensen toch vaak ingrijpen als resultaten tegen lijken te vallen. Dit is ook een afwijking van een simulatie.

**1.2 Kraken rekent in het laagste niveau 0,80% taker fee per trade. Hoe beïnvloedt dat volgens u welke strategieën live zinvol zijn, en hoe zou u dat de gebruiker laten zien?**
Fees zijn waarschijnlijk de belangrijkste factor. Een round trip (kopen en later weer verkopen) kost twee keer de taker fee, en slippage kan ook twee keer effect hebben op je resultaat. Een strategie heeft dan per trade een verwachte opbrengst nodig die daar ruim boven ligt. Dat sluit strategieen met hoge frequenties (op candles van bijvoorbeeld 1 minuut) in de praktijk uit. Strategieen met weinig trades, een langere horizon en een grote verwachte opbrengst per trade blijven over.
Wat ik de gebruiker hierom zou laten zien:
- gemiddelde bruto-opbrengst per trade; naast de round-trip kosten (met een break-even lijn?)
- resultaat voor en na kosten naast elkaar
- turnover per jaar x kosten per round trip (jaarlijkse kosten)
- waarschuwing als verwachte edge per trade kleiner is dan bijvoorbeeld 2x de round-trip kosten

**1.3 Hoe lang en onder welke voorwaarden zou een strategie in Paper Trading moeten draaien voordat u hem live zou zetten?**
*Denk aan: minimaal aantal trades, minimale periode, welke metrics (bijvoorbeeld maximale drawdown) moeten binnen welke grens blijven?*
Ik zou de grens vooral laten afhangen van het aantal trades, niet alleen de duur.
- Minimaal 30-50 afgeronde trades; daaronder zegt een gemiddelde statistisch weinig. Met weinig waarnemingen kan je een goede strategie niet onderscheiden van geluk.
- Qua tijd zou ik zeggen minimaal 2-4 weken. Al weet je in deze periode nog steeds niet zeker dat de strategie in meerdere marktomstandigheden is getest.
-Criteria: ik zou zeggen dat de maximale drawdown binnen 1,5x wat de backtest voorspelde moet blijven, maar dit is subjectief. Het netto resultaat na kosten moet wel positief zijn, en de overige metrics moeten binnen een redelijke bandbreedte van de backtest vallen (winrate, gemiddelde trade, aantal trades per week). Valt paper trading duidelijk slechter uit dan de backtest, wijst dit op overfitting.
-Belangrijk om in het achterhoofd te houden: paper trading is vooral een test van het systeem (draait het stabiel, kloppen de signalen), en maar beperkt een test of de strategie winstgevend is. Daarvoor is de steekproef bijna altijd te klein, of moet je het langdurig laten lopen.

**1.4 Hoe zou u de live resultaten vergelijken met een Paper Trading-sessie met dezelfde strategie, om de simulatie te valideren?**
Laat dezelfde strategie tegelijk live en in paper draaien op dezelfde data. Dan kan je trades vergelijken:
- Zit hetzelfde signaal op dezelfde timestamp?
- Wat is het verschil tussen prijs op beslismoment en de werkelijke fill-prijs?
- Hoe zit de verdeling van slippage eruit (gemiddelde, 75%, 90%, etc.)
- Cumulatief verschil in PnL tussen live en paper trading.

## Thema 2 – Limieten per order, sessie en gebruiker

**2.1 Welke limieten zou u minimaal instellen voordat een order wordt verstuurd?**
*Denk aan: maximale ordergrootte, maximaal deel van het saldo per sessie, maximaal aantal orders per uur of per dag.*
-Maximale ordergrootte
-Maximale totale exposure per sessie
-Maximale aantal orders per uur en per dag
-Prijscontrole: weiger als de laatst bekende prijs meer dan X% afwijkt van referentieprijs
-Duplicaatcontrole: niet twee keer dezelfde order voor dezelfde candle
-Saldocontrole: is er genoeg saldo, inclusief fees. Voldoet de order aan de minimale ordergrootte?

**2.2 Hoe zou u een maximaal verlies vastleggen: per dag, per sessie of beide? Als bedrag of als percentage? En wat moet er gebeuren als die grens wordt bereikt?**
Per dag en per sessie. Wanneer die grens wordt bereikt, pauzeer de sessie en geef de gebruiker een melding.

**2.3 Moet de gebruiker deze limieten zelf kunnen kiezen, of moet het systeem vaste bovengrenzen hebben die de gebruiker niet kan verhogen?**
Beide.

**2.4 Hoe zou u omgaan met slippage bij market orders? Zou u een order weigeren als de bid/ask-spread op het moment van versturen te groot is, en zo ja, vanaf welke spread?**
Ja, een vaste drempel is lastig te bepalen. Een drempel relatief aan de 'normale' spread is beter, bijvoorbeeld 3x de mediaan van de afgelopen dag, met een absolute bovengrens.
Log ook elke geweigerde order; want deze orders veranderen de strategie. Dit kan live resultaten ook doen afwijken van paper.

## Thema 3 – Automatisch stoppen

**3.1 In welke situaties moet een live sessie automatisch pauzeren of stoppen?**
*Voorbeelden om voor te leggen: verouderde marktdata (bij Paper Trading geldt nu een grens van 30 seconden), herhaaldelijk geweigerde orders, een verschil tussen de database en het saldo bij Kraken, onverwachte fouten van de API.*
-Verouderde marktdata; 30 seconden is een prima grens
-Gaten in candle data
-Herhaaldelijk geweigerde orders
-Verschil in saldo of posities tussen de database en bij Kraken, als dit er is moet het systeem niet handelen.
-Onverwachte API fouten, rate-limit overschrijdingen, problemen met authenticatie
-Bereikte verlies- of drawdown-grens
-Afwijkend gedrag (veel meer orders of grotere posities dan normaal)
-Status van Kraken (bijvoorbeeld onderhoud)

**3.2 Wanneer is pauzeren genoeg (geen nieuwe orders, posities blijven staan) en wanneer moeten open posities ook worden gesloten?**
Bij een technisch probleem (verouderde data, API storing)

**3.3 Na hoeveel opeenvolgende fouten of geweigerde orders zou u stoppen? Is één keer genoeg, of zijn er fouten waarbij een nieuwe poging verstandig is?**
Hangt af van de fout, tijdelijke fouten kan je opnieuw proberen, fouten als onvoldoende saldo niet.

**3.4 Mag een gepauzeerde sessie vanzelf hervatten, bijvoorbeeld als de marktdata weer actueel is, of moet de gebruiker altijd zelf hervatten?**
Ook hier hangt het af van de fout.

## Thema 4 – Noodstop (kill switch)

**4.1 Wat moet een noodstop precies doen?**
*Doorvragen: alleen nieuwe orders blokkeren, open orders annuleren, of ook alle posities sluiten met een market order?*
Twee niveaus: stop (blokkeer nieuwe orders en annuleer open orders), stop + afbouwen (sluit daarnaast alle posities)

**4.2 Hoe voorkomt u dat een noodstop zelf schade aanricht, bijvoorbeeld door in een illiquide markt alles tegelijk met een market order te verkopen?**
Afbouwen ipv direct dumpen, spread- en dieptecontrole (ook bij de noodstop)

**4.3 Moet er naast een noodstop per gebruiker ook een noodstop voor het hele platform zijn, bijvoorbeeld bij een storing bij Kraken?**
Ja; pauzeer dan alle sessies.

## Thema 5 – Storingen en open posities

**5.1 De worker op de server voert de strategieën uit. Wat moet er gebeuren met open posities als de worker uitvalt, en hoe snel moet dat worden opgemerkt?**
Dit moet binnen 1 candle worden opgemerkt, en als het kan natuurlijk sneller. Sluit open posities niet direct, maar geef de gebruiker wel direct een melding, en annuleer open orders.

**5.2 Zou u bij Kraken een beschermende order (bijvoorbeeld een stop-loss) laten staan, zodat een positie ook beschermd is als StratForge niet draait? Wat zijn daarvan de nadelen?**
Bied het als optie aan, dit beschermt de positie als StratForge niet draait.

**5.3 Na een herstart vergelijkt StratForge de database met het werkelijke saldo en de open orders bij Kraken (reconciliatie). Wat moet er gebeuren bij een verschil: de stand van Kraken overnemen, de sessie pauzeren, of de gebruiker laten kiezen?**
Neem de stand van Kraken over, want dat is wat je echt bezit. Maar pauzeer daarna eerst de sessie.

**5.4 Hoe gaat u om met een order waarvan na een verbroken verbinding niet bekend is of hij is geplaatst?**
Geef elke order een eigen client order ID, en sla die op in de database met een status. Na een timeout of verbroken verbinding moet de order niet opnieuw verstuurd worden. Vraag via open orders op of een order met dit ID bestaat, er dit na een wachttijd nog steeds geen update over de order is, verstuur dan de order opnieuw of laat het signaal vervallen. Na een aantal pogingen die een onduidelijke status opleveren, pauzeer dan de sessie en meld het aan de gebruiker.

## Thema 6 – Monitoring en informatie aan de gebruiker

**6.1 Welke gebeurtenissen moeten direct aan de gebruiker worden gemeld, en via welk kanaal (in de app, e-mail)?**
Houd de meldingen schaars, anders worden ze genegeerd. E-mail alleen voor wat actie vraagt. Wat ik direct zou melden zijn:
- elke automatische pauze of stop
- een bereikte verliesgrens
- een activering van de noodstop
- uitval van de worker
- een verschil tussen database en kraken (saldo, posities)
- een order met onbekende status (na aantal pogingen)
- fouten met API sleutel of toestemmingen

**6.2 Welke risico's en kosten moet een gebruiker volgens u zien en bevestigen voordat een live sessie start?**
- Inzet en maximaal verlies (ingestelde limieten)
- Kosten (fee per trade, verwachte round-trip kosten)
- Paper-resultaten (Met hun beperkingen)
- Wat het systeem doet bij storingen
- Dat het om echt geld gaat, met een expliciete bevestiging

**6.3 Welke logging en monitoring zijn bij echte orders nodig, bovenop wat u in het vorige interview noemde (execution logs, gaten in de data, latency)?**
- Volledige orderlevenscyclus
- Ruwe API-requests en responses
- Uitkomsten van reconciliatie
- Metrics (slippage vs verwachtte slippage, verschil tussen live en paper, percentage geweigerde orders, gebruik van rate limit, etc.)
- Tijd

## Thema 7 – Eigen ervaring en afsluiting

**7.1 Hoe heeft u risicobeheersing opgelost in de trading-systemen waar u zelf mee heeft gewerkt? Wat ging daar mis of bijna mis?**
-

**7.2 Als u drie maatregelen moet kiezen die er in de Proof of Concept zeker in moeten zitten, welke zijn dat?**
- Harde pre-trade limieten
- client order ID's, geen blind herversturen, en bij elke twijfel over de werkelijke stand pauzeren
- Een noodstop die altijd werkt
**7.3 Welke maatregelen kunnen wachten tot een latere versie?**
- slim afbouwen van posities bij noodstop
- automatisch hervatten na pauzes
- relatieve spread-drempels
- platformbrede noodstop.

**7.4 Zijn er bronnen of onderwerpen die u aanraadt om verder te onderzoeken?**
 Bronnen en onderwerpen die ik aanraad:

- MiFID II, RTS 6 (Gedelegeerde Verordening (EU) 2017/589): de Europese eisen aan algoritmisch handelen. Er staan concrete eisen in voor pre-trade controls, kill functionality en monitoring. Een heel bruikbare checklist, ook al is het juridisch niet op StratForge van toepassing.
- FIA, "Best Practices for Automated Trading Risk Controls and System Safeguards": een praktisch overzicht van gangbare risicocontroles.
- SEC-rapport over Knight Capital (2013): een goede casus.
- Bailey, Borwein, López de Prado & Zhu, "The Probability of Backtest Overfitting", en Bailey & López de Prado, "The Deflated Sharpe Ratio": over de vraag wanneer een strategie statistisch echt beter is dan toeval.
- López de Prado, Advances in Financial Machine Learning: vooral de hoofdstukken over backtesting.
- Perold (1988), "The Implementation Shortfall": de basis voor het meten van het verschil tussen paper en live.
- De API-documentatie van Kraken: vooral CancelAllOrdersAfter, cl_ord_id/userref, de validate-parameter (een order testen zonder hem te plaatsen), rate limits en minimale ordergroottes.

