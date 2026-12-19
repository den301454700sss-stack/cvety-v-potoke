"""Read only public card data. Do not copy markup or execute site scripts."""
from datetime import date, datetime
from html import escape
import json
import os
from pathlib import Path
import re
from urllib.parse import urljoin
import sys
from copy import deepcopy
from fetch_catalog import fetch, LIMIT, SOURCE, TransientError
from zoneinfo import ZoneInfo

from lxml import html

CAT = Path('catalog.json')
MOSCOW = ZoneInfo('Europe/Moscow')
MAX_AGE_DAYS = 2


def check_age(data):
    checked = date.fromisoformat(data['checked'])
    age = (datetime.now(MOSCOW).date() - checked).days
    if not 0 <= age <= MAX_AGE_DAYS:
        raise ValueError(f'Catalog date {checked} outside the allowed {MAX_AGE_DAYS}-day window')
    return age


def safe(path):
    url = urljoin(SOURCE, path)
    if not re.fullmatch(r'https://cvetyvpotoke\.ru/[\w./?=#%&+-]+', url):
        raise ValueError('Unexpected URL')
    return url


def clean(value):
    value = ' '.join(value.split())
    if not value or len(value) > 170 or re.search(r'[<>|\\\[\]*\x00-\x1f]', value):
        raise ValueError('Unexpected label')
    return value


def update(data, raw):
    if len(raw) > 3_000_000 or '</html>' not in raw.lower():
        raise ValueError('Incomplete response')
    items = data['items']
    lookup = {i['url']: i for i in items if i['id'] != 'portrait'}
    required = set(lookup)
    ids, seen = set(), set()
    for a in html.fromstring(raw).xpath('//article[@data-item-id]'):
        key = a.get('data-item-id')
        link = safe(a.xpath('.//a/@href')[0])
        if key in ids or link in seen or not re.fullmatch('[a-z0-9-]{2,100}', key):
            raise ValueError('Invalid or duplicate card')
        seen.add(link)
        ids.add(key)
        price = clean(a.xpath('.//p[@class="card-price"]')[0].text_content())
        m = re.fullmatch(r'(от )?([1-9]\d{0,2}(?: \d{3})*|[1-9]\d*) ₽(?: / (шт\.|шапочка))?', price)
        if not m:
            raise ValueError('Unknown price format')
        amount = int(m[2].replace(' ', ''))
        if amount > 1000000:
            raise ValueError('Check price')
        name = clean(a.xpath('.//a[@class="card-image"]/@aria-label')[0])
        photo = safe(a.xpath('.//img/@src')[0])
        category = clean(a.xpath('.//p[@class="card-category"]')[0].text_content())
        item = lookup.get(link)
        if not item:
            if any(i['id'] == key for i in items):
                raise ValueError('Changed URL, review mapping')
            item = dict(id=key, url=link, category=category, description=name,
                        scenario_ids=[], price_scope='single_stem' if m[3] else 'one_item')
            items.append(item)
        if item.get('source_id', key) != key:
            raise ValueError('Product ID changed')
        if photo != item.get('source_photo', item.get('photo_source')) and not (
                item['id'] == 'sheep' and 'source_photo' not in item):
            item.update(photo=photo, photo_source=photo)
        unit = {'шт.': 'стебель', 'шапочка': 'шапочка'}.get(m[3])
        if unit is None and item.get('unit') in ('стебель', 'шапочка'):
            raise ValueError('Missing unit')
        item.update(source_id=key, source_photo=photo, name=name, price=amount,
                    price_type='from' if m[1] else 'fixed',
                    unit=unit or item.get('unit', 'позиция'))
    if required - seen:
        raise ValueError('Missing products. Review removals before publishing.')
    series = next(i for i in items if i['id'] == 'portrait')
    for variant in series['variants']:
        child = lookup[variant['url']]
        for field in ('price', 'price_type', 'photo', 'photo_source', 'name'):
            variant[field] = child[field]
    series['price'] = min(v['price'] for v in series['variants'])
    print(len(seen), 'verified products')


def price(i):
    prefix = 'от ' if i['price_type'] == 'from' else ''
    return prefix + f"{i['price']:,}".replace(',', ' ') + ' ₽ / ' + i['unit']


def table(data):
    lines = ['# Цветы и подарки в Ростове-на-Дону', '',
             '[Справочник](README.md) · [Идеи подарков](gifts.md) · [Доставка](delivery.md) · [JSON](catalog.json)', '',
             f"Сверено {data['checked']} с [каталогом студии]({SOURCE}). Доставка отдельно. Уточните дату, состав и наличие у флориста. Для фигурок показаны серия и её отдельные варианты.", '']
    for cat in dict.fromkeys(i['category'] for i in data['items']):
        lines.extend(['## ' + cat, '', '| Фото | Работа | Цена | Идеи |', '|---|---|---|---|'])
        for i in data['items']:
            if i['category'] != cat:
                continue
            url, name = i['url'], escape(i['name'])
            links = ', '.join(f'[№ {n}](gifts.md#gift-{n})' for n in i['scenario_ids'])
            note = ' Цена конкретной работы по запросу.' if i['id'] == 'cat-green' else ''
            desc = '' if i['description'] == i['name'] else '<br>' + escape(i['description'])
            lines.append(f'| [<img width="155" src="{i["photo"]}" alt="{name}">]({url}) | [{name}]({url}){desc} | {price(i)}{note} | {links} |')
        lines.append('')
    return '\n'.join(lines)


def verified(data, raw):
    if len(raw) > LIMIT:
        raise ValueError('Response too large')
    candidate = deepcopy(data)
    update(candidate, raw.decode('utf-8'))
    return candidate


def refresh(data, sources):
    valid = []
    for path in sources:
        try:
            candidate = verified(data, path.read_bytes())
        except (ValueError, IndexError, OSError) as error:
            print(f'Rejected {path.name} ({type(error).__name__})')
            continue
        print(f'Validated {path.name}')
        valid.append(candidate)
    if valid:
        if any(x != valid[0] for x in valid[1:]):
            raise ValueError('Catalog responses disagree. Check studio site before publishing.')
        return valid[0]
    print('Fetching directly on the build runner')
    return verified(data, fetch())


def update_files(paths):
    """Return whether there is a verified catalog to publish in this run."""
    saved = json.loads(CAT.read_text())
    markdown = CAT.with_suffix('.md')
    try:
        data = refresh(saved, paths)
    except TransientError:
        # A supplied response that failed validation must still be investigated.
        if paths:
            raise ValueError('No valid catalog in the downloaded responses')
        check_age(saved)
        if not saved['items'] or markdown.read_text() != table(saved):
            raise ValueError('Saved catalog is incomplete or inconsistent')
        message = (f"Не удалось подключиться к каталогу студии. Сохранены цены от "
                   f"{saved['checked']}. Публикация и отправка в IndexNow пропущены.")
        print(f'::warning::{message}')
        if summary := os.getenv('GITHUB_STEP_SUMMARY'):
            with open(summary, 'a', encoding='utf-8') as report:
                print(message, file=report)
        return False
    data['checked'] = datetime.now(MOSCOW).date().isoformat()
    output = table(data)
    CAT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    markdown.write_text(output)
    return True


if __name__ == '__main__':
    paths = sorted(Path(sys.argv[1]).glob('*.html')) if len(sys.argv) > 1 else []
    publish = update_files(paths)
    if target := os.getenv('GITHUB_OUTPUT'):
        with open(target, 'a') as outputs:
            print('publish=' + str(publish).lower(), file=outputs)
