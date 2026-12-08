# Haalbaarheid van het integreren van Automated Trading binnen StratForge

**Onderzoeksdocument – StratForge**  
**Onderzoeksdatum:** 07 december 2026  
**Onderzoeksgebied:** Openstaande onderzoeksvragen, architectuur en implementatieaanpak van Automated Trading

> **Leeswijzer:** Dit document is opgesteld na de afronding van het Paper Trading-onderzoek en de realisatie van Paper Trading binnen StratForge. Het beschrijft welke onderdelen voor Automated Trading nog moeten worden onderzocht en hoe de functionaliteit kan worden gerealiseerd met de bestaande componenten. Het onderzoek naar de openstaande onderdelen (hoofdstuk 6) is op het moment van schrijven grotendeels nog niet uitgevoerd. De beschreven architectuur en requirements zijn daarom een voorstel, dat na het afronden van dit onderzoek moet worden bijgewerkt.
>
> **Update 07 december 2026:** het onderzoek naar de authenticatie (paragraaf 6.3.1 tot en met 6.3.5) is uitgevoerd. De uitkomst is uitgewerkt tot een implementatievoorstel in paragraaf 8.6 en de requirements in paragraaf 9.3. Het onderzoek naar het beheer van de Kraken API-sleutels (paragraaf 6.3.6) staat nog open.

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

## 6. Wat nog moet worden onderzocht

Een groot deel van de technische basis is aanwezig (zie hoofdstuk 7). De openstaande punten liggen vooral bij de juridische randvoorwaarden, de toegang tot het account van de gebruiker, de verwerking van echte orders en de risicobeheersing. Voor ieder punt is aangegeven waarom het nodig is en met welke methode het kan worden onderzocht.

### 6.1 Wet- en regelgeving

Het automatisch plaatsen van orders voor gebruikers kan worden gezien als het uitvoeren van orders namens klanten of als vermogensbeheer. Binnen de Europese Unie vallen cryptodiensten onder de Markets in Crypto-Assets Regulation (EUR-Lex, 2023). In Nederland houdt de AFM hier toezicht op.

Onderzochte vragen:

- Of StratForge met Automated Trading een vergunningplichtige cryptodienst aanbiedt, en onder welke voorwaarden dit niet het geval is. Bijvoorbeeld wanneer de gebruiker zelf de strategie samenstelt en zelf de opdracht geeft.
- Welke informatie, waarschuwingen en toestemming van de gebruiker nodig zijn.
- Of het API Partner Program van Kraken hierin een rol speelt, bijvoorbeeld doordat Kraken als vergunninghoudende partij optreedt.

**Methode:** Literature Study (Europese regelgeving voor cryptoactiva (MiCA), ESMA-publicaties en de documentatie van Kraken).

*Dit is een verkenning door een student en geen juridisch advies. De uitkomst moet door een jurist of compliance-expert worden bevestigd.*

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

In de voorgestelde architectuur (8.2 en 8.3) voert de worker van StratForge bij iedere candle close de strategie uit en plaatst hij zonder tussenkomst van de gebruiker een order op diens Kraken-account. Toegepast op de richtsnoeren levert dat het volgende beeld op:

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
- **Een expliciet mandaat.** Bij automatische uitvoering geldt de handeling waarmee de gebruiker de automatische uitvoering aanzet, zoals een *auto-follow*-knop, als mandaat (ESMA, 2023, p. 8). Voor StratForge is dat de bevestiging bij *Ga live*.

Ook als StratForge geen vergunning nodig blijkt te hebben, zijn deze punten een goede ondergrens voor zorgvuldige productontwikkeling. Ze zijn daarom als requirements opgenomen (ATN-06, ATN-09 en ATN-10): een duidelijke risicowaarschuwing, een expliciete bevestiging die met tijdstempel wordt vastgelegd, en geen misleidende presentatie van eerdere resultaten. Een geschiktheidstoets is alleen nodig als StratForge portefeuillebeheer of advies verleent.

#### 6.1.4 Rol van het Kraken Broker Program

Kraken heeft in de EU twee CASP-vergunningen van de Central Bank of Ireland, die naar alle EER-landen zijn gepaspoort. Payward Europe Solutions Limited is volgens Kraken bevoegd voor onder meer "orderuitvoering, ontvangst/verzending van orders [...] en portfoliobeheer van crypto-assets" (Kraken, 2026).

Het Kraken Broker Program (voorheen API Partner Program) is volgens Kraken "speciaal gebouwd voor tradingterminals, geautomatiseerde trading en portfoliobeheerplatformen". Partners krijgen toegang tot de API's en liquiditeit van Kraken en ontvangen een commissie op de handel van hun gebruikers (Kraken, z.d.-e). De openbare pagina zegt echter niet dat de vergunning van Kraken ook de dienst van de partner dekt. Een MiCA-vergunning hoort bij de partij die de dienst verleent (EUR-Lex, 2023, art. 59 lid 1). De vergunning van Kraken dekt daardoor de diensten die Kraken zelf aan de gebruiker verleent, zoals bewaring en uitvoering, maar niet vanzelf het automatisch genereren en doorgeven van orders door StratForge.

Het Broker Program lost de vergunningsvraag dus niet vanzelf op. Het kan wel op twee manieren een rol spelen:

1. Het programma bevestigt dat Kraken externe platformen voor geautomatiseerde trading toestaat en ondersteunt. Dat beantwoordt een deel van vraag 6.2.
2. Mogelijk kan Kraken, of een andere vergunninghouder, de gereguleerde dienst zelf verlenen, met StratForge alleen als leverancier van de technologie. Of en onder welke voorwaarden Kraken zo'n constructie aanbiedt, staat niet in de openbare informatie en moet via het contactformulier van het programma worden nagevraagd.

#### 6.1.5 Conclusie en openstaande punten

- Automatisch handelen voor andere gebruikers via de worker van StratForge (scenario A en B) is naar verwachting een vergunningplichtige cryptoactivadienst, waarschijnlijk portefeuillebeheer en anders RTO. Een MiCA-vergunning is voor een studentenproject niet haalbaar.
- Buiten de vergunningplicht blijven vermoedelijk alleen het gebruik voor het eigen account van de ontwikkelaar (scenario E) en een variant waarin StratForge alleen signalen toont en de gebruiker de orders zelf plaatst (scenario D).
- Het Broker Program van Kraken neemt de vergunningsplicht niet over, maar kan een route zijn als Kraken de gereguleerde dienst wil verlenen.

Nog te doen:

- Een **Expert Interview** met een jurist of compliance-expert over scenario B en C. De vraag is vooral of het automatisch doorgeven van orders op basis van regels die de gebruiker zelf heeft opgesteld, RTO of portefeuillebeheer is.
- **Contact met Kraken** over het Broker Program: wie verantwoordelijk is voor de gereguleerde dienst, en of een constructie met Kraken als vergunninghouder mogelijk is.
- Eventueel een **vraag aan de AFM** over de kwalificatie, zodra het ontwerp vastligt.

**Betekenis voor StratForge:** de implementatieaanpak blijft gelijk. Fase 5 (Proof of Concept op het eigen account van de ontwikkelaar) kan zonder vergunning worden uitgevoerd. Fase 7 (aanbieden aan andere gebruikers) is alleen mogelijk met een vergunning, via een vergunninghoudende partner, of in een vorm waarin de gebruiker zelf iedere order plaatst.

### 6.2 Exchange-voorwaarden en accountmogelijkheden

In het Paper Trading-onderzoek is vastgesteld dat publieke marktdata voldoende was, omdat er geen echte orders werden verstuurd. Voor Automated Trading is een account van de gebruiker nodig.

Te onderzoeken:

- Of de API-voorwaarden van Kraken het toestaan dat een externe applicatie met de API-sleutels van een gebruiker handelt, of dat hiervoor deelname aan het API Partner Program nodig is.
- Of en hoe gebruikers via een koppeling (bijvoorbeeld OAuth) toegang kunnen geven in plaats van via een zelf aangemaakte API-sleutel.
- Of **margin trading** voor Nederlandse gebruikers beschikbaar is. Mean reversion-, trend following- en pairs trading-strategieën kunnen een short positie innemen. Op de spotmarkt is dat zonder margin niet mogelijk. Rule-based strategieën werken al met alleen long posities en exits, en zijn daardoor direct geschikt voor de spotmarkt.
- Welke handelsparen geschikt zijn. Paper Trading gebruikt BTC/USD, ETH/USD en SOL/USD, terwijl Nederlandse gebruikers meestal in euro's handelen.
- De minimale ordergroottes, het aantal decimalen per handelspaar, de fee-structuur per handelsvolume en de rate limits voor het plaatsen van orders.

**Methode:** Available Product Analysis (officiële Kraken-documentatie en voorwaarden).

### 6.3 Beveiliging en toegang tot het account

StratForge heeft op dit moment geen inlogfunctionaliteit. De frontend zet bij het opstarten een vaste `user-id` (`1`) in de localStorage, en de backend leest de gebruiker uit een header, een query-parameter of de request body (`user_id: int = Header(...)`). Voor Automated Trading is dit niet acceptabel: iedereen die een `user_id` meestuurt, zou dan orders kunnen plaatsen met het geld van een andere gebruiker.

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

Oorspronkelijk was 2FA optioneel voor accounts die alleen backtesten en Paper Trading gebruiken, in lijn met de risicogerichte aanpak van Solomon (2026). Op 08 december 2026 is gekozen voor verplichte 2FA. Het account bevat strategieën en straks gekoppelde Kraken-sleutels, en met een verplichte tweede factor mag het wachtwoord korter zijn (6.3.2), wat het registreren eenvoudiger maakt.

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

#### 6.3.6 Nog te onderzoeken: beheer van Kraken API-sleutels

- Hoe API-sleutels versleuteld worden opgeslagen, wie ze kan ontsleutelen en waar dat gebeurt. Het uitgangspunt is dat alleen de worker de sleutels gebruikt en dat ze nooit naar de frontend worden gestuurd.
- Welke rechten een API-sleutel minimaal nodig heeft. Een sleutel zonder recht op opnames (withdrawals) beperkt de schade bij een datalek aanzienlijk. Dit sluit aan bij het advies om sleutels zo beperkt mogelijk uit te geven (Mizrachi, 2026).
- Een Security Test van de gerealiseerde authenticatie (fase 1).

**Methode:** Available Product Analysis (Kraken-documentatie over API-sleutelrechten) en Security Test.

**Betekenis voor StratForge:** de keuze voor de authenticatie is gemaakt en kan direct worden gebouwd (fase 1, zie paragraaf 8.6). Dit verbetert ook de huidige applicatie, omdat strategieën, backtests en Paper Trading-sessies dan echt per gebruiker zijn afgeschermd.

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

Te onderzoeken:

- Hoe een order wordt verwerkt als de verbinding wegvalt nadat de order is verstuurd, maar voordat er een bevestiging is ontvangen. De order kan dan wel of niet zijn geplaatst.
- Hoe de positie en het saldo in de database regelmatig worden vergeleken met het werkelijke saldo en de open orders op de exchange (reconciliatie), en wat er gebeurt bij een verschil. Het uitgangspunt is dat de exchange leidend is.
- Hoe wordt omgegaan met wijzigingen die de gebruiker zelf op de exchange doet, zoals handmatig verkopen of geld opnemen.

**Methode:** Available Product Analysis (Kraken order- en executions-API: Kraken, z.d.-a; Kraken, z.d.-c; Kraken, z.d.-d) en Proof of Concept met kleine orders.

### 6.5 Risicobeheersing

Bij Paper Trading heeft een fout geen financiële gevolgen. Bij Automated Trading moet het systeem gebruikers actief beschermen. Het expertinterview uit het Paper Trading-onderzoek benoemt al dat liquiditeit, market impact en gedeeltelijke uitvoering in een live situatie grote invloed kunnen hebben op de resultaten (Bijlage A van het Paper Trading-onderzoek).

Te onderzoeken:

- Welke limieten nodig zijn, zoals een maximale ordergrootte, een maximaal verlies per dag en een maximaal deel van het saldo per sessie.
- Wanneer het systeem automatisch moet stoppen, bijvoorbeeld bij verouderde marktdata, herhaaldelijk geweigerde orders of een verschil bij de reconciliatie.
- Hoe een noodstop (kill switch) werkt waarmee alle automatische sessies worden gestopt en open orders worden geannuleerd.
- Wat er moet gebeuren met open posities wanneer de worker uitvalt.

**Methode:** Expert Interview (vervolginterview met de expert uit het Paper Trading-onderzoek, aangevuld met de vraag hoe risicobeheersing in de eigen trading-systemen is opgelost) en Requirements List.

### 6.6 Testaanpak

Voor de spotmarkt van Kraken is, voor zover bekend bij het schrijven van dit document, geen aparte testomgeving (sandbox) beschikbaar. Kraken biedt wel de mogelijkheid om een order alleen te laten valideren zonder deze te plaatsen.

Te onderzoeken:

- Of de validatieoptie voldoende is om de koppeling te testen.
- Hoe de koppeling met kleine bedragen kan worden getest, en wat de minimale ordergroottes daarvoor betekenen.
- Hoe de resultaten van een Automated Trading-sessie kunnen worden vergeleken met een Paper Trading-sessie met dezelfde strategie. Dit is ook een manier om de realiteit van de Paper Trading-simulatie te valideren, zoals voorgesteld door de expert.

**Methode:** Proof of Concept en Unit Tests met een nagebootste exchange (fake), op dezelfde manier als de bestaande tests voor Paper Trading.

### 6.7 Overzicht

| Onderwerp                         | Nog te onderzoeken | Prioriteit | Methode                                       |
| --------------------------------- | ------------------ | ---------- | --------------------------------------------- |
| Wet- en regelgeving (MiCA, AFM)   | Deels: literatuur uitgevoerd (6.1.1–6.1.5), Expert Interview open | Must | Literature Study, Expert Interview |
| Kraken-voorwaarden en margin      | Ja                 | Must       | Available Product Analysis                    |
| Authenticatie                     | Nee, uitgevoerd (6.3.1–6.3.5) | Must | Literature Study                      |
| Sleutelbeheer Kraken              | Ja                 | Must       | Available Product Analysis, Security Test     |
| Order lifecycle en reconciliatie  | Ja                 | Must       | Available Product Analysis, Proof of Concept  |
| Risicobeheersing                  | Ja                 | Must       | Expert Interview, Requirements List           |
| Testaanpak                        | Ja                 | Should     | Proof of Concept, Unit Tests                  |

## 7. Hergebruik van bestaande componenten

Het belangrijkste architectuurprincipe uit het Paper Trading-onderzoek was *gedeelde strategie, gescheiden uitvoering*. Doordat dit principe is doorgevoerd, hoeft voor Automated Trading vooral het uitvoeringsdeel te worden vervangen. De strategie-uitvoering blijft hetzelfde.

| Bestaand component                                  | Huidige rol                                                                       | Rol bij Automated Trading                                                                                          |
| --------------------------------------------------- | --------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| Kraken WebSocket Client en Market Data Service      | Ontvangt live candles en bid/ask in de worker op de server                        | Ongewijzigd. Levert de candles waarop de strategie wordt uitgevoerd en de prijs voor controles vooraf.             |
| Strategy Module en `StrategyFactory`                | Strategieën en parameters                                                         | Ongewijzigd. Dezelfde opgeslagen strategie wordt uitgevoerd.                                                       |
| Execution Core: `signals`                           | Zet de strategie-uitkomst om naar een doelpositie (long, short of geen positie)   | Ongewijzigd.                                                                                                       |
| Execution Core: `Portfolio` en `CostModel`          | Berekent ordergrootte, fees en PnL                                                | Berekent de gewenste ordergrootte. De werkelijke uitvoering komt van de exchange.                                  |
| Execution Core: `fill_model`                        | Simuleert de uitvoering op bid/ask plus slippage                                  | Blijft in gebruik voor Paper Trading. Wordt gebruikt om vooraf de verwachte prijs te berekenen en achteraf te vergelijken met de werkelijke prijs. |
| `PaperTradingService.on_candle_completed`           | Voert bij iedere candle close de strategie uit voor actieve sessies               | Wordt uitgebreid met live sessies. Dezelfde listener, dezelfde verwerking.                                          |
| Candle claim (`paper_candle_executions`) en signal ID | Voorkomt dat één candle meerdere keren tot een order leidt                      | Het signal ID wordt de eigen order-ID (client order ID) bij Kraken (Kraken, z.d.-a; Kraken, z.d.-c). Hierdoor kan een order na een storing niet twee keer worden geplaatst. |
| Row locks en `transaction()` in de repository       | Serialiseert de worker en de API                                                   | Ongewijzigd en nog belangrijker bij echte orders.                                                                  |
| `recover_sessions`                                  | Herstelt actieve sessies na een herstart                                          | Wordt uitgebreid met reconciliatie: eerst de werkelijke stand bij Kraken ophalen, daarna verder gaan.              |
| Sessiebeheer (pauzeren, hervatten, stoppen, Run again) | Beheert de levenscyclus van een sessie                                         | Hergebruikt. Stoppen sluit de positie met een echte order. *Run again* wordt *Ga live* vanaf een Paper Trading-sessie. |
| Instellingen-snapshot per sessie (NFR-11)           | Legt fees, slippage en kapitaal vast bij de start                                 | Hergebruikt, aangevuld met de risicolimieten en het maximale bedrag voor de sessie.                                |
| Activiteitenlog (`paper_session_activity`)          | Logt starten, pauzeren, stoppen en fouten                                         | Wordt het audit log: iedere verstuurde order, bevestiging, weigering en automatische stop.                         |
| `PaperTradingAnalytics` en aggregatie               | Equity curve, drawdown, metrics, gecombineerde portfolio                          | Hergebruikt. De berekening werkt op de opgeslagen orders, ongeacht of deze gesimuleerd of echt zijn.               |
| Frontend: Paper Trading-pagina                      | Wizard, sessielijst, sessiedetails, grafieken, orders met koppeling naar de grafiek | Hergebruikt, met een duidelijke markering van live sessies, een extra bevestigingsstap en de werkelijke uitvoeringsprijzen. |
| Settings-pagina                                     | Fees, slippage, spread, sizing                                                    | Uitgebreid met het koppelen van een Kraken-account en het instellen van risicolimieten.                            |
| Unit tests met een nagebootste repository           | Testen de Paper Trading-keten                                                     | Uitgebreid met een nagebootste exchange voor alle orderuitkomsten.                                                 |

**Betekenis voor StratForge:** de keten van marktdata tot en met het bepalen van een order bestaat al en is getest. De nieuwe onderdelen zitten aan het einde van de keten: het daadwerkelijk versturen van de order, het verwerken van de reactie van de exchange en het bewaken van de risico's. Daarnaast is authenticatie nodig voor de hele applicatie.

## 8. Voorgestelde architectuur

### 8.1 Uitvoeringslaag als vervangbaar onderdeel

De `PaperExecutionService` combineert nu het bepalen van een order met het simuleren van de uitvoering. Het voorstel is om de uitvoering los te maken via een gemeenschappelijke interface, een **execution venue**:

- **SimulatedVenue:** de huidige werking. Gebruikt `fill_model` en voert de order direct volledig uit. Wordt gebruikt voor Paper Trading.
- **KrakenVenue:** verstuurt de order naar Kraken en geeft een order met de status *pending* terug. De uitvoering komt later binnen via de exchange.

Op basis van de modus van de sessie (`paper` of `live`) wordt de juiste venue gekozen. Alle stappen daarvoor, zoals het uitvoeren van de strategie, het claimen van de candle en het berekenen van de ordergrootte, blijven hetzelfde. Dit is dezelfde gedachte als bij de gedeelde execution-kern voor backtesting en Paper Trading: *backtest, paper en live verschillen alleen nog in de uitvoeringsomgeving.*

### 8.2 Nieuwe componenten

| Component                    | Taak                                                                                                                                               |
| ---------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Kraken Trading Client        | Ondertekent private API-verzoeken en plaatst, volgt en annuleert orders via de Kraken REST- en/of geauthenticeerde WebSocket API (Kraken, z.d.-a; Kraken, z.d.-c). Voor de geauthenticeerde WebSocket API wordt eerst via de REST API een token opgevraagd (Kraken, z.d.-b).                  |
| Execution Listener           | Ontvangt orderupdates en uitvoeringen van Kraken (Kraken, z.d.-d) en werkt de order, positie en het saldo in de database bij.                                      |
| Risk Manager                 | Controleert iedere order vóór het versturen tegen de limieten van de sessie en de gebruiker, en kan een sessie automatisch stoppen.               |
| Reconciliation Service       | Vergelijkt periodiek en na een herstart de database met het werkelijke saldo en de open orders bij Kraken.                                        |
| Credential Service           | Slaat API-sleutels versleuteld op en stelt ze alleen beschikbaar aan de worker.                                                                    |
| Authenticatie                | Inloggen van gebruikers en het koppelen van alle verzoeken aan een geverifieerde gebruiker, in plaats van een `user_id` in de header. Uitgewerkt in paragraaf 8.6. |

De Kraken Trading Client, de Execution Listener, de Risk Manager en de Reconciliation Service draaien in de bestaande **Market Data Worker** op de server. Deze worker voert de strategieën al uit bij iedere candle close en draait onafhankelijk van de frontend. De backend (API) start en stopt sessies, maar verstuurt zelf geen orders. Hierdoor zijn de API-sleutels alleen nodig in de worker.

### 8.3 Verloop van een signaal tot een echte order

1. Een candle sluit en de Market Data Service meldt dit aan de Paper Trading Engine (bestaand).
2. De engine claimt de candle voor de sessie. Het ID van de claim is het signal ID (bestaand).
3. De strategie wordt uitgevoerd en het signaal wordt omgezet naar een doelpositie (bestaand).
4. De ordergrootte wordt berekend met `Portfolio` en de instellingen van de sessie (bestaand).
5. **Nieuw:** de Risk Manager controleert de order: actuele bid/ask aanwezig, niet groter dan de limieten, voldoende saldo, boven de minimale ordergrootte.
6. **Nieuw:** de order wordt met status *pending* opgeslagen, met het signal ID als eigen order-ID, en daarna naar Kraken verstuurd.
7. **Nieuw:** de Execution Listener ontvangt de bevestiging en de uitvoeringen, en werkt de order, positie, trades en het saldo bij.
8. De equity curve, metrics en grafieken worden zoals bij Paper Trading berekend op basis van de opgeslagen orders (bestaand).

Wanneer de verbinding wegvalt tussen stap 6 en 7, kan via het eigen order-ID bij Kraken worden opgevraagd of de order is geplaatst. Hierdoor wordt de order niet opnieuw verstuurd.

Het onderstaande sequentiediagram toont dit verloop. De geel gemarkeerde onderdelen zijn nieuw; de overige onderdelen bestaan al voor Paper Trading. De nummers in het diagram komen overeen met de stappen hierboven.

![Sequentiediagram: verloop van een signaal tot een echte order](at-sequence-signaal-order.svg)

*De PlantUML-bron van dit diagram staat in [at-sequence-signaal-order.puml](./at-sequence-signaal-order.puml).*

### 8.4 Database-uitbreiding

De bestaande tabellen kunnen grotendeels worden hergebruikt. Voorgestelde uitbreidingen:

| Tabel / kolom                          | Doel                                                                                          |
| -------------------------------------- | --------------------------------------------------------------------------------------------- |
| `paper_sessions.mode`                  | `paper` of `live`. Eventueel wordt de tabel hernoemd naar `trading_sessions`.                  |
| `paper_sessions.risk_limits`           | Vastgelegde risicolimieten per sessie, naast de bestaande instellingen-snapshot.              |
| `paper_orders.exchange_order_id`       | Het order-ID van Kraken.                                                                      |
| `paper_orders.client_order_id`         | De eigen order-ID op basis van het signal ID.                                                 |
| `paper_orders.status`                  | Uitgebreid van `filled`/`rejected` naar de volledige order lifecycle.                         |
| `exchange_fills` (nieuw)               | Iedere (gedeeltelijke) uitvoering met prijs, hoeveelheid en werkelijke fee. In het Paper Trading-onderzoek was een `paper_fills`-tabel voorgesteld; voor echte orders is deze wel nodig. |
| `exchange_credentials` (nieuw)         | Versleutelde API-sleutel per gebruiker, met rechten en datum van koppeling.                   |
| `reconciliation_runs` (nieuw)          | Resultaat van iedere vergelijking met de exchange en eventuele verschillen.                   |
| `users` (uitbreiding)                  | Inloggegevens en instellingen voor tweestapsverificatie. Uitgewerkt in paragraaf 8.6.3.       |
| `refresh_tokens`, `recovery_codes`, `auth_events` (nieuw) | Sessies, herstelcodes en het logboek van inlogpogingen. Uitgewerkt in paragraaf 8.6.3. |

### 8.5 Frontend

De Paper Trading-pagina kan grotendeels worden hergebruikt:

- In de wizard wordt een keuze toegevoegd tussen *Paper* en *Live*. Bij *Live* wordt een extra stap getoond met het gekoppelde account, het maximale bedrag, de risicolimieten en een expliciete bevestiging door de gebruiker.
- Een live sessie kan alleen worden gestart vanuit een opgeslagen strategie die al een Paper Trading-sessie heeft gehad. Vanuit een Paper Trading-sessie kan de gebruiker *Ga live* kiezen, op dezelfde manier als *Run again*.
- Live sessies krijgen een duidelijk afwijkende markering in de sessielijst en de sessiedetails.
- In de ordertabel worden de werkelijke uitvoeringsprijs, de werkelijke fee en het verschil met de verwachte prijs getoond.
- Een noodstopknop stopt alle live sessies van de gebruiker en annuleert open orders.

### 8.6 Implementatie van authenticatie

Deze paragraaf werkt de keuzes uit paragraaf 6.3 uit voor de bestaande code van StratForge (FastAPI-backend, PostgreSQL en een React-frontend). De authenticatie is fase 1 van de implementatie (hoofdstuk 10) en is ook zonder Automated Trading waardevol.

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

De authenticatie wordt een nieuwe module volgens de bestaande opbouw van de backend:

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
| API (FastAPI) | `DATABASE_URL`, `JWT_SECRET`, `TOTP_ENCRYPTION_KEY`, optioneel `COOKIE_SECURE` |
| Market Data Worker op de server | `DATABASE_URL`, optioneel `LOG_LEVEL` |
| Database (PostgreSQL) | Geen; de database leest geen `.env` |

De worker en de database hebben de geheimen niet nodig. De TOTP-secrets worden door de API versleuteld voordat ze in de database komen. Wie toegang krijgt tot de server of de database, kan ze daardoor niet ontsleutelen. Een geheim staat zo alleen op de plek waar het wordt gebruikt.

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

Alle routers lezen de gebruiker nu met `user_id: int = Header(...)`, bijvoorbeeld in `PaperTradingRouter`, `StrategyRouter`, `BacktestRouter` en `SettingsRouter`. Dit wordt overal vervangen door een dependency die de gebruiker uit het gecontroleerde token haalt:

```python
@router.get("/paper-trading/sessions")
def get_paper_trading_sessions(user: CurrentUser = Depends(get_current_user)):
    return paper_trading_service.list_sessions(user.id)


@router.post("/paper-trading/sessions/{session_id}/go-live")
def go_live(session_id: int, user: CurrentUser = Depends(require_recent_mfa)):
    ...
```

`get_current_user` controleert de handtekening, de vervaldatum en het type van het token, zoals Mizrachi (2026) adviseert, en geeft anders `401 Unauthorized` terug. De services en repositories hoeven niet te veranderen, omdat ze al een `user_id` als parameter krijgen. Wel wordt nagelopen of iedere query op een `id` ook op `user_id` filtert (6.3.5).

**Overige maatregelen**

- **Rate limiting:** maximaal 5 mislukte pogingen per account en 20 per IP-adres per 15 minuten op `/auth/login`, en in fase 1b ook op `/auth/login/2fa` en `/auth/reauth`. Daarna volgt een tijdelijke blokkade (Mizrachi, 2026; OWASP, z.d.-b). De grens per IP-adres is hoger dan per account, zodat gebruikers achter hetzelfde netwerk (bijvoorbeeld op school) elkaar niet buitensluiten. De pogingen worden geteld in de tabel `auth_events`, zodat de blokkade ook na een herstart van de backend blijft gelden.
- **Blocklist:** de lijst met veelgebruikte wachtwoorden (`modules/auth/data/common_passwords.txt`) bevat algemene wachtwoorden van 8 tekens of langer, zoals `password1`, `wachtwoord123`, `password123456789` en toetsenbordreeksen. Kortere wachtwoorden worden al door de minimale lengte geweigerd. Openbare lijsten met gelekte wachtwoorden zijn bewust niet overgenomen, omdat ze ook namen en e-mailadressen van echte personen bevatten. Een uitbreiding is een controle via de Pwned Passwords-API, waarbij alleen de eerste vijf tekens van een hash worden verstuurd.
- **Statuscodes:** een fout wachtwoord of een foute code binnen een ingelogde sessie (wachtwoord wijzigen, herstelcodes vernieuwen) geeft `400` en niet `401`. De frontend vernieuwt bij `401` het access token en herhaalt het verzoek. Bij een foute code zou die dan twee keer meetellen voor de blokkade.
- **Foutmeldingen:** bij een fout e-mailadres of wachtwoord geeft de backend dezelfde melding, zodat niet kan worden achterhaald welke e-mailadressen een account hebben.
- **TOTP:** een code wordt maar één keer geaccepteerd. Naast de huidige periode wordt alleen de vorige periode toegestaan, voor een klein tijdsverschil (OWASP, z.d.-b).
- **HTTPS en CORS:** in productie loopt al het verkeer via HTTPS (Mizrachi, 2026). `allow_credentials=True` staat al aan in `main.py`; de lijst met toegestane origins blijft beperkt tot de eigen frontend.

**Market Data Worker**

De worker verandert niet. Deze gebruikt geen tokens van gebruikers, maar leest de actieve sessies met hun `user_id` uit de database. De sessies zijn via de API gestart door een ingelogde gebruiker. Ook na uitloggen blijven sessies doorlopen, net als nu. De worker gebruikt geen code uit `modules/auth` en heeft daarom alleen `DATABASE_URL` nodig in de `.env` op de server.

#### 8.6.3 Database

De bestaande tabel `users` bevat alleen `id` en `name`. Alle andere tabellen verwijzen al naar `users(id)`, dus deze verwijzingen blijven werken. Fase 1a staat in `db/migrations/2026-12-07_auth.sql`. De kolommen voor 2FA en de tabel `recovery_codes` volgen in fase 1b.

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
- **`auth_events`** logt registraties, inloggen, mislukte pogingen (met het opgegeven e-mailadres, ook als er geen account bij hoort), uitloggen en hergebruikte refresh tokens. In fase 1b komen 2FA en wachtwoordwijzigingen erbij. Dit vormt samen met het audit log van ATN-03 het logboek voor Automated Trading.
- **Migratie:** bestaande gebruikers houden hun `id`, strategieën, backtests en sessies, maar hebben nog geen login. Met `scripts/create_user.py --claim-user-id 1` krijgt de bestaande testgebruiker een e-mailadres en wachtwoord. Dit gebeurt bewust via de command line en niet via het registratieformulier, zodat een willekeurige nieuwe gebruiker de gegevens van gebruiker 1 niet kan overnemen. Nieuwe registraties maken altijd een nieuwe gebruiker aan.

#### 8.6.4 Frontend

| Onderdeel | Wijziging |
| --------- | --------- |
| `App.jsx`, `main.jsx` | De regel `localStorage.setItem("user-id", "1")` vervalt. `main.jsx` omringt de app met een `AuthProvider` (React context), die bij het opstarten `POST /auth/refresh` aanroept, en een `AuthGate`, die zonder login de `LoginPage` toont en zonder ingestelde 2FA de `TwoFactorSetupPage`. Pas daarna wordt de app geladen. Daarnaast toont `main.jsx` de `CookieNotice`: een melding rechtsonder die de app niet blokkeert. De header toont de naam van de gebruiker en een uitlogknop. |
| Nieuwe pagina's | `LoginPage` (met registreren), een 2FA-stap, de verplichte `TwoFactorSetupPage` en de cookiemelding `CookieNotice` (rechtsonder, weg te klikken met *OK*). Niet-ingelogde gebruikers worden naar `LoginPage` gestuurd. |
| `helpers/auth.js` (nieuw) | Bewaart het access token in het geheugen en bevat `apiFetch`: één fetch-functie voor de hele app. Voegt `Authorization: Bearer …` en `credentials: "include"` toe. Bij `401` wordt eenmalig het token vernieuwd en het verzoek herhaald. |
| `PaperTradePage.jsx`, `SlippageSensitivity.jsx`, `StrategyPage.jsx` | De `user-id`-header, de `?user_id=`-query-parameter en `user_id: 1` in de request body vervallen. Alle verzoeken gaan via `apiFetch`. |
| `SettingsPage.jsx` (`components/AccountSettings.jsx`) | Drie nieuwe blokken bovenaan. *Account*: naam, e-mailadres en de uitlogknop. *Two-step verification*: 2FA instellen (QR-code, handmatige sleutel en bevestigingscode), herstelcodes eenmalig tonen met kopiëren en downloaden, en nieuwe herstelcodes maken. 2FA uitschakelen is niet mogelijk. *Change password*: huidig wachtwoord, nieuw wachtwoord en een code. |
| `LoginPage.jsx` | Na een juist wachtwoord volgt bij 2FA een tweede stap voor de code, met de optie een herstelcode te gebruiken. |
| Header / navigatie | Ongewijzigd: alleen het profielicoon, dat naar de Settings-pagina leidt. |

Er wordt niets meer met betrekking tot de identiteit van de gebruiker in de localStorage opgeslagen (OWASP, z.d.-c). Alleen het wegklikken van de cookiemelding staat erin.

#### 8.6.5 Testen

De bestaande unit tests met een nagebootste repository worden uitgebreid met:

- het hashen en controleren van wachtwoorden en de wachtwoordregels;
- verlopen, gewijzigde of verkeerd ondertekende tokens (moeten `401` geven);
- rotation van refresh tokens, waarbij het hergebruik van een oud token de hele sessie intrekt;
- het eenmalige gebruik van TOTP-codes en herstelcodes;
- eigendom: gebruiker A krijgt `404` bij het opvragen of stoppen van een sessie of strategie van gebruiker B;
- rate limiting na 5 mislukte pogingen;
- een sessie zonder 2FA-controle krijgt `403` op alle endpoints behalve het instellen van 2FA.

Na de realisatie wordt een Security Test uitgevoerd (6.3.6).

## 9. Voorlopige requirements

De requirements zijn opgesteld op basis van de analyse van de bestaande applicatie en de openstaande punten uit hoofdstuk 6. Ze moeten na het uitvoeren van het onderzoek worden aangevuld en bevestigd. Voor de prioritering wordt dezelfde indeling als in het Paper Trading-onderzoek gebruikt.

### 9.1 Functionele requirements

| ID    | Requirement                                                                                                            | Prioriteit |
| ----- | ---------------------------------------------------------------------------------------------------------------------- | ---------- |
| AT-01 | Het systeem moet gebruikers laten inloggen en ieder verzoek koppelen aan een geverifieerde gebruiker. Uitgewerkt in 9.3. | Must       |
| AT-02 | Het systeem moet een gebruiker een Kraken-account laten koppelen met een API-sleutel zonder opnamerechten.               | Must       |
| AT-03 | Het systeem moet een live sessie kunnen starten met dezelfde strategie, parameters en instellingen als een Paper Trading-sessie. | Must |
| AT-04 | Het systeem moet signalen van een live sessie omzetten naar echte market orders via Kraken.                            | Must       |
| AT-05 | Het systeem moet iedere order vóór het versturen controleren op de risicolimieten van de sessie.                       | Must       |
| AT-06 | Het systeem moet de volledige order lifecycle verwerken, inclusief gedeeltelijke uitvoering en weigering.              | Must       |
| AT-07 | Het systeem moet saldo en posities na een herstart en periodiek vergelijken met de werkelijke stand bij Kraken.         | Must       |
| AT-08 | Het systeem moet een noodstop bieden die alle live sessies stopt en open orders annuleert.                             | Must       |
| AT-09 | Het systeem moet een live sessie automatisch pauzeren bij verouderde marktdata, herhaalde fouten of een verschil bij de reconciliatie. | Must |
| AT-10 | Het systeem moet de werkelijke uitvoeringsprijs en fee vergelijken met de verwachte prijs volgens het fill model.      | Should     |
| AT-11 | Het systeem moet de gebruiker informeren bij een uitgevoerde order, een weigering of een automatische stop.            | Should     |
| AT-12 | Het systeem moet strategieën met short posities alleen live laten uitvoeren als margin trading beschikbaar is, en anders long-only. | Should |
| AT-13 | Het systeem moet limit orders kunnen gebruiken om kosten te verlagen.                                                  | Could      |

### 9.2 Niet-functionele requirements

| ID     | Requirement                                                                                                    | Prioriteit |
| ------ | -------------------------------------------------------------------------------------------------------------- | ---------- |
| ATN-01 | Een signaal mag nooit tot meer dan één echte order leiden, ook niet na een storing of herstart.                | Must       |
| ATN-02 | API-sleutels moeten versleuteld worden opgeslagen en mogen nooit naar de frontend of in logs terechtkomen.    | Must       |
| ATN-03 | Iedere verstuurde order, bevestiging en fout moet met tijdstempel worden vastgelegd (audit log).              | Must       |
| ATN-04 | De exchange is leidend: bij een verschil wordt de stand van Kraken overgenomen en wordt de sessie gepauzeerd. | Must       |
| ATN-05 | Orders worden alleen verstuurd door de worker op de server, niet door de API of de frontend.                   | Must       |
| ATN-06 | De gebruiker moet vóór het starten de risico's, kosten en limieten te zien krijgen en expliciet bevestigen.   | Must       |
| ATN-07 | Latency tussen candle close, het versturen van de order en de uitvoering moet worden gelogd (vervolg op NFR-09). | Should   |
| ATN-08 | De rate limits van Kraken mogen niet worden overschreden, ook niet bij meerdere gebruikers.                   | Should     |
| ATN-09 | De bevestiging waarmee de gebruiker een live sessie start (het mandaat voor automatische uitvoering), wordt met tijdstempel, strategie en limieten vastgelegd (6.1.3). | Must |
| ATN-10 | Resultaten uit backtests en Paper Trading mogen niet worden gepresenteerd als verwachting voor live trading; bij iedere live sessie staat een risicowaarschuwing (6.1.3). | Must |

### 9.3 Requirements authenticatie

Deze requirements zijn het resultaat van het onderzoek in paragraaf 6.3 en werken AT-01 uit. In tegenstelling tot de overige requirements zijn ze niet meer voorlopig.

| ID      | Type | Requirement | Bron | Prioriteit |
| ------- | ---- | ----------- | ---- | ---------- |
| AUTH-01 | F  | Het systeem moet gebruikers laten registreren en inloggen met een e-mailadres en wachtwoord. | 6.3.1 | Must |
| AUTH-02 | F  | Het systeem moet wachtwoorden van minimaal 8 en maximaal 128 tekens accepteren, zonder samenstellingsregels, en wachtwoorden weigeren die voorkomen op een lijst van veelgebruikte of gelekte wachtwoorden. De ondergrens van 8 tekens geldt omdat 2FA verplicht is (AUTH-05). | NIST (2025); OWASP (2025) | Must |
| AUTH-03 | NF | Wachtwoorden en herstelcodes moeten met Argon2id worden gehasht met minimaal 19 MiB geheugen, 2 iteraties en een parallelisme van 1, met een unieke salt per wachtwoord. | Lukic (2024); OWASP (z.d.-a) | Must |
| AUTH-04 | F  | Het systeem moet gebruikers tweestapsverificatie met een authenticator-app (TOTP) laten instellen, en daarbij eenmalige herstelcodes geven. | Solomon (2026); OWASP (z.d.-b) | Must |
| AUTH-05 | F  | Het systeem moet 2FA voor ieder account verplichten: zonder ingestelde 2FA is alleen het instellen ervan mogelijk, en 2FA kan niet worden uitgeschakeld. | NIST (2025); OWASP (2025) | Must |
| AUTH-06 | F  | Het systeem moet bij gevoelige acties (Kraken-sleutel koppelen, live sessie starten, wachtwoord of e-mail wijzigen) opnieuw een 2FA-code vragen als de laatste controle ouder is dan 10 minuten. | OWASP (z.d.-b) | Must |
| AUTH-07 | NF | Access tokens moeten 15 minuten geldig zijn. Refresh tokens moeten bij ieder gebruik worden vervangen, maximaal 24 uur geldig zijn, na 1 uur zonder gebruik vervallen en bij uitloggen worden ingetrokken. | Mizrachi (2026); NIST (2025) | Must |
| AUTH-08 | NF | Tokens mogen niet in de localStorage worden opgeslagen. Het refresh token staat in een `httpOnly`-, `Secure`- en `SameSite=Strict`-cookie. | OWASP (z.d.-c) | Must |
| AUTH-09 | NF | De backend mag de gebruiker alleen bepalen op basis van een gecontroleerd token, en moet bij ieder object controleren of het van die gebruiker is. | Mizrachi (2026) | Must |
| AUTH-10 | NF | Inlog-, 2FA- en step-up-endpoints moeten na 5 mislukte pogingen per account, of 20 per IP-adres, per 15 minuten tijdelijk worden geblokkeerd. | Mizrachi (2026); OWASP (z.d.-b) | Must |
| AUTH-11 | NF | Al het verkeer tussen frontend en backend moet in productie via HTTPS lopen. | Mizrachi (2026) | Must |
| AUTH-12 | NF | Inloggen, mislukte pogingen, 2FA-wijzigingen en ingetrokken sessies moeten met tijdstempel worden gelogd. | 6.3.5, ATN-03 | Should |
| AUTH-13 | F  | Het systeem moet passkeys (WebAuthn) aanbieden als phishing-bestendige tweede factor. | NIST (2025) | Could |
| AUTH-14 | F  | Het systeem moet inloggen via een externe identity provider (OIDC), zoals Google, ondersteunen. | Mizrachi (2026) | Could |
| AUTH-15 | F  | Het systeem moet de gebruiker bij het eerste bezoek met een melding die met één klik kan worden gesloten informeren over de functionele inlogcookie. Toestemming is niet nodig; de melding blokkeert de app niet. | Overheid.nl (2026) | Must |

## 10. Implementatieaanpak

De implementatie wordt in fases uitgevoerd. Iedere fase kan afzonderlijk worden getest en levert een werkend geheel op. De eerste twee fases zijn ook zonder echte orders waardevol.

| Fase | Inhoud                                                                                                                                                   | Afhankelijk van onderzoek |
| ---- | -------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------- |
| 1a   | Authenticatie voor de hele applicatie: registreren, inloggen, JWT en refresh tokens, en het vervangen van de `user_id` in headers, query-parameters en request bodies door de gebruiker uit het token (8.6). **Gerealiseerd op 07 december 2026.** | 6.3 (uitgevoerd)          |
| 1b   | Tweestapsverificatie met TOTP, herstelcodes en step-up voor gevoelige acties (8.6). **Gerealiseerd op 07 december 2026.** De dependency `require_recent_mfa` staat klaar voor de live trading-endpoints in fase 3. Op 08 december 2026 is 2FA verplicht gemaakt voor ieder account, is de minimale wachtwoordlengte naar 8 tekens gegaan en is de cookiemelding toegevoegd. | 6.3 (uitgevoerd)          |
| 2    | Uitvoering loskoppelen via de execution venue-interface. Paper Trading gaat via de SimulatedVenue; het gedrag blijft hetzelfde en de bestaande tests blijven slagen. | -                |
| 3    | Kraken Trading Client, account koppelen en sleutelbeheer. Orders alleen valideren, nog niet plaatsen.                                                    | 6.2, 6.3.6                |
| 4    | Order lifecycle, Execution Listener, Risk Manager en reconciliatie. Testen met een nagebootste exchange.                                                | 6.4, 6.5                  |
| 5    | Proof of Concept met echte, kleine orders op het eigen account van de ontwikkelaar, voor rule-based strategieën op de spotmarkt (alleen long).            | 6.1, 6.6                  |
| 6    | Frontend: live modus in de wizard, *Ga live*, noodstop en vergelijking met de verwachte prijs.                                                           | -                         |
| 7    | Uitbreiden naar strategieën met short posities (margin) en naar andere gebruikers, afhankelijk van de juridische uitkomst.                               | 6.1, 6.2                  |

**Betekenis voor StratForge:** fase 1 en 2 kunnen direct worden uitgevoerd en verbeteren ook de huidige applicatie. Fase 5 vraagt volgens 6.1.5 geen vergunning, omdat de ontwikkelaar alleen op het eigen account handelt. Fase 7 mag pas worden uitgevoerd wanneer de openstaande juridische punten uit 6.1.5 zijn beantwoord.

## 11. Risico's en aandachtspunten

| Risico                                                      | Gevolg                                              | Maatregel                                                                                     |
| ----------------------------------------------------------- | --------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| Dubbele order na een storing                                | Een te grote positie en onverwacht verlies          | Signal ID als eigen order-ID, eerst opslaan en dan versturen, status opvragen na een storing |
| Gelekte API-sleutel                                         | Ongewenste orders op het account van de gebruiker   | Versleutelde opslag, geen opnamerechten, sleutel alleen in de worker                         |
| Gestolen of geraden wachtwoord                              | Iemand anders logt in en start een live sessie      | Verplichte 2FA voor ieder account, step-up bij gevoelige acties, rate limiting, blocklist van gelekte wachtwoorden (AUTH-02, AUTH-05, AUTH-06, AUTH-10) |
| Gelekte database                                            | Wachtwoorden en sessies van gebruikers op straat    | Argon2id met salt, alleen hashes van refresh tokens en herstelcodes, versleuteld TOTP-secret (AUTH-03) |
| Gestolen token via XSS                                      | Verzoeken uit naam van de gebruiker                 | Geen tokens in localStorage, refresh token in `httpOnly`-cookie, access token 15 minuten geldig (AUTH-07, AUTH-08) |
| Telefoon met authenticator-app kwijt                        | Gebruiker kan niet meer inloggen                    | Eenmalige herstelcodes bij het instellen van 2FA (AUTH-04)                                    |
| Worker valt uit terwijl een positie open staat              | Positie wordt niet gesloten bij een exit-signaal    | Monitoring, automatische herstart (systemd), reconciliatie bij het opstarten, melding aan de gebruiker |
| Verouderde of ontbrekende marktdata                         | Order op basis van een verkeerde prijs              | Geen orders bij quotes ouder dan de bestaande grens van 30 seconden, sessie automatisch pauzeren |
| Gebruiker handelt zelf op hetzelfde account                 | Database en exchange lopen uit elkaar               | Reconciliatie, de exchange is leidend, sessie pauzeren bij een verschil                      |
| Strategie gedraagt zich live anders dan in Paper Trading    | Verlies voor de gebruiker                           | Alleen *Ga live* na een Paper Trading-sessie, risicolimieten, duidelijke waarschuwingen     |
| Vergunningplicht                                            | Functionaliteit mag niet worden aangeboden          | Automatisch handelen voor anderen is naar verwachting vergunningplichtig (6.1.5). Tot de bevestiging door een expert alleen een Proof of Concept voor eigen gebruik |

## 12. Conclusie

Met de realisatie van Paper Trading is het grootste deel van de technische basis voor Automated Trading al aanwezig. De realtime marktdata, de strategie-uitvoering bij iedere candle close, het voorkomen van dubbele signalen, de persistente portfolio-opslag en het sessiebeheer kunnen zonder grote wijzigingen worden hergebruikt. Door het principe *gedeelde strategie, gescheiden uitvoering* hoeft vooral de uitvoeringslaag te worden uitgebreid met een koppeling naar Kraken.

Er moet echter nog wel onderzoek worden gedaan. De belangrijkste openstaande punten zijn niet technisch van aard, maar juridisch en organisatorisch. Uit de literatuurstudie (6.1) blijkt dat het automatisch plaatsen van orders voor andere gebruikers naar verwachting een vergunningplichtige cryptoactivadienst is, waarschijnlijk portefeuillebeheer (EUR-Lex, 2023; ESMA, 2023; ESMA, 2025). De vergunning van Kraken dekt de dienst van StratForge niet vanzelf (Kraken, 2026). Een Expert Interview moet dit nog bevestigen, en bij Kraken moet worden nagevraagd onder welke voorwaarden StratForge met de accounts van gebruikers mag handelen. Daarnaast ontbreekt authenticatie in de huidige applicatie, wat voor het werken met echt geld een harde voorwaarde is. Het onderzoek hiernaar is inmiddels uitgevoerd. StratForge gebruikt inloggen met e-mail en wachtwoord, met kortlevende JWT access tokens en intrekbare refresh tokens in een `httpOnly`-cookie (Mizrachi, 2026; OWASP, z.d.-c). Wachtwoorden worden met Argon2id gehasht (Lukic, 2024; OWASP, z.d.-a), en tweestapsverificatie met een authenticator-app is verplicht voor ieder account (OWASP, z.d.-b). Daardoor volstaat een wachtwoord van minimaal 8 tekens (NIST, 2025; OWASP, 2025). De uitwerking staat in paragraaf 8.6 en kan direct worden gebouwd. Op technisch vlak moeten de order lifecycle, de reconciliatie met de exchange en de risicobeheersing nog worden uitgewerkt en getest.

Het advies is om eerst de juridische vragen te onderzoeken en tegelijkertijd fase 1 en 2 van de implementatie uit te voeren, omdat deze ook zonder echte orders waarde hebben. Een Proof of Concept met echte orders kan daarna worden gebouwd voor het eigen account van de ontwikkelaar, met kleine bedragen en alleen voor long-only strategieën op de spotmarkt. Pas wanneer deze Proof of Concept betrouwbaar werkt en de juridische randvoorwaarden duidelijk zijn, kan Automated Trading aan andere gebruikers worden aangeboden.

## 13. Bronnen

### CMD Methods

- CMD Methods – Expert Interview: https://cmdmethods.nl/cards/library/expert-interview
- CMD Methods – Literature Study: https://cmdmethods.nl/cards/library/literature-study
- CMD Methods - Proof of Concept: https://cmdmethods.nl/cards/workshop/proof-of-concept
- CMD Methods - Requirements List: https://cmdmethods.nl/cards/stepping-stones/requirements-list
- ICT Methods - Available Product Analysis: https://ictresearchmethods.nl/library/available-product-analysis/
- ICT Methods - Security Test: https://ictresearchmethods.nl/lab/security-test/

### Eerder onderzoek

- Haalbaarheid van het integreren van Paper Trading binnen StratForge (03 december 2026, bijgewerkt 07 december 2026). [papertrading onderzoek.md](./papertrading%20onderzoek.md)
- Bijlage A – Expert interview Paper Trading. [interviewpt.md](./interviewpt.md)

### Exchange-documentatie

**Kraken**
- Kraken. (z.d.-a). Spot REST API – Add Order. https://docs.kraken.com/api/docs/rest-api/add-order
- Kraken. (z.d.-b). Spot REST API – Get WebSockets Token. https://docs.kraken.com/api/docs/rest-api/get-websockets-token
- Kraken. (z.d.-c). Spot WebSocket API v2 – add_order. https://docs.kraken.com/api/docs/websocket-v2/add_order
- Kraken. (z.d.-d). Spot WebSocket API v2 – executions. https://docs.kraken.com/api/docs/websocket-v2/executions
- Kraken. (z.d.-e). Kraken Broker Program | API-partner voor Spot, Futures & xStocks. Geraadpleegd op 8 december 2026, van https://www.kraken.com/institutions/api-partner
- Kraken. (2026, 9 juli). Waarom Kraken de meest gereguleerde crypto-exchange ter wereld is. Kraken Learn. Geraadpleegd op 8 december 2026, van https://www.kraken.com/learn/how-kraken-is-regulated

### Authenticatie en beveiliging

- Lukic, D. (2024, 25 juni). What is Password Hashing and Why is it Important? (2026 Guide). SuperTokens. Geraadpleegd op 07 december 2026, van https://supertokens.com/blog/password-hashing-salting
- Mizrachi, A. (2026, 16 september). API Authentication and Authorization: 6 Methods and Tips for Success. Frontegg. Geraadpleegd op 07 december 2026, van https://frontegg.com/guides/api-authentication-api-authorization#What_are_6_common_API_authentication_and_authorization_methods
- National Institute of Standards and Technology [NIST]. (2025). Digital Identity Guidelines: Authentication and Authenticator Management (NIST SP 800-63B-4). Geraadpleegd op 07 december 2026, van https://pages.nist.gov/800-63-4/sp800-63b.html
- OWASP Foundation. (2025, mei). Application Security Verification Standard (versie 5.0.0). Geraadpleegd op 08 december 2026, van https://sth.sh/assets/documents/sth-source-owasp-asvs-5.0.pdf
- OWASP Foundation. (z.d.-a). Password Storage Cheat Sheet. Geraadpleegd op 07 december 2026, van https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- OWASP Foundation. (z.d.-b). Multifactor Authentication Cheat Sheet. Geraadpleegd op 07 december 2026, van https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html
- OWASP Foundation. (z.d.-c). HTML5 Security Cheat Sheet. Geraadpleegd op 07 december 2026, van https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html
- Solomon, S. (2026, 26 november). 2FA vs MFA: 5 Key Differences and How to Choose. Frontegg. Geraadpleegd op 07 december 2026, van https://frontegg.com/blog/2fa-vs-mfa

*Toelichting op de bronnen:* Lukic (2024), Mizrachi (2026) en Solomon (2026) zijn blogs van leveranciers van authenticatiesoftware. Waar mogelijk zijn hun adviezen daarom gecontroleerd met OWASP en NIST. OWASP is een onafhankelijke non-profitorganisatie waarvan de cheat sheets doorlopend worden bijgewerkt. NIST SP 800-63B-4 is de herziene Amerikaanse overheidsrichtlijn voor digitale identiteit. Waar de bronnen verschillen, zoals bij de minimale Argon2id-instellingen, is de actuelere en strengere waarde van OWASP aangehouden.

### Wet- en regelgeving

- European Securities and Markets Authority [ESMA]. (2023, 30 maart). Supervisory briefing on supervisory expectations in relation to firms offering copy trading services (ESMA35-42-1428). Geraadpleegd op 8 december 2026, van https://www.esma.europa.eu/sites/default/files/2023-03/ESMA35-42-1428_Supervisory_Briefing_on_Copy_Trading.pdf
- European Securities and Markets Authority [ESMA]. (2025, 7 april). Questions and answers: ESMA_QA_2463 – Autotrading (MiCA). Geraadpleegd op 8 december 2026, van https://www.esma.europa.eu/publications-data/questions-answers/2463
- EUR-Lex. (2023, 31 mei). Regulation - 2023/1114 - NL - EUR -Lex. Geraadpleegd op 8 december 2026, van https://eur-lex.europa.eu/eli/reg/2023/1114/oj
- Overheid.nl. (2026, 15 augustus). Telecommunicatiewet, artikel 11.7a. Overheid.nl - Wettenbank. Geraadpleegd op 8 december 2026, van https://wetten.overheid.nl/jci1.3:c:BWBR0009950&hoofdstuk=11&artikel=11.7a
