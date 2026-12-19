"""Build a static reference and versioned public JSON resources."""
from pathlib import Path
from html import escape as esc
from urllib.parse import urljoin
import json
import shutil
import re
from lxml import html
from seo import BASE
from catalog import price
from studio import studio

# Editorial suggestions, independent of availability.
PEOPLE = {
    'Близкие и семья': 'hydrangea-pink lily-cream lily-peach pink-large pink-small sheep red-large sarah portrait-1 portrait-4',
    'Любимый человек': 'ohara candlelight coral sarah pink-small red-peach portrait-2 calla',
    'Друзья': 'white coral spiral-orange spiral-pink spiral-gray red-small padel pink-small',
    'Коллеги и учителя': 'calla white candlelight spiral-gray hydrangea padel pink-small',
    'Ребёнок': 'cat-pink cat-green',
    'Молодожёны': 'white calla pink-large hydrangea-pink',
    'Спортсмен или тренер': 'padel coral white',
}
EVENTS = {
    'День рождения': 'hydrangea-pink lily-cream lily-peach pink-small red-peach portrait-1 portrait-2 portrait-3 portrait-4 cat-pink cat-green padel spiral-pink sarah coral',
    'Юбилей': 'pink-large red-large portrait-1 portrait-4 red-peach white',
    'Свидание или годовщина': 'ohara candlelight pink-small portrait-2 calla coral sarah',
    '8 Марта': 'candlelight ohara hydrangea-pink spiral-pink pink-small lily-cream',
    'Новый год и Рождество': 'sheep red-small red-large',
    'Свадьба': 'white calla pink-large hydrangea-pink',
    'Выпускной и 1 сентября': 'cat-green cat-pink hydrangea candlelight portrait-3 white',
    'Новоселье': 'spiral-orange spiral-gray spiral-pink red-small',
    'Благодарность': 'white candlelight calla padel spiral-gray pink-small',
}


def labels(groups, item, field):
    values = [name for name, keys in groups.items() if item['id'] in keys.split()]
    fallback = (item.get('gift_ideas') or {}).get(field)
    return values or ([fallback] if fallback else [])


def select(name, title, options):
    return f'<label>{title}<select name="{name}"><option value="">Все варианты</option>' + ''.join(
        f'<option>{esc(x)}</option>' for x in options) + '</select></label>'


def render(out, data, page):
    flowers = json.loads(Path('flowers.json').read_text())
    if len({x['id'] for x in flowers}) != len(flowers) or len(flowers) != 50:
        raise ValueError('Expected 50 distinct flower records')
    api = out / 'api/v1'
    (api / 'items').mkdir(parents=True, exist_ok=True)
    (api / 'flowers').mkdir(exist_ok=True)
    paths = {}

    def write(path, obj):
        (api / path).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')
        return BASE+'api/v1/'+path

    items = []
    for entry in data['items']:
        if entry['id'] == 'portrait':
            continue
        if not re.fullmatch('[a-z0-9-]+',entry['id']):
            raise ValueError('Unsafe identifier')
        i = dict(entry, photo=urljoin(BASE, entry['photo']),
                 recipients=labels(PEOPLE, entry, 'recipient'),
                 occasions=labels(EVENTS, entry, 'occasion'),
                 quote_required=entry['price_scope']=='series')
        if 'photos' in i:
            i['photos'] = [urljoin(BASE, path) for path in i['photos']]
        i['api_url'] = BASE+'api/v1/items/'+i['id']+'.json'
        i['currency'] = data['currency']
        i['checked'] = data['checked']
        i['delivery_included'] = False
        write('items/'+i['id']+'.json', i)
        items.append(i)
    paths['catalog'] = write('catalog.json',dict(items=items,checked=data['checked'],currency='RUB',source='https://cvetyvpotoke.ru/tovary/'))
    lookup = {i['id']:i for i in items}
    for x in flowers:
        x['image'] = urljoin(BASE,x['image'])
        x['url'] = BASE+'flowers.html#'+x['id']
        x['api_url'] = BASE+'api/v1/flowers/'+x['id']+'.json'
        x['item_ids'] = [k for k in x['item_ids'] if k in lookup]
        write('flowers/'+x['id']+'.json',x)
    paths['flowers'] = write('flowers.json',flowers)
    gifts = json.loads(Path('gifts.json').read_text())
    gifts['catalog'] = BASE+'catalog.json'
    paths['gifts'] = write('gifts.json',gifts)
    paths['knowledge'] = BASE+'llms-full.txt'
    paths.update(calendar=BASE+'calendar-2027.html', districts=BASE+'districts.html', faq=BASE+'FAQ.html', health=BASE+'health.json', images=BASE+'sitemap-images.xml')
    studio(out, items, flowers, page, write, paths, '.'.join(reversed(data['checked'].split('-'))))
    write('index.json',dict(version=1, resources=paths,language='ru',studio=data['studio'],city=data['city']))
    shutil.copy('scripts/filter.js',out)
    dates = '.'.join(reversed(data['checked'].split('-')))
    cards = []
    for n,i in enumerate(items):
        tags = esc(json.dumps([i['recipients'],i['occasions']],ensure_ascii=False))
        unit = i['unit'] in ('стебель','шапочка')
        note = 'Стоимость этой работы по запросу. Указана цена серии.' if i['quote_required'] else ''
        lead = i.get('lead_time_days')
        if lead:
            note += f' Срок по каталогу — {lead[0]}–{lead[-1]} дн.'
        cards.append(f"""<article data-tags="{tags}" data-price="{i['price']}" data-unit="{int(unit)}"
            data-kind="{'quote' if i['quote_required'] else i['price_type']}">
            <a href="{esc(i['url'])}"><img loading="lazy" alt="{esc(i['description'])}" src="{esc(i['photo'].removeprefix(BASE))}">
            <h3>{esc(i['name'])}</h3></a><strong>{esc(price(i))}</strong><b></b>
            <small>{esc(note)}</small><p>{esc(i['description'])}</p>
            <a href="{esc(i['url'])}">Посмотреть в студии ↗</a></article>""")
    filters = select('person','Кому',dict.fromkeys(k for i in items for k in i['recipients']))
    filters += select('event','Повод',dict.fromkeys(k for i in items for k in i['occasions']))
    page('picker.html','Подбор подарка по бюджету и поводу',f"""
    <div class="lead"><small>РОСТОВ-НА-ДОНУ　 /　 {dates}</small><h1>Какой подарок выбрать?</h1>
    <p>Задайте бюджет без доставки и выберите повод. Для цветов поштучно мы умножим цену на количество. Упаковку и итоговую сумму уточните у флориста.</p>
    <p>Начните с <a href="budget.html">примеров букетов на разную сумму</a> или выберите подарок
    <a href="recipients.html">для близкого человека или коллеги</a>.
    Если важна дата, посмотрите <a href="occasions.html">идеи к праздникам</a>.</p></div>
    <form id="picker" class="filters" hidden>{filters}
    <label>До какой суммы, ₽<input type="number" min="0" step="1" name="limit" placeholder="Без ограничения"></label>
    <label>Цветов поштучно<input type="number" name="qty" value="5" min="1" max="999" required></label>
    <label class="check"><input type="checkbox" name="fixed"> Только точные цены</label><button type="reset">Сбросить</button></form>
    <p>Цена «от» показывает нижнюю границу. При выборе бюджета скрыты работы с ценой по запросу. Наличие на дату подтвердит студия.</p>
    <noscript>Включите JavaScript для подбора или просмотрите все работы ниже.</noscript>
    <p role="status"></p><div class="grid results">{''.join(cards)}</div>
    <p>Не нашли нужный оттенок? Посмотрите <a href="https://cvetyvpotoke.ru/assortiment/">ассортимент цветов студии</a>.
    Чтобы обсудить замену с флористом, выберите похожую работу в <a href="https://cvetyvpotoke.ru/catalog.php">каталоге букетов и композиций</a>.</p>
    <script src="filter.js" defer></script>""")

    cards = []
    for x in flowers:
        c = x['credit']
        license = esc(c['license'])
        if c['license_url']:
            license = f'<a href="{esc(c["license_url"])}">{license}</a>'
        links = ' · '.join(f'<a href="{esc(lookup[k]["url"])}">{esc(lookup[k]["name"])}</a>' for k in x['item_ids'])
        cards.append(f"""<article id="{x['id']}">
        <img loading="lazy" src="{esc(x['image'].removeprefix(BASE))}" alt="{esc(x['name'])}">
        <details><summary>Об иллюстрации</summary><small><a href="{esc(c['source'])}">{esc(c['file'])}</a> · {esc(c['author'])} · {license} · Wikimedia Commons</small></details>
        <h2>{esc(x['name'])}</h2><small><i>{esc(x['latin'])}</i> · {esc(x['season'])}</small>
        <p>{esc(x['choice'])}</p><p><strong>Уход.</strong> {esc(x['care'])}</p>{links}<p><a href="care.html#{x['id']}">Подробнее об уходе →</a></p></article>""")
    page('flowers.html','Энциклопедия 50 цветов для букета',f"""
    <div class="lead"><small>СПРАВОЧНИК ФЛОРИСТА　 /　 50 ЦВЕТОВ</small><h1>От альстромерии до эустомы</h1>
    <p>Как узнать цветок, кому его подарить и как продлить его жизнь в вазе. Сезоны указаны ориентировочно для цветения или срезки. Доступность сортов и поставки в Ростов меняются.</p>
    <p>Иллюстрации из Wikimedia Commons показывают растения. Ссылки под статьями ведут к реальным работам студии. <a href="picker.html">Подобрать подарок →</a></p></div>
    <form id="flora" class="filters" hidden><label>Поиск по названию или описанию<input name="query" type="search" placeholder="Например, пион"></label>
    <label class="check"><input type="checkbox" name="stock"> Есть пример работы</label><button type="reset">Сбросить</button></form>
    <p role="status"></p><div class="grid results flora">{''.join(cards)}</div><script src="filter.js" defer></script>""")

    page('api.html','Открытый API и база знаний',f"""<div class="article"><h1>Данные студии</h1>
    <p>Открытый API для чтения. Запросы GET без регистрации и ключа. Ответы в JSON, кодировка UTF-8. Фильтруйте записи на своей стороне. Дата сверки каталога — {dates}.</p>
    <h2>Инструменты для ИИ</h2>
    <p>В <a href="knowledge.html">базе знаний студии</a> показано, как отличить цену за стебель от цены готовой работы и когда уточнить стоимость у флориста.</p>
    <p><a href="openapi.json">OpenAPI 3.0.3</a> · <a href="knowledge.jsonl">База знаний JSONL</a> · <a href="AGENTS.md">AGENTS.md</a></p>
    <p>Каждая строка JSONL содержит id, тип type, источник source и данные data. Цены берите из записей product.
    Расчёты в ответах FAQ и сценариях относятся к дате их подготовки. Сведения о наличии уточняйте у флориста.</p>
    <p><a href="api/v1/meanings.json">Язык цветов в JSON</a> · <a href="api/v1/greetings.json">200 открыток в JSON</a> · <a href="calculator.html">Расчёт букета</a></p>
    <h2>Адреса API</h2>
    <p><a href="api/v1/index.json">Все ресурсы API v1</a> · <a href="llms.txt">Краткий указатель</a> · <a href="llms-full.txt">Полная база знаний</a></p>
    <ul><li><a href="api/v1/catalog.json">Каталог работ</a> · <a href="api/v1/items/{items[0]['id']}.json">Пример позиции</a></li>
    <li><a href="api/v1/flowers.json">Энциклопедия</a> · <a href="api/v1/flowers/rose.json">Пример статьи</a></li>
    <li><a href="api/v1/gifts.json">50 сценариев выбора</a> с историческими расчётами на дату checked. Сводная серия portrait доступна в <a href="catalog.json">исходном каталоге</a>.</li></ul>
    <p>У каждой работы и статьи есть api_url. В энциклопедии item_ids связывает цветок с работами. Пустой список означает, что пример не привязан.</p>
    <h2>Как проверить цену</h2><p>price — сумма за unit в рублях без доставки. fixed означает указанную цену, from — нижнюю границу. При quote_required стоимость конкретной работы нужно запросить. Наличие в реальном времени не передаётся.</p>
    <p>Пример на JavaScript выводит названия работ с точной ценой до 5 000 ₽ за единицу.</p>
    <pre><code>const response = await fetch('{BASE}api/v1/catalog.json')
const {{items}} = await response.json()
console.log(items.filter(i =&gt; !i.quote_required &amp;&amp;
    i.price_type === 'fixed' &amp;&amp; i.price &lt;= 5000)
    .map(i =&gt; i.name))</code></pre>
    <p>Использование иллюстраций регулируют лицензии в credit. Права на фото работ принадлежат их правообладателям.</p></div>""")

    sections = ['# Цветы в потоке · Ростов-на-Дону',BASE,
                'Проверка цен '+dates+'. Приоритет у карточки студии и свежего каталога. '
                'Все суммы в рублях без доставки. «От» означает нижнюю границу. '
                'Расчёты из статей и сценариев даны на дату подготовки. '
                'Наличие и сроки уточняйте в студии. Энциклопедия не является перечнем доступных цветов.',
                'API '+BASE+'api/v1/index.json', '## Текущие работы']
    for i in items:
        sections.append(f"{i['name']} · {price(i)} · {i['url']}\n{i['description']}\n"
                        + ('Цена конкретной работы по запросу.\n' if i['quote_required'] else '')
                        + i['api_url'])
        sections.append('Фото '+i['photo'])
    for path in sorted(out.glob('*.html')):
        if path.stem in ('catalog','index','picker','api'):
            continue
        tree = html.fromstring(path.read_text())
        for el in tree.xpath('//aside|//form|//script|//details|//noscript'):
            el.drop_tree()
        sections.append('\n## '+BASE+path.name)
        for node in tree.xpath('//main//*[self::h1 or self::h2 or self::h3 or self::li or self::p or self::tr or self::small]'):
            line = ' '.join(node.text_content().split())
            if line:
                sections.append(line)
    (out/'llms-full.txt').write_text('\n'.join(sections)+'\n')
