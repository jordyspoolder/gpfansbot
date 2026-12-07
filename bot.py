import os, json, pathlib, time
import requests
import feedparser

path = pathlib.Path('sent.json')
url = os.environ.get('RSS_URL') or 'https://www.gpfans.com/nl/rss.xml'
member = os.environ['DISCORD_MEMBER_ID']
webhook = os.environ['DISCORD_WEBHOOK']
if not member.isdigit():
    raise SystemExit('Ongeldige member-ID')
r = requests.get(url, timeout=30)
r.raise_for_status()
feed = feedparser.parse(r.content)
if not feed.entries or not feed.version:
    raise SystemExit('Geen geldige RSS-feed met artikelen gevonden')
items = [(e.get('link'), e.get('title', 'GPFans nieuws')) for e in feed.entries if e.get('link')]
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
    payload = {'username': 'GPFans Nieuws', 'content': f'<@{member}>', 'allowed_mentions': {'parse': [], 'users': [member]}, 'embeds': [{'title': title[:256], 'url': link, 'color': 15158332, 'footer': {'text': 'Bron: GPFans'}}]}
    response = requests.post(webhook, json=payload, timeout=30)
    if response.status_code == 429:
        time.sleep(float(response.json().get('retry_after', 5)))
        response = requests.post(webhook, json=payload, timeout=30)
    if not response.ok:
        raise SystemExit(f'Discord HTTP {response.status_code}')
    sent.add(link)
    save(sent)
    print('Verzonden:', title)
    time.sleep(2)
