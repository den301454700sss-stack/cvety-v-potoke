"""Validate generated pages, feeds and incremental notification behavior."""
from pathlib import Path
from datetime import date as calendar_date, datetime, timezone
from urllib.parse import urljoin, urlsplit, parse_qs, parse_qsl, urlencode
from catalog import price as display_price
import json
from tempfile import TemporaryDirectory
from shutil import copy
from indexnow import snapshot, changes, BASE
from lxml import html

site = Path('_site')
api = site/'api/v1'
flowers = json.loads((api/'flowers.json').read_text())
items = json.loads((api/'catalog.json').read_text())['items']
assert len(flowers) == 50
for row in flowers + items:
    assert json.loads((site/row['api_url'].removeprefix(BASE)).read_text()) == row
for row in flowers:
    assert (site/row['image'].removeprefix(BASE)).is_file()
    assert row['name'] in (site/'llms-full.txt').read_text()
    assert row['credit']['author'] and row['credit']['license']
for path in site.glob('*.html'):
    tree = html.fromstring(path.read_text())
    assert tree.xpath('//head/link[@rel="icon"]/@href') == [urljoin(BASE, '/favicon.ico')], path
    for ref in tree.xpath('//@src | //@href'):
        name = ref.split('#')[0]
        if name and ':' not in name:
            assert (site/name).exists(), (name, path)
old = snapshot(site)
date = items[0]['checked']
local_date = '.'.join(reversed(date.split('-')))
with TemporaryDirectory() as tmp:
    folder = Path(tmp)
    copy(site/'sitemap.xml',folder)
    for path in site.glob('*.html'):
        body = path.read_text()
        for prefix in ('Цены каталога на ', 'Цены сверены ', 'Дата сверки каталога — ', 'РОСТОВ-НА-ДОНУ　 /　 '):
            body = body.replace(prefix+local_date,prefix+'01.01.2099')
        body = body.replace('Сверено '+date,'Сверено 2099-01-01')
        (folder/path.name).write_text(body)
    assert not changes(old,snapshot(folder)),changes(old,snapshot(folder))
    with (folder/'picker.html').open('a') as f:
        f.write('test')
    assert changes(old,snapshot(folder)) == [BASE+'picker.html']
print(len(old),'pages and',len(items)+len(flowers),'records verified')

from xml.etree import ElementTree as ET
faq = html.fromstring((site/'FAQ.html').read_text())
questions = faq.xpath('//main//h3')
knowledge = (site/'llms-full.txt').read_text()
assert len(questions) == 500
for number, element in enumerate(questions, 1):
    question = ' '.join(element.text_content().split())
    assert question.startswith(str(number)+'. ') and question in knowledge, question
assert len(html.fromstring((site/'districts.html').read_text()).xpath('//section')) == 8
assert len(html.fromstring((site/'calendar-2027.html').read_text()).xpath('//time')) == 100
health = json.loads((site/'health.json').read_text())
assert health['catalog_date'] == date
images = '{http://www.google.com/schemas/sitemap-image/1.1}loc'
def locations(name):
    return [el.text for el in ET.parse(site/name).iter(images)]
urls = locations('sitemap-images.xml')
assert len(set(urls)) == len(urls) == health['distinct_images']
assert not locations('sitemap.xml')
assert all(flower['image'] in urls for flower in flowers)

# Check both feeds, including the relationship between each page and its images.
ns = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
def map_entries(filename):
    root = ET.parse(site/filename).getroot()
    assert root.tag == ns+'urlset'
    rows = root.findall(ns+'url')
    locs = [row.findtext(ns+'loc') for row in rows]
    assert 0 < len(set(locs)) == len(rows) == len(root) <= 50000
    assert all(url.startswith(BASE) and '#' not in url for url in locs)
    return dict(zip(locs, rows))

pages = map_entries('sitemap.xml')
date_records = json.loads(Path('.github/page-dates.json').read_text())
assert set(date_records) == set(pages)
for loc, node in pages.items():
    assert len(node.findall(ns+'lastmod')) == 1
    stamp = node.findtext(ns+'lastmod')
    assert calendar_date.fromisoformat(stamp) <= datetime.now(timezone.utc).date()
    assert date_records[loc] == {'digest': old[loc], 'lastmod': stamp}
text_urls = (site / 'sitemap.txt').read_text(encoding='utf-8').splitlines()
assert text_urls == list(pages), 'Text and XML sitemaps differ'
assert all(not any(char.isspace() for char in url) for url in text_urls)
assert set(pages) == {BASE+('' if f.name=='index.html' else f.name) for f in site.glob('*.html')}
for loc, node in map_entries('sitemap-images.xml').items():
    assert loc in pages
    doc = html.fromstring((site/(loc.removeprefix(BASE) or 'index.html')).read_text())
    sources = {urljoin(BASE, src) for src in doc.xpath('//main//img/@src')}
    refs = [ref.text for ref in node.iter(images)]
    assert 1 <= len(refs) <= 1000 and set(refs) <= sources

home = html.fromstring((site/'index.html').read_text())
graph = json.loads(home.xpath('//script[@type="application/ld+json"]/text()')[0])['@graph']
cards = graph[1]['mainEntity']['itemListElement']
catalog = {i['url']:i for i in json.loads((site/'catalog.json').read_text())['items'] if i['id']!='portrait'}
assert {card['item']['url'] for card in cards} == set(catalog)
assert graph[1]['@type'] == 'CollectionPage'
listing = graph[1]['mainEntity']
assert listing['@type'] == 'ItemList' and listing['numberOfItems'] == len(cards) == len(catalog)
assert listing['name'] == home.xpath('string(//h1)')
visible_cards = home.xpath('//main//article')
assert len(visible_cards) == len(cards)
for pos, (card, visible) in enumerate(zip(cards, visible_cards), 1):
    assert card['@type'] == 'ListItem' and card['position'] == pos
    obj = card['item']
    src = catalog[obj['url']]
    assert obj['@type'] == 'WebPage' and 'offers' not in obj
    assert obj['name'] == visible.xpath('string(.//h3)') == src['name']
    assert obj['image'] == urljoin(BASE, visible.xpath('string(.//img/@src)'))
    assert visible.xpath('string(.//strong)') == display_price(src)
    assert obj['description'] == src['description']
    target = urlsplit(visible.xpath('string(.//a/@href)'))
    query = [(k,v) for k,v in parse_qsl(target.query) if not k.startswith('utm_')]
    assert target._replace(query=urlencode(query)).geturl() == src['url'], target


def check_catalog_types(node):
    if isinstance(node, list):
        for value in node:
            check_catalog_types(value)
    elif isinstance(node, dict):
        assert node.get('@type') not in ('Product', 'Offer', 'AggregateOffer')
        for value in node.values():
            check_catalog_types(value)


# Include any additional JSON-LD blocks or inline microdata introduced by templates.
for payload in home.xpath('//script[@type="application/ld+json"]/text()'):
    check_catalog_types(json.loads(payload))
for types in home.xpath('//@itemtype | //@typeof'):
    for kind in types.split():
        assert kind.rsplit('/', 1)[-1].split(':')[-1] not in ('Product', 'Offer', 'AggregateOffer')

from collections import Counter
records = [json.loads(line) for line in (site/'knowledge.jsonl').read_text().splitlines()]
assert len(records) == len({row['id'] for row in records})
assert Counter(row['type'] for row in records) == dict(
    product=len(items), flowers=50, meanings=50, greetings=200,
    gift=50, faq=500, occasion=100, district=8)
assert [row['data'] for row in records if row['type']=='product'] == items
for kind in ('meanings','greetings'):
    source = json.loads((api/(kind+'.json')).read_text())
    assert source == [row['data'] for row in records if row['type']==kind]
    doc = html.fromstring((site/(kind+'.html')).read_text())
    assert doc.xpath('//main//article/@id') == [row['id'] for row in source]
calc = html.fromstring((site/'calculator.html').read_text())
assert [(int(el.get('data-cost')),el.get('data-mode')) for el in calc.xpath('//input[@data-cost]')] == [
    (item['price'],item['price_type']) for item in items
    if item['unit'] in ('стебель','шапочка') and not item['quote_required']]
assert Path('AGENTS.md').read_bytes() == (site/'AGENTS.md').read_bytes()
spec = json.loads((site/'openapi.json').read_text())
assert spec['servers'][0]['url']+'/' == BASE
for path, methods in spec['paths'].items():
    assert set(methods)=={'get'}
    key = items[0]['id'] if '/items/' in path else flowers[0]['id']
    assert (site/path.lstrip('/').replace('{id}',key)).is_file()
print(len(records),'records,',len(spec['paths']),'read-only endpoints')
gifts_schema = spec['paths']['/api/v1/gifts.json']['get']['responses']['200']['content']['application/json']['schema']
for scenario in json.loads((api/'gifts.json').read_text())['scenarios']:
    if scenario['subtotal_rub'] is None:
        assert gifts_schema['properties']['scenarios']['items']['properties']['subtotal_rub']['nullable']

for path in site.glob('*.html'):
    doc = html.fromstring(path.read_text())
    for target in ('builder','care','seasons'):
        assert target+'.html' in doc.xpath('//header//a/@href')
    links = doc.xpath('//a[starts-with(@href,"https://cvetyvpotoke.ru/")]/@href')
    assert links
    for link in links:
        tags = parse_qs(urlsplit(link).query)
        assert tags['utm_content'] == [path.stem.lower()]
        assert tags['utm_source'] == ['github'] and tags['utm_campaign'] == ['cvety_guide']
    assert 'utm_' not in doc.xpath('string(//link[@rel="canonical"]/@href)')
care = html.fromstring((site/'care.html').read_text())
assert set(care.xpath('//article/@id')) == {x['id'] for x in flowers}
seasons = html.fromstring((site/'seasons.html').read_text())
assert len(seasons.xpath('//section')) == 12
assert {f"care.html#{x['id']}" for x in flowers} <= set(seasons.xpath('//main//a/@href'))
builder = html.fromstring((site/'builder.html').read_text())
stems = {item['id']: item for item in items if not item['quote_required']
         and item['unit'] in ('стебель','шапочка')}
for button in builder.xpath('//button[@data-recipe]'):
    recipe = json.loads(button.get('data-recipe'))
    assert set(recipe) <= set(stems)
    total = sum(stems[k]['price'] * qty for k,qty in recipe.items())
    label = button.getparent().xpath('string(./strong)')
    assert str(total)+'₽' == ''.join(label.removeprefix('от ').split())
    assert label.startswith('от ') == any(stems[k]['price_type']=='from' for k in recipe)
if {'ohara','candlelight','hydrangea','sarah','coral'} <= set(stems):
    assert len(builder.xpath('//button[@data-recipe]')) == 3
    assert len(calc.xpath('//section[@class="rose-budget"]//tbody/tr')) == 4
assert builder.xpath('//input/@data-cost') == calc.xpath('//input/@data-cost')
assert builder.xpath('//input/@data-mode') == calc.xpath('//input/@data-mode')

index = ET.parse(site/'sitemap-index.xml').getroot()
assert index.tag == ns+'sitemapindex'
assert [x.findtext(ns+'loc') for x in index.findall(ns+'sitemap')] == [
    BASE+'sitemap.xml', BASE+'sitemap-images.xml']

# Keep rich previews consistent with each public page after catalog refreshes.
titles, descriptions = set(), set()
for path in site.glob('*.html'):
    tree = html.fromstring(path.read_text())
    def single(xpath):
        values = tree.xpath(xpath)
        assert len(values) == 1 and values[0].strip(), (path, xpath)
        return values[0]
    title = single('//head/title/text()')
    description = single('//head/meta[@name="description"]/@content')
    assert title not in titles and 15 <= len(title) <= 60, path
    assert description not in descriptions and 90 <= len(description) <= 160, path
    titles.add(title)
    descriptions.add(description)
    tags = {k: single(f'//head/meta[@property="og:{k}"]/@content') for k in
            ('title','description','image','image:alt','url','site_name','type','locale')}
    assert tags['title'] == title and tags['description'] == description
    assert tags['url'] == single('//head/link[@rel="canonical"]/@href')
    assert tags['image'].startswith(BASE+'photos/') and (site/tags['image'][len(BASE):]).is_file()
print(len(titles), 'unique titles, descriptions and Open Graph sets verified')
