"""Render the public handbook with project-relative links."""
import json
import re
import shutil
from html import escape
from pathlib import Path
from urllib.parse import urljoin, urldefrag
from xml.etree import ElementTree as ET

import markdown
from seo import generate, update_sitemap_dates, BASE
from guide import render
from markdown.extensions import toc
from lxml import html
from catalog import price
from editions import editions
from studio import export
from garden import garden, track

out = Path('_site')
out.mkdir(exist_ok=True)
shutil.copytree('photos', out / 'photos', dirs_exist_ok=True)
for path in ('llms.txt', 'catalog.json', 'gifts.json', 'scripts/style.css'):
    shutil.copy(path, out)

data = json.loads(Path('catalog.json').read_text())
date = '.'.join(reversed(data['checked'].split('-')))


metadata = {}
for line in Path('scripts/metadata.txt').read_text().splitlines():
    slug, photo_id, title, description = line.split('|')
    if slug in metadata:
        raise ValueError(f'Duplicate metadata for {slug}')
    metadata[slug] = (photo_id, title, description)
products = {item['id']: item for item in data['items']}


def page(filename, original_title, body):
    key = Path(filename).stem
    photo_id, title, description = metadata[key]
    photo = products.get(photo_id) or next(iter(products.values()))
    properties = {
        'title': title, 'description': description, 'site_name': data['studio'],
        'type': 'website', 'locale': 'ru_RU',
        'url': BASE if key == 'index' else BASE + filename,
        'image': BASE + photo['photo'], 'image:alt': photo['description'],
    }
    og = '\n'.join(f'<meta property="og:{k}" content="{escape(v)}">'
                   for k, v in properties.items())
    (out / filename).write_text(f"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description)}">
{og}
<link rel="stylesheet" href="style.css"><link rel="stylesheet" href="studio.css"></head>
<body><header><a class="logo" href="index.html">✳ Цветы в потоке</a>
<nav><a href="index.html">Каталог</a><a href="builder.html">Конструктор</a><a href="care.html">Уход</a><a href="seasons.html">Сезоны</a><a href="calculator.html">Калькулятор</a><a href="meanings.html">Язык цветов</a><a href="greetings.html">Открытки</a><a href="picker.html">Подбор подарка</a><a href="flowers.html">Энциклопедия</a><a href="api.html">API</a><a href="gifts.html">50 идей</a>
<a href="delivery.html">Доставка</a><a href="districts.html">Районы</a><a href="calendar-2027.html">Календарь 2027</a><a href="FAQ.html">FAQ · 500</a>
<a href="README.html">Справочник</a></nav></header>
<main>{body}</main>
<footer><a href="https://den301454700sss-stack.github.io/cvety-v-potoke/health.json">Состояние каталога</a> · Ростов-на-Дону · <a href="https://cvetyvpotoke.ru/">Сайт студии</a> ·
<a href="catalog.json">Каталог в JSON</a> · <a href="knowledge.html">База знаний</a></footer></body></html>""")


shutil.copy('scripts/search.js', out)
for doc in Path('.').glob('*.md'):
    if doc.name == 'AGENTS.md':
        continue
    text = doc.read_text()
    content = markdown.markdown(text, extensions=['extra', 'toc'], extension_configs={'toc': {'slugify': markdown.extensions.toc.slugify_unicode}})
    content = re.sub(r'href="([\w-]+)\.md(?=["#])', r'href="\1.html', content)
    if doc.stem == 'FAQ':
        content += '<script defer src="search.js"></script>'
    if doc.stem == 'knowledge':
        content += '<p><a href="api.html">Как получить цены и описания через открытый API</a></p>'
    if doc.stem == 'occasions':
        content += '<p>К заказу можно подобрать <a href="greetings.html">поздравление для открытки</a>. Добавьте одну личную деталь, например, за что вы благодарны получателю.</p>'
    banner = '' if doc.stem == 'catalog' else (
        f'<aside>В статьях приведены примеры расчётов. <a href="index.html">Цены каталога на {date}</a></aside>')
    page(doc.stem + '.html', text.splitlines()[0].lstrip('# '),
         '<div class="article">' + banner + content + '</div>')

groups = {}
for item in data['items']:
    if item['id'] == 'portrait':
        continue
    name, link, img = (escape(item[k]) for k in ('name', 'url', 'photo'))
    note = 'Ориентир для серии. Стоимость этой работы уточните.' if item['id'] == 'cat-green' else ''
    groups.setdefault(item['category'], []).append(f"""
    <article><a href="{link}"><img loading="lazy" src="{img}" alt="{escape(item['description'])}">
    <h3>{name}</h3></a><strong>{price(item)}</strong><small>{note}</small></article>""")

menu, sections = [], []
for n, (cat, cards) in enumerate(groups.items()):
    menu.append(f'<a href="#c{n}">{escape(cat)}</a>')
    sections.append(f'<section id="c{n}"><h2>{escape(cat)}</h2><div class="grid">{"".join(cards)}</div></section>')
page('index.html', 'Каталог цветов и подарков в Ростове-на-Дону', f"""
<div class="intro"><div><small>РОСТОВ-НА-ДОНУ　 /　 {date}</small>
<h1>Цветы и подарки</h1>
<p>Сравните букеты, выберите цветы поштучно или найдите композицию для особого случая.</p>
<a href="picker.html">Подобрать подарок по случаю →</a><p><a href="builder.html">Собрать свой букет →</a></p></div>
<img alt="Розовые гортензии в букете" src="photos/7061.jpg"></div>
<nav class="menu" aria-label="Разделы каталога"><a href="#gift-guide">Как выбрать подарок</a>{''.join(menu)}</nav>
<p>Цены сверены {date}. Доставка рассчитывается отдельно. Наличие и состав уточняйте в студии.</p>
{''.join(sections)}
<section id="gift-guide" aria-labelledby="gift-heading">
<h2 id="gift-heading">Как выбрать подарок</h2>
<div class="grid">
<div><h3>С чего начать</h3><ul>
<li><a href="catalog.html">Каталог с фотографиями и ценами</a></li>
<li><a href="budget.html">Букеты по бюджету от 3 до 15 тысяч рублей</a></li>
<li><a href="roses.html">Монобукеты из роз</a></li>
</ul></div>
<div><h3>Кому и когда дарить</h3><ul>
<li><a href="recipients.html">Цветы для близких и коллег</a></li>
<li><a href="occasions.html">Букеты к разным праздникам</a></li>
<li><a href="children.html">Детские композиции в кашпо-котиках</a></li>
</ul></div>
<div><h3>Подарки с характером</h3><ul>
<li><a href="portrait.html">Цветы с 3D-фигуркой по фото</a></li>
<li><a href="kashpo.html">Композиции в авторских кашпо</a></li>
<li><a href="sheep.html">Новогодняя композиция «Овечка»</a></li>
</ul></div>
</div></section>""")

editions(data, page)
render(out, data, page)
export(out)
garden(out, data, page, date)
for path in out.glob('*.html'):
    tree = html.fromstring(path.read_text())
    for url in tree.xpath('//@href | //@src'):
        target = url.split('#')[0]
        if target and ':' not in target and not (out / target).is_file():
            raise ValueError(f'Broken link in {path}: {target}')
print(len(list(out.glob('*.html'))), 'pages built')

generate(out, data)

from review import audit
audit(out, data)

track(out)
update_sitemap_dates(out)

# Every listed page must be reachable from the homepage without JavaScript.
home = html.fromstring((out / 'index.html').read_text())
linked = {
    urldefrag(urljoin(BASE, a.get('href'))).url
    for a in home.xpath('//a[@href]')
    if a.text_content().strip() and 'nofollow' not in a.get('rel', '').lower().split()
}
listed = {loc.text for loc in ET.parse(out / 'sitemap.xml').findall('{*}url/{*}loc')}
missing = listed - linked - {BASE}
if missing:
    raise ValueError(f'Missing homepage links: {sorted(missing)}')
