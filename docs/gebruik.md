# Gebruik

## Indiener

1. Mail een foto of pdf van de bon naar het declaratie-adres. Heb je een account met de rol **Gebruiker**, dan kun je ook inloggen en de bon toevoegen via **Nieuwe declaratie**. Meerdere bonnen in één mail worden één declaratie. Het onderwerp van de mail wordt alvast als omschrijving ingevuld.
2. Je krijgt een bevestiging met een persoonlijke link.
3. Vul via die link het bedrag, de omschrijving, je IBAN en de tenaamstelling in. Vink "onthouden" aan, dan staan je rekeninggegevens er de volgende keer al.

   Er zijn twee omschrijvingen. **Omschrijving 1** is de leverancier en het factuurnummer: die leest de tool zelf van de bon of factuur en vult ze alvast in. Klopt het niet, of staat er niets, pas het dan aan. **Omschrijving 2** is je eigen omschrijving, zoals voorheen.
4. Je krijgt een mail als de declaratie is betaald (of afgewezen, met reden). Wil je ook een mail bij de tussenstappen (goedgekeurd, betaling klaargezet), vink dat dan aan op je declaratiepagina; die keuze geldt ook voor volgende declaraties en is altijd weer uit te zetten. Via dezelfde link kun je altijd de status bekijken.

Tot de voorzitter heeft goedgekeurd kun je je gegevens nog aanpassen.

## Voorzitter

1. Je krijgt een mail als er een declaratie klaarstaat.
2. Log in, open de declaratie (of kijk onder **Mijn taken**) en bekijk de bon.
3. Zet je paraaf in het witte vak, met je vinger, een pen of de muis, en klik op **Goedkeuren en paraferen**. Je getekende paraaf komt rechtsonder op elke bon, met daaronder je naam, de datum en het kenmerk; de geparafeerde versie staat als pdf bij de declaratie.
4. Klopt er iets niet? Gebruik **Afwijzen** en geef een reden; de indiener krijgt die te zien.

### Je paraaf

<img src="img/paraaf-tekenen.png" alt="Vak om de paraaf te zetten" width="320"> <img src="img/paraaf-op-bon.png" alt="De paraaf op de bon" width="320">

Zonder paraaf kun je niet goedkeuren. Mislukt hij, klik dan op **Opnieuw**. Vink je
*Bewaar mijn paraaf voor de volgende keer* aan, dan staat hij bij de volgende declaratie al in het vak
en hoef je alleen nog op de knop te klikken (of op **Opnieuw** om hem opnieuw te zetten). Laat je het
vinkje uit, dan wordt een eerder bewaarde paraaf vergeten. Onder **Mijn account → Paraaf** zie je de
bewaarde paraaf, kun je alvast een paraaf tekenen of hem verwijderen.

De paraaf wordt bij de declaratie bewaard. Vervangt de beheerder later een bijlage, dan krijgt het nieuwe
bestand dezelfde paraaf. Goedkeuringen van vóór deze functie houden hun oude stempel.

### Goedkeuren via een link in de mail

Voor een voorzitter die liever niet inlogt kan de beheerder **goedkeuren via een link** aanzetten
(Instellingen → Gebruikers → Bewerken → *Mag goedkeuren via een link in de e-mail*). De mail over een
nieuwe declaratie en de dagelijkse herinnering bevatten dan een extra link. Die opent een pagina met de
gegevens en de bonnen, het vak voor je paraaf en één grote knop **Goedkeuren en paraferen**. Dat werkt
hetzelfde als in het portaal, ook het bewaren van je paraaf.

- Openen alleen keurt niets goed; pas de knop doet dat. Zo kan een virusscanner die links in mail opent
  niet per ongeluk goedkeuren.
- Een link hoort bij één declaratie en één voorzitter, werkt één keer en verloopt na
  `APPROVAL_LINK_DAYS` dagen (standaard 7). De herinnering van de volgende ochtend heeft weer een verse link.
- Is de declaratie al goedgekeurd, afgewezen of ongedaan gemaakt, of staat de instelling uit, dan werkt
  een oude link niet meer.
- Veranderen bedrag, rekening of bonnen terwijl de pagina openstaat, dan vraagt de pagina om opnieuw te kijken.
- In de geschiedenis staat *Goedgekeurd en geparafeerd · naam (via link in e-mail)*.
- Afwijzen of een opmerking plaatsen gaat niet via de link; daarvoor log je in.

Het risico: wie de mail van de voorzitter kan lezen, kan ook goedkeuren, zonder wachtwoord of
tweestapsverificatie. Daarom staat het standaard uit en kan het alleen voor iemand met de rol Voorzitter.
Boekhouder en secretaris controleren de declaratie daarna nog, en de tool betaalt zelf niets uit.

## Boekhouder

1. Na goedkeuring krijg je een mail met alle gegevens (bedrag, IBAN, tenaamstelling, omschrijving, kenmerk) en de geparafeerde bonnen als bijlage.
2. Zet de betaling klaar bij de bank. Gebruik het kenmerk in de omschrijving van de betaling.
3. Klik in het portaal op **Betaling is klaargezet**.

## Secretaris

1. Je krijgt een mail zodra de boekhouder de betaling heeft klaargezet.
2. Voer de betaling uit bij de bank.
3. Kies bij **Wanneer wordt er betaald?** een van de drie opties. Er staat niets vooraf aangevinkt, dus je moet bewust kiezen:
   - **Vandaag betaald**: de bank heeft vandaag betaald.
   - **Ingepland op**: je hebt de betaling bij de bank ingepland op een latere datum (hooguit een jaar vooruit). Kies die datum.
   - **Eerder betaald op**: de betaling is al eerder uitgevoerd (hooguit 90 dagen terug).
4. Klik op de knop (**Betaling is uitgevoerd** of **Betaling is ingepland**). Iedereen, ook de indiener, ziet de datum. Bij een ingeplande betaling krijgt de indiener een mail met als onderwerp "Betaling ingepland op 31 december 2026", met het bedrag en de rekening waarop het wordt gestort. Op zijn pagina staat "De betaling is ingepland op 31 december 2026"; vanaf die dag staat er "Betaald op 31 december 2026".

## Declaratie aanmaken namens iemand

Alle medewerkers kunnen via **Nieuwe declaratie** zelf een declaratie invoeren, bijvoorbeeld voor iemand die geen mail gebruikt of een bon op papier inleverde:

- Vul het e-mailadres van de indiener in en voeg de bon(nen) toe.
- Vul je ook bedrag, omschrijving, IBAN en tenaamstelling in, dan gaat de declaratie direct naar de voorzitter.
- Laat je die leeg, dan krijgt de indiener een mail met de link om ze zelf aan te vullen.

## Factuur die de voorzitter al tekende

Komt er een factuur binnen die de voorzitter al heeft getekend, bijvoorbeeld per mail, dan hoeft hij
hem niet nog eens in de tool te paraferen. De boekhouder of een beheerder legt dat vast:

- **Bij een nieuwe declaratie**: kies onder **Paraaf van de voorzitter** de optie *Al getekend door ...*.
  Vul je ook alle gegevens in, dan is de declaratie meteen goedgekeurd en gaat hij naar de boekhouder.
- **Bij een bestaande declaratie** (bijvoorbeeld een doorgestuurde mail): open de declaratie, klik op
  **Al getekend door de voorzitter?**, kies de voorzitter en klik op **Vastleggen: al getekend**.
  Zijn de gegevens al ingevuld, dan gaat hij meteen naar de boekhouder. Zo niet, dan gebeurt dat zodra
  de indiener ze invult; tot die tijd kun je het met **Toch niet getekend** terugnemen.

De voorzitter krijgt er geen taak of herinnering voor. Op de bon komt geen extra paraaf, want de
handtekening staat er al op. In de geschiedenis staat wie het vastlegde en "Goedgekeurd en geparafeerd
(al getekend, buiten de tool)" op naam van de voorzitter. Met **Laatste stap ongedaan maken** gaat de
declaratie terug naar de voorzitter, die hem dan gewoon in de tool goedkeurt.

## Declaratie van de voorzitter zelf

Dient de voorzitter zelf een declaratie in (vanaf het eigen e-mailadres, of een medewerker maakt hem
aan met dat adres als indiener), dan zet niet de voorzitter maar iemand anders de paraaf.

- De beheerder zet bij **Gebruikers** → gebruiker bewerken het vinkje
  **Mag de paraaf zetten als de voorzitter zelf een declaratie indient** aan, bij een of meer bestuursleden.
- Staat het bij meer mensen aan, dan kiest de tool er willekeurig één. Die krijgt de taak, de
  herinneringen en (als dat bij die persoon aanstaat) de link om via de mail goed te keuren.
  De voorzitter kan zijn eigen declaratie niet goedkeuren.
- In de taakmail staat dat deze persoon de paraaf zet in plaats van de voorzitter, en waarom. De mails
  voor de boekhouder en de secretaris, de pagina van de declaratie en de geschiedenis vermelden het ook.
  Onder de paraaf op de bon staat "(namens de voorzitter)".
- Zet de beheerder het vinkje uit, of wordt de gebruiker inactief, dan kiest de tool voor openstaande
  declaraties een ander en stuurt die de taak.
- Staat het vinkje bij niemand aan, dan keurt de voorzitter zijn eigen declaratie goed zoals altijd.

## Opmerkingen

Onderaan elke declaratie staat het blok **Opmerkingen**. Voorzitter, boekhouder, secretaris en beheerder kunnen daar extra informatie kwijt, bijvoorbeeld "bon nagevraagd bij de penningmeester". Elke opmerking krijgt naam en tijdstip.

- Een opmerking is standaard **intern** (label *intern*): de indiener ziet hem niet, niet op de pagina van de persoonlijke link en ook niet als hij inlogt met de rol Gebruiker.
- Vink **Ook zichtbaar voor de indiener** aan om een opmerking **extern** te maken (label *zichtbaar voor indiener*). De indiener ziet hem dan onder **Opmerkingen** op de pagina van zijn persoonlijke link, en in het portaal als hij een account heeft.
- De indiener kan bij het indienen (op de persoonlijke link, of via Nieuwe declaratie als Gebruiker) een **opmerking** meegeven. Die is altijd extern en staat bij het bestuur met *(indiener)* achter de naam.
- Opmerkingen staan nooit in mails.
- Bij **Nieuwe declaratie** kan een bestuurslid meteen een opmerking toevoegen, met hetzelfde vinkje.

## Stap ongedaan maken

Per ongeluk goedgekeurd, klaargezet, uitgevoerd of afgewezen? Open de declaratie en kies **Laatste stap ongedaan maken**. De declaratie gaat terug naar de vorige status; bij een teruggedraaide goedkeuring verdwijnt ook de paraaf op de bonnen. Dit kan degene die de stap zette, en een beheerder. De indiener krijgt een statusupdate, wie weer aan zet is krijgt een bericht, en in de geschiedenis staat "Stap ongedaan gemaakt". Je kunt zo ook meerdere stappen achter elkaar terugdraaien.

## Declaratie bewerken of wissen (beheerder)

### Omschrijving 1 (leverancier en factuurnummer)

Bij een nieuwe declaratie leest de tool de naam van de leverancier en het factuurnummer van de eerste bijlage en vult die in als omschrijving 1. Bij een digitale pdf gebruikt de tool de tekst uit het bestand; bij een foto of gescande pdf herkent hij de tekst met Tesseract (OCR). Dat gebeurt op de eigen server: de bon gaat nergens anders heen. Bij een scherpe pdf klopt het voorstel meestal, bij een scheve of vage foto minder vaak; vindt de tool niets, dan blijft het veld leeg.

De indiener past omschrijving 1 aan via zijn link (zolang hij de gegevens nog mag wijzigen). Boekhouder, secretaris en beheerder passen hem aan bij de declaratie met **Aanpassen**, in elke status; dat komt in de geschiedenis te staan.

Een beheerder ziet bij elke declaratie de knop **Declaratie bewerken**. Daarmee pas je naam en e-mailadres van de indiener, bedrag, omschrijving, IBAN en tenaamstelling aan, ook als de declaratie al is goedgekeurd of betaald. De status verandert niet en de indiener krijgt geen mail; in de geschiedenis staat "Gegevens aangepast door beheerder", met welke velden zijn gewijzigd.

Een typefout in het e-mailadres herstel je hier ook. De declaratie wordt dan gekoppeld aan het nieuwe adres; hangen aan het foute adres geen andere declaraties, dan wordt het vergeten. Heb je zelf een factuur doorgestuurd en zet je hier het adres van de echte indiener in, dan gaan jouw naam en bewaarde rekeninggegevens niet mee: het oude adres hoort bij een gebruiker of heeft nog andere declaraties, dus de tool weet dat het om een andere persoon gaat. Nog niet ingevulde rekeninggegevens die van jou kwamen worden leeggemaakt, zodat de indiener zijn eigen gegevens invult. Laat het vinkje aan om de indiener op het nieuwe adres de link en de huidige stand te sturen, want eerdere mails gingen naar het verkeerde adres.

Onder elke bijlage staat **Bijlage vervangen**. Daarmee zet je een nieuwe versie in de plaats van de bon of factuur, bijvoorbeeld een met de hand getekende factuur van de voorzitter. Het oude bestand wordt verwijderd. Was de declaratie al goedgekeurd, dan krijgt het nieuwe bestand dezelfde paraaf (de getekende paraaf, naam van de voorzitter en tijdstip van de goedkeuring), zodat de boekhouder en secretaris de geparafeerde versie blijven zien. In de geschiedenis staat "Bijlage vervangen door beheerder" met de oude en de nieuwe bestandsnaam.

Onderaan de declaratie staat **Declaratie wissen**. Na het aanvinken van de bevestiging wordt de declaratie definitief verwijderd, met de bijlagen (ook de geparafeerde versies) op schijf, de geschiedenis en de interne opmerkingen. Handig om testdata op te ruimen; het kan niet ongedaan worden gemaakt.

## Eenvoudige weergave

Voor wie niet veel met computers doet is er een **eenvoudige weergave**, voor voorzitter, boekhouder en secretaris. Na het inloggen staat dan alleen wat op die persoon wacht, als grote kaarten met bedrag, omschrijving en een knop als **Bekijken en goedkeuren**. Na het goedkeuren (of klaarzetten, of betaling uitvoeren) kom je meteen terug op de takenlijst, met de melding dat het gelukt is. Instellingen en Nieuwe declaratie staan niet in het menu; via **Alle declaraties bekijken** blijft de volledige lijst bereikbaar.

Iedereen zet dit zelf aan of uit onder zijn naam (**Eenvoudige weergave**). De beheerder kan het ook per persoon aanzetten onder **Instellingen → Gebruikers → Bewerken**.

## Nieuwe gebruikers en wachtwoord vergeten

Bij **Instellingen → Gebruikers → Gebruiker toevoegen** staat het vinkje **Welkomstmail sturen** standaard aan. De nieuwe gebruiker krijgt dan een mail met een link om zelf een wachtwoord te kiezen, een korte uitleg over hoe een declaratie door het proces gaat, wat hij zelf doet (per rol), het declaratie-adres en een link naar de helppagina. Het wachtwoordveld mag je dan leeg laten. Vul je wel een wachtwoord in, dan werkt dat ook, en kan de gebruiker via de link alsnog een eigen wachtwoord kiezen.

- De link in de welkomstmail is 7 dagen geldig en werkt één keer.
- Heeft iemand de mail niet gekregen, of is de link verlopen? Kies bij de gebruiker **Bewerken → Welkomstmail opnieuw sturen**.
- Op het inlogscherm staat **Wachtwoord vergeten?**. Wie daar zijn e-mailadres invult, krijgt een link om een nieuw wachtwoord te kiezen. Die link is 2 uur geldig en werkt één keer. Een extra e-mailadres mag ook; de mail gaat altijd naar het hoofdadres.
- Het antwoord op het scherm is altijd hetzelfde, ook als het adres niet bestaat of het account uit staat. Zo kan niemand uitzoeken welke adressen een account hebben. Per adres gaan er hoogstens 3 mails per uur uit.
- Het oude wachtwoord blijft werken tot er een nieuw is gekozen. Staat tweestapsverificatie aan, dan blijft die gewoon gelden.
- De links zijn ondertekend met `SECRET_KEY`. Wijzig je die sleutel, dan werken verstuurde links niet meer.

## Meerdere e-mailadressen per gebruiker

Heeft iemand meer dan één e-mailadres (bijvoorbeeld een privé- en een werkadres), dan vult de beheerder de extra adressen in onder **Instellingen → Gebruikers → Bewerken → Extra e-mailadressen**, één per regel. Daarna:

- kan die persoon met elk van die adressen inloggen (met hetzelfde wachtwoord);
- wordt een bon die vanaf een extra adres binnenkomt herkend als van die gebruiker: de declaratie komt op naam van het hoofdadres, met de bewaarde rekeninggegevens, en staat in zijn eigen overzicht;
- gaat alle mail van de tool naar het hoofdadres;
- verhuizen declaraties die al eerder vanaf een toegevoegd adres binnenkwamen naar het hoofdadres.

Een adres kan maar bij één gebruiker horen. Alleen een beheerder kan de adressen wijzigen; de gebruiker ziet ze op zijn accountpagina.

## Meekijken als een andere gebruiker (beheerder)

Onder **Instellingen → Gebruikers** staat bij elke actieve gebruiker de knop **Meekijken**. Je ziet het portaal dan precies zoals die persoon het ziet: dezelfde declaraties, dezelfde taken en dezelfde knoppen. Zo kun je bijvoorbeeld de voorzitter aan de telefoon uitleggen waar hij moet klikken, of controleren wat een lid met de rol Gebruiker ziet.

Meekijken is alleen-lezen. Een gele balk bovenaan laat zien met wie je meekijkt; knoppen zijn grijs en de server weigert elke wijziging (goedkeuren, opmerkingen, instellingen, account). Met **Stoppen met meekijken** ben je weer jezelf. Elke keer dat je gaat meekijken komt in het logboek onder **Inlogs** ("Meegekeken als ...").

Indieners zonder account hebben geen portaal; hun eigen pagina open je via de link bij de declaratie.

## Het hele proces testen (beheerder)

Met een **testdeclaratie** loop je als beheerder het hele proces zelf door, zonder dat de andere bestuursleden er iets van merken. Je bent de indiener en speelt bij die declaratie ook de voorzitter, de boekhouder en de secretaris.

Zo maak je er een:

- stuur vanaf het e-mailadres van je account een mail met als onderwerp **proces test** naar het declaratie-adres (hoofdletters maken niet uit; een bijlage mag, maar hoeft niet), of
- klik onder **Nieuwe declaratie** op **Testdeclaratie maken**.

Heb je geen bon toegevoegd, dan krijgt de declaratie een voorbeeldbon (pdf). Daarna gaat alles zoals bij een echte declaratie: je krijgt de bevestiging met de link om de gegevens in te vullen, de taakmails met de bijlagen, de goedkeurlink (die krijg je bij een testdeclaratie altijd, zodat je ook die kunt proberen), de paraaf op de bon, de herinneringen, je eigen meldingen en de teller op het app-icoon.

Wat je anders ziet en wat de anderen níet merken:

- het kenmerk begint met **TEST-** (bijvoorbeeld TEST-D2026-0001); echte declaraties houden hun eigen doorlopende nummering;
- de declaratie heeft een gestreept label **TEST** en een balk bovenaan de pagina;
- alleen jij ziet de declaratie, in het overzicht, bij **Mijn taken** en op het app-icoon. De andere bestuursleden krijgen er geen taak, herinnering of melding over en kunnen hem niet openen.

Een mail met onderwerp **proces test** van iemand die geen beheerder is, wordt gewoon een gewone declaratie.

Ben je klaar, dan wis je al je testdeclaraties in één keer: in het overzicht staat bovenaan **Je hebt … testdeclaratie(s)**; vink aan en klik **Testdeclaraties wissen**. Eén testdeclaratie wissen kan ook, net als elke andere declaratie, onderaan de declaratie zelf. Verwijder je een beheerder, dan gaan zijn testdeclaraties mee.

## Herinneringen

Elke ochtend (instelbaar) krijgt iedereen met openstaande taken één mail met een overzicht. Bestuursleden die het aanzetten krijgen in dezelfde ronde ook een melding van taken die te lang openstaan (zie [Beheer](#beheer)). Indieners die hun gegevens nog niet hebben ingevuld krijgen ook een herinnering, niet elke dag maar 2, 5 en 10 dagen na binnenkomst. Verder krijgt een indiener alleen mail als de status van de declaratie verandert.

Antwoordt iemand op een mail van de tool (onderwerp met Re:, Fwd: en het kenmerk van een bestaande declaratie), dan wordt dat geen nieuwe declaratie, ook niet als er een logo of foto in de handtekening zit. Zat er een bijlage bij, dan krijgt de afzender een mail dat een nieuwe bon via een nieuwe mail moet. In het logboek staat zo'n mail als "Antwoord op een eerdere mail".

## Beheer

Rechtsboven staat het menu **Instellingen**. Wat je daarin ziet hangt af van je rol:

| Rol | Gebruikers | Logboek | Mailinstellingen | Meldingen | Updates |
| --- | --- | --- | --- | --- | --- |
| Gebruiker | – | – | – | – | – |
| Voorzitter, boekhouder, secretaris | bekijken | ja | – | eigen | – |
| Beheerder | bekijken en wijzigen | ja | ja | eigen + beheer | ja |

De rol Beheerder geeft geen rechten in de declaratiestappen. Goedkeuren kan alleen de voorzitter, de betaling klaarzetten alleen de boekhouder en de betaling uitvoeren alleen de secretaris. Heeft iemand meerdere rollen, dan mag hij de stappen van al die rollen zetten.

Gebruikers met de rol **Beheerder** voegen op de pagina **Gebruikers** mensen toe. Met **Bewerken** pas je naam, e-mailadres, taal en rollen aan, zet je een account uit of stel je een nieuw wachtwoord in. Onderaan die pagina kun je een gebruiker **verwijderen**. Komt iemand al voor in de geschiedenis van een declaratie (bijvoorbeeld omdat hij iets heeft goedgekeurd), dan wordt het account niet gewist maar uitgeschakeld en geanonimiseerd, zodat het logboek blijft kloppen. Je eigen account kun je niet verwijderen of uitzetten, en je houdt altijd de rol Beheerder. Geef leden die zelf declaraties willen indienen de rol **Gebruiker**: zij kunnen inloggen, een declaratie aanmaken en alleen hun eigen declaraties en de status daarvan zien. Iedereen kan onder zijn eigen naam (rechtsboven) zijn taal en wachtwoord wijzigen.

Onder **Logboek** (voor bestuursleden en beheerders) staan drie tabbladen:

- **Inlogs**: wie wanneer heeft ingelogd, vanaf welk IP-adres en met welke browser.
- **Mislukte inlogpogingen**: met de reden (onbekend e-mailadres, verkeerd wachtwoord, account staat uit of tijdelijk geblokkeerd na te veel pogingen). Veel pogingen vanaf één onbekend IP-adres wijzen op iemand die wachtwoorden probeert te raden.
- **Binnengekomen mail**: afzender, onderwerp, aantal bijlagen en wat de tool ermee deed (declaratie aangemaakt, geweigerd omdat er geen bijlage was, genegeerd als automatisch bericht, of mislukt).

Je kunt zoeken op e-mailadres, IP-adres, afzender of onderwerp. Regels ouder dan `LOG_RETENTION_DAYS` (standaard 90 dagen) worden automatisch verwijderd.

Bij een bestuurswissel: maak een account voor de nieuwe bestuurder met de juiste rol en zet het oude account uit. De geschiedenis van eerdere declaraties blijft bewaard.

Beheerders vinden onder **Instellingen → Mailinstellingen** de gegevens van de mailbox (SMTP voor versturen, IMAP voor ophalen). Daar pas je ze aan zonder `.env` te wijzigen en test je de verbinding met één klik; zie [Configuratie](configuratie.md#mailinstellingen-in-het-portaal).

Onder **Instellingen → Meldingen** kiest elk bestuurslid (voorzitter, boekhouder, secretaris en beheerder) zelf bij welke gebeurtenissen hij een e-mail wil krijgen. Het is een persoonlijke instelling: wat jij aanzet geldt alleen voor jou. Standaard staat alles uit. Wie de eenvoudige weergave gebruikt vindt de pagina via de link op de eigen accountpagina (onder je naam).

- **Nieuwe declaratie**: zodra er een declaratie binnenkomt, per mail of via het portaal, met indiener, bedrag en een link. Maak je zelf een declaratie aan, dan krijg je geen mail.
- **Statuswijzigingen**: bij elke stap (gegevens ingevuld, goedgekeurd, betaling klaargezet, betaald, afgewezen, stap ongedaan gemaakt), met wie de stap zette. Je krijgt geen melding van stappen die je zelf zet, en ook niet als de declaratie daarna op jou wacht: dan krijg je al de gewone mail met je taak.
- **Taak staat te lang open**: zodra een declaratie langer dan het gekozen aantal dagen (standaard 3, in te stellen van 1 tot 365) in dezelfde stap staat, ook als iemand anders aan zet is of de indiener zijn gegevens nog moet invullen. Je krijgt per taak maar één melding; gaat de declaratie naar de volgende stap, dan telt die als nieuwe taak. De melding gaat mee met de dagelijkse herinneringsronde, in één mail per persoon.

Beheerders zien daaronder nog drie meldingen:

- **Iemand logt in**: bij elke geslaagde login, met gebruiker, tijdstip, IP-adres en browser.
- **Tijdelijke inlogblokkering**: één mail zodra een e-mailadres of IP-adres na te veel mislukte pogingen 15 minuten wordt geblokkeerd.
- **Binnengekomen e-mail**: bij elk bericht in de declaratiemailbox, met afzender, onderwerp en wat de tool ermee deed. Automatische berichten zoals afwezigheidsmeldingen tellen niet mee.

Iedereen krijgt de meldingen in de eigen taal. Stonden de beheermeldingen al aan voor de update naar deze versie, dan staan ze daarna aan voor elke beheerder.

## Tweestapsverificatie

Iedereen met een account kan onder de eigen naam (rechtsboven) **tweestapsverificatie** aanzetten. Na het wachtwoord vraagt de tool dan om een code van 6 cijfers. Je kiest zelf hoe je die krijgt:

- **Authenticator-app** (aanbevolen): kies *Instellen met app*, scan de QR-code met bijvoorbeeld Google Authenticator, Microsoft Authenticator of Bitwarden (of typ de sleutel over) en vul ter controle de code in die de app toont.
- **Code per e-mail**: kies *Instellen met e-mail*. De tool stuurt een code naar je e-mailadres; vul die in om het aan te zetten. Bij elke login krijg je een nieuwe code, die 10 minuten geldig is. Met *Stuur een nieuwe code* vraag je (hooguit één keer per minuut) een nieuwe aan.

Daarna krijg je **10 herstelcodes**. Bewaar ze goed, bijvoorbeeld in je wachtwoordmanager: zonder telefoon of mail log je daarmee toch in, en elke code werkt één keer. Op de accountpagina zie je hoeveel er nog over zijn en maak je nieuwe aan. Uitzetten kan daar ook, met je wachtwoord.

Een beheerder ziet op de pagina **Gebruikers** wie 2FA gebruikt (App of E-mail). Is iemand zowel de telefoon als de herstelcodes kwijt, dan zet de beheerder het via **Bewerken → Tweestapsverificatie resetten** uit; die persoon logt daarna in met alleen het wachtwoord en kan het opnieuw instellen.

## Als app op je telefoon

De tool is een web-app (PWA): je kunt hem op Android en iPhone op het beginscherm zetten, zonder app-winkel. Hij opent dan schermvullend en werkt verder precies als de website; een update op de server is meteen in de app te zien.

- **Android (Chrome):** menu (⋮) → **App installeren** of **Toevoegen aan startscherm**.
- **iPhone/iPad (Safari):** deelknop → **Zet op beginscherm**.

**Teller op het icoon.** Wacht er een taak op je, dan staat het aantal op het app-icoon. Dat werkt op iPhone/iPad (iOS 16.4 of nieuwer; zet het één keer aan via **Mijn account → Teller op app-icoon aanzetten**, iOS vraagt dan om meldingen toe te staan) en op Windows/macOS. De teller wordt bijgewerkt zodra je de app opent of er weer naartoe gaat; een teller die verandert terwijl de app dicht is, of een teller op Android, kan alleen met pushmeldingen.

De app bewaart geen declaraties of bankgegevens op de telefoon; zonder internet toont hij alleen een melding dat er geen verbinding is. Op de iPhone log je in de app apart in, los van Safari. Installeren werkt alleen via https, dus op de echte server (niet op `http://localhost`, behalve in Chrome op dezelfde computer).

## Hulp

Via **Help** rechtsboven staat deze uitleg ook in de tool zelf, in het Nederlands en Engels. Ingelogde medewerkers zien de onderdelen voor hun eigen rol gemarkeerd.

## Bijlagen bekijken

Bonnen en facturen staan direct op de pagina van de declaratie: foto's als afbeelding, pdf's in een ingebouwde viewer. Na goedkeuring staat de eerste pagina met paraaf meteen open als afbeelding, zodat je ook op een telefoon in één oogopslag de hele pagina en de paraaf ziet (tik erop om in te zoomen); "pdf openen in nieuw venster" opent de pdf met paraaf; de originele factuur zonder paraaf staat er als kleine link onder. HEIC-foto's (iPhone) kunnen de meeste browsers niet op de pagina tonen; open die via de link.
