import os, json, pathlib, time, re
import requests
import feedparser
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

path = pathlib.Path('sent.json')
url = os.environ.get('RSS_URL') or 'https://www.gpfans.com/nl/rss.xml'
mode = os.environ.get('BOT_MODE') or 'normal'
role = os.environ.get('DISCORD_ROLE_ID', '')
webhook = os.environ.get('DISCORD_WEBHOOK', '')

def image_url(value, base):
    if not isinstance(value, str) or not value.strip():
        return None
    result = urljoin(base, value.strip())
    p = urlsplit(result)
    return result if p.scheme in ('http', 'https') and p.hostname and not p.username else None

class ArticleImages(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.images = {}
        self.paragraphs = []
        self.current = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'p':
            self.current = []
        if tag == 'meta':
            key = a.get('property') or a.get('name') or a.get('itemprop')
            if key and a.get('content'):
                self.images.setdefault(key.lower(), a['content'])
        elif tag == 'link' and a.get('rel') == 'image_src':
            self.images.setdefault('image_src', a.get('href'))

    def handle_data(self, data):
        if self.current is not None:
            self.current.append(data)
    def handle_endtag(self, tag):
        if tag == 'p' and self.current is not None:
            self.paragraphs.append(' '.join(' '.join(self.current).split()))
            self.current = None

class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
    def handle_data(self, data):
        self.parts.append(data)

def clean(value, limit=650):
    parser = PlainText()
    parser.feed(str(value or ''))
    text = ' '.join(' '.join(parser.parts).split())
    return text if len(text) <= limit else text[:limit-1].rsplit(' ', 1)[0] + '…'

def article_details(entry):
    link = entry['link']
    summary = clean(entry.get('summary') or entry.get('description'))
    image = find_image(entry)
    short = ''
    try:
        if urlsplit(link).hostname in ('gpfans.com', 'www.gpfans.com'):
            response = requests.get(link, timeout=15, headers={'User-Agent': 'GPFansDiscordReader/1.0'})
            response.raise_for_status()
            parser = ArticleImages()
            parser.feed(response.text)
            short = clean(parser.images.get('og:description') or parser.images.get('description'), 250)
            if not summary:
                summary = short
    except (requests.RequestException, ValueError):
        print('Artikelomschrijving ophalen mislukt; RSS wordt gebruikt.')
    return image, summary, short or clean(summary, 250)

def find_image(entry):
    link = entry['link']
    for key in ('media_content', 'media_thumbnail', 'enclosures'):
        for item in entry.get(key, []):
            mime = item.get('type', '')
            if key == 'enclosures' and not mime.startswith('image/'):
                continue
            if mime and not mime.startswith('image/'):
                continue
            if item.get('medium') not in (None, '', 'image'):
                continue
            image = image_url(item.get('url') or item.get('href'), link)
            if image:
                return image
    try:
        if urlsplit(link).hostname not in ('gpfans.com', 'www.gpfans.com'):
            return None
        response = requests.get(link, timeout=15, headers={'User-Agent': 'GPFansDiscordReader/1.0'})
        response.raise_for_status()
        parser = ArticleImages()
        parser.feed(response.text)
        for key in ('og:image:secure_url', 'og:image', 'og:image:url', 'twitter:image', 'twitter:image:src', 'image', 'image_src'):
            image = image_url(parser.images.get(key), response.url)
            if image:
                return image
    except (requests.RequestException, ValueError):
        print('Artikelafbeelding ophalen mislukt; nieuws blijft beschikbaar.')
    return None

def send(title, link=None, test=False, image=None, description=None, summary=None, article_title=None):
    if not role.isdigit() or not webhook.startswith('https://discord.com/api/webhooks/'):
        raise SystemExit('Controleer DISCORD_ROLE_ID en DISCORD_WEBHOOK')
    embed = {'title': (article_title or title)[:256], 'color': 3092790, 'author': {'name': 'GPFans'}}
    if test:
        embed['footer'] = {'text': 'GPFans | TEST'}
    if link:
        embed['url'] = link
    if image:
        embed['image'] = {'url': image}
    if description:
        embed['description'] = description
    content = '\n\n'.join(part for part in ([title, link, summary, f'<@&{role}>'] if link else [title, f'<@&{role}>']) if part)
    payload = {'username': 'GPFans Nieuws', 'content': content[:1800] + ('\n<@&' + role + '>' if len(content) > 1800 else ''), 'allowed_mentions': {'parse': [], 'roles': [role]}, 'embeds': [embed]}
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
    r = requests.get(url, timeout=30, headers={'Cache-Control': 'no-cache', 'Pragma': 'no-cache', 'User-Agent': 'GPFansDiscordReader/1.0'})
    print(f'RSS HTTP {r.status_code}; cache age: {r.headers.get("Age", "onbekend")}')
    r.raise_for_status()
    feed = feedparser.parse(r.content)
    items = [(e.get('link'), e.get('title', 'GPFans nieuws'), e) for e in feed.entries if e.get('link')]
    if not feed.version or not items:
        raise ValueError('Geen geldige RSS-feed met artikelen')
    print(f'RSS OK: {len(items)} artikelen gevonden')
    print('Eerste artikel in feed:', items[0][1], items[0][0])
    return items

def save(sent):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(sorted(sent), indent=2), encoding='utf-8')
    temp.replace(path)

print('Uitvoeringsmodus:', mode)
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
            save({link for link, _, _ in items})
            storage_status = 'Verzendgeschiedenis geïnitialiseerd'
            print('Startpunt opgeslagen tijdens handmatige test.')
    except (OSError, ValueError):
        send('TEST: RSS en Discord werken, maar verzendgeschiedenis is ongeldig.', test=True)
        raise SystemExit('Opslagtest mislukt') from None
    link, title, entry = items[0]
    image, summary, short = article_details(entry)
    status = f'TEST GESLAAGD | RSS: {len(items)} artikelen | {storage_status} | Afbeelding: {"gevonden" if image else "niet gevonden"}'
    send(status + '\n' + title, link, test=True, image=image, description=short, summary=summary, article_title=title)
    raise SystemExit(0)
if mode != 'normal':
    raise SystemExit('Onbekende modus')
items = fetch_items()
if not path.exists():
    save({link for link, _, _ in items})
    print('Eerste uitvoering: bestaande artikelen overgeslagen.')
    raise SystemExit(0)
history = json.loads(path.read_text(encoding='utf-8'))
if not isinstance(history, list) or not all(isinstance(x, str) for x in history):
    raise SystemExit('Ongeldige verzendgeschiedenis')
sent = set(history)
print(f'Bekend: {len(sent)}; nieuw in RSS: {sum(link not in sent for link, _, _ in items)}')
for link, title, entry in reversed(items):
    if link in sent:
        continue
    image, summary, short = article_details(entry)
    send(title, link, image=image, description=short, summary=summary)
    sent.add(link)
    save(sent)
    print('Verzonden:', title)
    time.sleep(2)
