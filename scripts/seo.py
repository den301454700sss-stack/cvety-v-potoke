"""Search metadata for the public GitHub Pages project."""
import json
import re
from urllib.parse import urljoin
from xml.etree import ElementTree as ET

from lxml import html

BASE = 'https://den301454700sss-stack.github.io/cvety-v-potoke/'
VERIFY = """<meta name="google-site-verification" content="pwNPo0irzZs6RyNx6QLUyQNVGmhYWhQmAO7XsCHK2-0">
<meta name="msvalidate.01" content="897BCE7477D80BBE92DEA779E2B7F12D">"""


def products(data, tree):
    items = {i['url']: i for i in data['items'] if i['id'] != 'portrait'}
    entries = []
    for link in tree.xpath('//article/a'):
        i = items[link.get('href')]
        # A starting amount or a quotation is not a fixed purchase price.
        item = {'@type': 'WebPage', 'name': i['name'], 'url': i['url'],
                'description': i['description'], 'image': urljoin(BASE, i['photo'])}
        if i['price_type'] == 'fixed' and i['price_scope'] != 'series':
            item['@type'] = 'Product'
            item['offers'] = {
                '@type': 'Offer', 'url': i['url'], 'price': i['price'],
                'priceCurrency': data['currency'],
                'priceSpecification': {
                    '@type': 'UnitPriceSpecification', 'priceCurrency': data['currency'],
                    'price': i['price'], 'unitText': i['unit']
                }
            }
        entries.append({'@type': 'ListItem', 'position': len(entries)+1, 'item': item})
    if len(entries) != len(items):
        raise ValueError('Catalog mismatch')
    return {'@type': 'ItemList', 'itemListElement': entries}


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
            page.update({'@type': 'CollectionPage', 'mainEntity': products(data, tree)})
        else:
            page['breadcrumb'] = {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'item': BASE, 'name': 'Каталог'},
                {'@type': 'ListItem', 'position': 2, 'item': url, 'name': tree.xpath('string(//h1)')}]}
        if path.name == 'FAQ.html':
            page.update({'@type': 'FAQPage', 'mainEntity': faq(tree)})
        payload = json.dumps({'@context': 'https://schema.org', '@graph': [site, page]},
                             ensure_ascii=False).replace('<', '\\u003c')
        head = (f'<link rel="canonical" href="{url}">\n'
                f'<link rel="sitemap" type="application/xml" href="{BASE}sitemap.xml">\n'
                f'<script type="application/ld+json">{payload}</script>\n')
        if home:
            head += VERIFY
        path.write_text(source.replace('</head>', head+'</head>', 1).replace('href="index.html"', 'href="./"'))
        ET.SubElement(ET.SubElement(sitemap, 'url'), 'loc').text = url
    ET.indent(sitemap)
    ET.ElementTree(sitemap).write(out/'sitemap.xml', encoding='utf-8', xml_declaration=True)
    (out/'robots.txt').write_text(f'User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n')

    # Public ownership file scoped to the project path for IndexNow submissions.
    key = '4065b471af83a3c67642a245615ab8a0'
    (out / (key + '.txt')).write_text(key, encoding='utf-8')
