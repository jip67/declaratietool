# Declaratietool

Een kleine, zelf te hosten webapplicatie om declaraties van een vereniging of stichting af te handelen: van een gemailde foto van een bon tot en met de betaling.

- **Indienen per mail.** Iemand mailt een foto of pdf van de bon naar één vast adres en krijgt direct een bevestiging met een persoonlijke link.
- **Leverancier en factuurnummer voorgesteld.** De tool leest ze van de bon of factuur (pdf-tekst, of OCR met Tesseract op de eigen server) en vult ze in als omschrijving 1; iedereen die de declaratie bewerkt kan het aanpassen.
- **Aanvullen via een link.** Via die link vult de indiener bedrag, omschrijving, IBAN en tenaamstelling in. Rekeninggegevens worden onthouden voor een volgende keer (en blijven aan te passen).
- **Goedkeuren met paraaf.** De voorzitter krijgt een mail, zet met vinger, pen of muis een paraaf en keurt goed; die paraaf komt met naam, datum en kenmerk op de bonnen (pdf).
- **Betalen.** De boekhouder krijgt een mail met alle gegevens en de geparafeerde bonnen en zet de betaling klaar bij de bank. Daarna krijgt de secretaris bericht om de betaling uit te voeren.
- **Altijd op de hoogte.** De indiener krijgt bericht bij ontvangst en als er betaald (of afgewezen) is, en desgewenst bij elke tussenstap. Wie nog een taak open heeft, krijgt elke dag een herinnering.
- **Portaal.** Voorzitter, boekhouder en secretaris loggen in om de status van alle declaraties te zien en kunnen zelf een declaratie aanmaken namens iemand.
- **Meertalig.** Nederlands en Engels; een taal toevoegen is één bestand vertalen.
- **Docker.** Draait met `docker compose` op een eigen server, met automatisch https voor je eigen domein. Bijwerken via GitHub.

| Indiener vult gegevens aan | Voorzitter keurt goed |
| --- | --- |
| ![Formulier voor de indiener](docs/img/indiener.png) | ![Declaratie in het portaal](docs/img/portaal-detail.png) |

## Hoe het werkt

```mermaid
flowchart LR
    A[Mail met bon] --> B[Ontvangen<br/>bevestiging + link]
    B -->|indiener vult aan| C[Wacht op goedkeuring]
    C -->|voorzitter keurt goed<br/>+ paraaf| D[Goedgekeurd]
    D -->|boekhouder zet<br/>betaling klaar| E[Betaling klaargezet]
    E -->|secretaris voert<br/>betaling uit| F[Betaald]
    C & D & E -.->|afwijzen| X[Afgewezen]
```

Meer uitleg per rol staat in [docs/gebruik.md](docs/gebruik.md).

## Snel starten

Je hebt nodig: een server met Docker, een domeinnaam en een mailbox (IMAP + SMTP) voor de declaraties.

```bash
git clone https://github.com/<jouw-naam>/declaratietool.git
cd declaratietool
cp .env.example .env        # vul domein, wachtwoorden en mailgegevens in
docker compose up -d --build
docker compose exec app python -m app.cli create-user \
    --email jij@example.org --name "Jouw naam" --roles admin,treasurer
```

Open daarna `https://<jouw-domein>` en log in. Voeg via **Instellingen → Gebruikers** de voorzitter en secretaris toe.

Bijwerken naar de nieuwste versie kan met **Instellingen → Bijwerken** in het portaal (zie [bijwerken.md](docs/bijwerken.md)), of met de hand:

```bash
git pull && docker compose up -d --build
```

## Documentatie

- [Beheerdocument](docs/beheer.md): beheer, herstel, noodscenario's en wat er gebouwd is
- [Stappenplan](docs/stappenplan.md): van nul tot werkende tool, inclusief domein en mail
- [Installeren op een VPS bij OVH](docs/ovh-vps.md): stap voor stap, met installatiescript
- [Installatie en bijwerken](docs/installatie.md)
- [Bijwerken via het portaal](docs/bijwerken.md): de knop voor de beheerder en hoe die werkt
- [Installeren met Portainer](docs/portainer.md) (met je eigen reverse proxy)
- [Configuratie](docs/configuratie.md): alle instellingen in `.env`
- [Back-up](docs/backup.md): elke nacht versleuteld naar Google Drive, en terugzetten
- [Beveiliging](docs/beveiliging.md): wat de tool zelf doet en hoe je de server dichtzet
- [Gebruik](docs/gebruik.md): wat elke rol doet
- [QR-pagina](docs/qr.md): optionele pagina met wachtwoord om QR-codes te maken, op een eigen subdomein
- [Ontwikkelen](docs/ontwikkeling.md): lokaal draaien, tests, een taal toevoegen

## Techniek

Python 3.13, FastAPI, SQLAlchemy + Alembic, PostgreSQL, Jinja2, Caddy. Geen JavaScript-framework; de pagina's werken ook prima op een telefoon.

## Licentie

[MIT](LICENSE)
