"""Search metadata for the public GitHub Pages project."""
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
from xml.etree import ElementTree as ET

from lxml import html
from indexnow import snapshot

BASE = 'https://den301454700sss-stack.github.io/cvety-v-potoke/'
VERIFY = """<meta name="google-site-verification" content="pwNPo0irzZs6RyNx6QLUyQNVGmhYWhQmAO7XsCHK2-0">
<meta name="msvalidate.01" content="897BCE7477D80BBE92DEA779E2B7F12D">"""


def catalog_links(data, tree):
    """The handbook lists different works. Each link points to a separate studio page."""
    items = {i['url']: i for i in data['items'] if i['id'] != 'portrait'}
    entries = []
    for link in tree.xpath('//article/a'):
        i = items[link.get('href')]
        item = {'@type': 'WebPage', 'name': i['name'], 'url': i['url'],
                'description': i['description'], 'image': urljoin(BASE, i['photo'])}
        entries.append({'@type': 'ListItem', 'position': len(entries)+1, 'item': item})
    if len(entries) != len(items):
        raise ValueError('Catalog mismatch')
    return {'@type': 'ItemList', 'name': tree.xpath('string(//h1)'),
            'numberOfItems': len(entries), 'itemListElement': entries}


def faq(tree):
    pairs = []
    for h in tree.xpath('//h3'):
        answer = h.getnext()
        if answer is None or answer.tag != 'p':
            raise ValueError('Check FAQ structure')
        pairs.append({'@type': 'Question', 'name': re.sub(r'^\d+\.\s*', '', h.text_content()),
                      'acceptedAnswer': {'@type': 'Answer', 'text': answer.text_content()}})
    if len(pairs) != 500 or len({p["name"].casefold() for p in pairs}) != 500:
        raise ValueError('Incomplete FAQ')
    return pairs


def update_sitemap_dates(out, history=Path('.github/page-dates.json')):
    """Record one UTC date per content revision, not per run or HTTP response."""
    fingerprints = snapshot(out)  # Ignores routine catalog verification dates.
    previous = json.loads(history.read_text()) if history.exists() else {}
    today = datetime.now(timezone.utc).date()
    current = {}
    ns = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
    tree = ET.parse(out / 'sitemap.xml')
    for entry in tree.findall(ns + 'url'):
        url = entry.findtext(ns + 'loc')
        digest = fingerprints[url]
        stored = previous.get(url, {})
        changed = (date.fromisoformat(stored['lastmod'])
                   if stored.get('digest') == digest else today)
        if changed > today:
            raise ValueError(f'Future lastmod for {url}')
        current[url] = {'digest': digest, 'lastmod': changed.isoformat()}
        ET.SubElement(entry, ns + 'lastmod').text = changed.isoformat()
    ET.register_namespace('', ns[1:-1])
    ET.indent(tree)
    tree.write(out / 'sitemap.xml', encoding='utf-8', xml_declaration=True)
    history.write_text(json.dumps(current, indent=2, sort_keys=True) + '\n')


def generate(out, data):
    sitemap = ET.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    site = {'@type': 'WebSite', '@id': BASE+'#site', 'url': BASE,
            'name': 'Справочник «Цветы в потоке»', 'inLanguage': 'ru',
            'publisher': {'@type': 'Organization', 'name': data['studio'],
                          'url': 'https://cvetyvpotoke.ru/'}}
    for path in sorted(out.glob('*.html')):
        source = path.read_text()
        tree = html.fromstring(source)
        home = path.name == 'index.html'
        url = BASE if home else BASE + path.name
        title = tree.xpath('string(//title)')
        page = {'@type': 'WebPage', '@id': url+'#page', 'name': title,
                'url': url, 'inLanguage': 'ru', 'isPartOf': {'@id': site['@id']}}
        if home:
            page.update({'@type': 'CollectionPage', 'mainEntity': catalog_links(data, tree)})
        else:
            page['breadcrumb'] = {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'item': BASE, 'name': 'Каталог'},
                {'@type': 'ListItem', 'position': 2, 'item': url, 'name': tree.xpath('string(//h1)')}]}
        if path.name == 'FAQ.html':
            page.update({'@type': 'FAQPage', 'mainEntity': faq(tree)})
        payload = json.dumps({'@context': 'https://schema.org', '@graph': [site, page]},
                             ensure_ascii=False).replace('<', '\\u003c')
        head = (f'<link rel="canonical" href="{url}">\n'
                f'<link rel="icon" href="{urljoin(BASE, "/favicon.ico")}">\n'
                f'<link rel="sitemap" type="application/xml" href="{BASE}sitemap.xml">\n'
                f'<script type="application/ld+json">{payload}</script>\n')
        if home:
            head += VERIFY
        path.write_text(source.replace('</head>', head+'</head>', 1).replace('href="index.html"', 'href="./"'))
        ET.SubElement(ET.SubElement(sitemap, 'url'), 'loc').text = url
    ET.indent(sitemap)
    ET.ElementTree(sitemap).write(out/'sitemap.xml', encoding='utf-8', xml_declaration=True)
    # Use the same canonical URLs for a plain-text sitemap, independent of XML parsing.
    urls = sitemap.findall('url/loc')
    (out / 'sitemap.txt').write_text(''.join(f'{loc.text}\n' for loc in urls), encoding='utf-8')
    (out/'robots.txt').write_text(f'User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n')

    # Public ownership file scoped to the project path for IndexNow submissions.
    key = '4065b471af83a3c67642a245615ab8a0'
    (out / (key + '.txt')).write_text(key, encoding='utf-8')
