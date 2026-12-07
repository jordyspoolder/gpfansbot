# GPFans Nieuws V3
Upload alle bestanden inclusief .github. Behoud sent.json.
Secrets: DISCORD_WEBHOOK en DISCORD_ROLE_ID. Optionele variable: RSS_URL.
Actions > GPFans Nieuws > Run workflow voert uitsluitend een test uit. De test stuurt een Discord-bericht met RSS-status en indien beschikbaar het laatste artikel. Bij een onbereikbare webhook staat de fout alleen in Actions. De test wijzigt geen verzendgeschiedenis.
Geplande runs iedere vijf minuten sturen uitsluitend nieuwe artikelen; de eerste geplande run initialiseert de geschiedenis. Contents write is nodig voor opslag.

## Discord-rol
Schakel ontwikkelaarsmodus in, kopieer de rol-ID en sla deze op als DISCORD_ROLE_ID in GitHub Secrets. Maak de rol vermeldbaar in Discord. De oude DISCORD_MEMBER_ID is niet meer nodig.
