import os, json, pathlib, time
import requests
import feedparser

path = pathlib.Path('sent.json')
url = os.environ.get('RSS_URL') or 'https://www.gpfans.com/nl/rss.xml'
mode = os.environ.get('BOT_MODE') or 'normal'
member = os.environ.get('DISCORD_MEMBER_ID', '')
webhook = os.environ.get('DISCORD_WEBHOOK', '')
def send(title, link=None, test=False):
    if not member.isdigit() or not webhook.startswith('https://discord.com/api/webhooks/'):
        raise SystemExit('Controleer DISCORD_MEMBER_ID en DISCORD_WEBHOOK')
    embed = {'title': title[:256], 'color': 15158332, 'footer': {'text': 'GPFans | TEST' if test else 'Bron: GPFans'}}
    if link:
        embed['url'] = link
    payload = {'username': 'GPFans Nieuws', 'content': f'<@{member}>', 'allowed_mentions': {'parse': [], 'users': [member]}, 'embeds': [embed]}
    try:
        response = requests.post(webhook, json=payload, timeout=30)
        if response.status_code == 429:
            time.sleep(min(60, float(response.json().get('retry_after', 5))))
            response = requests.post(webhook, json=payload, timeout=30)
    except requests.RequestException:
        raise SystemExit('Discord verbinding mislukt') from None
    if not response.ok:
        raise SystemExit(f'Discord HTTP {response.status_code}')
    print('Discord succesvol:', title)

def fetch_items():
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    feed = feedparser.parse(r.content)
    items = [(e.get('link'), e.get('title', 'GPFans nieuws')) for e in feed.entries if e.get('link')]
    if not feed.version or not items:
        raise ValueError('Geen geldige RSS-feed met artikelen')
    print(f'RSS OK: {len(items)} artikelen gevonden')
    return items

if mode == 'test_all':
    try:
        items = fetch_items()
    except (requests.RequestException, ValueError):
        send('TEST: Discord werkt, maar RSS ophalen mislukt. Controleer RSS_URL en de GitHub logs.', test=True)
        raise SystemExit('RSS-test mislukt') from None
    try:
        if path.exists():
            history = json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(history, list) or not all(isinstance(x, str) for x in history):
                raise ValueError('Ongeldige geschiedenis')
            storage_status = 'Verzendgeschiedenis OK'
        else:
            storage_status = 'Verzendgeschiedenis nog niet aangemaakt'
    except (OSError, ValueError):
        send('TEST: RSS en Discord werken, maar verzendgeschiedenis is ongeldig.', test=True)
        raise SystemExit('Opslagtest mislukt') from None
    link, title = items[0]
    send(f'TEST GESLAAGD | RSS: {len(items)} artikelen | {storage_status} | Laatste nieuws: {title}', link, test=True)
    raise SystemExit(0)
if mode != 'normal':
    raise SystemExit('Onbekende modus')
items = fetch_items()
def save(sent):
    path.write_text(json.dumps(sorted(sent), indent=2), encoding='utf-8')
if not path.exists():
    save({link for link, _ in items})
    print('Eerste uitvoering: bestaande artikelen overgeslagen.')
    raise SystemExit(0)
sent = set(json.loads(path.read_text(encoding='utf-8')))
for link, title in reversed(items):
    if link in sent:
        continue
    send(title, link)
    sent.add(link)
    save(sent)
    print('Verzonden:', title)
    time.sleep(2)
