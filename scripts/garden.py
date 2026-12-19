"""Handbook tools, rendered from the same catalog and botanical records."""
import json
from pathlib import Path
from html import escape as e
import shutil
from catalog import price

MONTHS = 'Январь Февраль Март Апрель Май Июнь Июль Август Сентябрь Октябрь Ноябрь Декабрь'.split()
# Month numbers as digits, with a/b/c for October through December.
WINDOWS = {
    'Весь год':'123456789abc','Конец лета–осень':'89ab','Зима–весна':'c12345',
    'Июнь–август':'678','Июль–октябрь':'789a','Лето':'678','Июль–сентябрь':'789',
    'Лето–осень':'6789ab','Июнь–сентябрь':'6789','Весна–лето':'345678',
    'Весна–начало лета':'3456','Май':'5','Февраль–март':'23','Март–май':'345',
    'Осень':'9ab','Май–июль':'567','Осень–весна':'9abc12345','Апрель–май':'45','Февраль–май':'2345'
}
IDEAS = [
    ('ranunculus-asiaticus','Для зимнего дня рождения соедините ранункулюсы с фрезией. Для похожего силуэта подойдёт пышная роза.'),
    ('acacia-dealbata','К 14 февраля попробуйте солнечную мимозу с белыми тюльпанами. Спросите, нравится ли получателю аромат мимозы.'),
    ('tulip','К 8 Марта соберите тюльпаны двух близких оттенков. Нарциссы лучше подарить отдельным букетом.'),
    ('syringa-vulgaris','Добавьте к сирени несколько веточек левкоя. Для маленькой комнаты выбирайте один ароматный акцент.'),
    ('peony','Для последнего звонка выберите небольшой букет пионов. Если первые поставки задержатся, рассмотрите розы с густыми лепестками.'),
    ('hydrangea-macrophylla','Для свадьбы сочетайте гортензию с розами. Для долгой прогулки запланируйте перерывы, чтобы поставить букет в воду.'),
    ('helianthus-annuus','Для дачного праздника подберите к подсолнуху синие васильки. Для низкого стола укоротите стебли.'),
    ('dahlia','Для летнего юбилея попробуйте георгины с цинниями в одной гамме. Выбирайте уже раскрывшиеся головки.'),
    ('gladiolus','К 1 сентября подойдут гладиолусы. Если букет понесёт первоклассник, рассмотрите компактные хризантемы.'),
    ('chrysanthemum','Для учителя соедините кустовые хризантемы со статицей. Несколько веток статицы можно сохранить сухими.'),
    ('eustoma-grandiflorum','Ко Дню матери подберите нежную эустому с розами. Заранее согласуйте замену эустомы на альстромерию.'),
    ('hippeastrum','Для новогоднего стола поставьте гиппеаструм в тяжёлую вазу. Оставьте место для раскрытия крупных цветков.')
]

# Both the visible examples and the interactive presets use these quantities.
RECIPES = [
    ('Облако', {'hydrangea': 1, 'ohara': 4}, 'Нежно-розовая',
     'Гортензия придаёт объём даже небольшому букету.'),
    ('Персик', {'coral': 3, 'candlelight': 4}, 'Коралловая',
     'Кремовые розы смягчают яркий оттенок коралловых пионов.'),
    ('Румянец', {'sarah': 5, 'ohara': 4}, 'Нежно-розовая',
     'Для плавного перехода оттенков попросите подобрать розы в тон пионам.'),
]


def bouquet_recipes(stems):
    cards = []
    for title, amounts, palette, tip in RECIPES:
        if not amounts.keys() <= stems.keys():
            continue
        cost = sum(stems[k]['price'] * qty for k, qty in amounts.items())
        prefix = 'от ' if any(stems[k]['price_type'] == 'from' for k in amounts) else ''
        total = f'{cost:,}'.replace(',', ' ')
        lines = ''.join(f'<li><a href="#{k}">{e(stems[k]["name"])}</a> × {qty}</li>'
                        for k, qty in amounts.items())
        cards.append(f"""<article><h3>{e(title)} · {sum(amounts.values())} шт.</h3>
        <strong>{prefix}{total} ₽</strong><ul>{lines}</ul><p>{e(tip)}</p>
        <button hidden type="button" data-recipe="{e(json.dumps(amounts))}"
        data-palette="{e(palette)}">Выбрать «{e(title)}»</button></article>""")
    if not cards:
        return ''
    return f"""<div class="recipes"><h2>Готовые сочетания</h2>
    <p>Указана стоимость цветов без оформления и доставки. Для цен «от» показана минимальная сумма.</p>
    <div class="grid">{''.join(cards)}</div></div>"""


def garden(out, data, page, date):
    for f in ('garden.js','garden.css'):
        shutil.copy('scripts/'+f, out)
    flowers = {x['id']: x for x in json.loads(Path('flowers.json').read_text())}
    notes = dict(line.split('|') for line in Path('scripts/care.txt').read_text().splitlines())
    assert notes.keys() == flowers.keys() and len(notes) == 50
    stems = {x['id']:x for x in data['items'] if x['unit'] in ('стебель','шапочка')
             and x['price_scope'] != 'series' and not x.get('quote_required')}
    assets = '<link rel="stylesheet" href="garden.css"><script defer src="garden.js"></script>'
    cards = []
    for key, f in flowers.items():
        cards.append(f"""<article id="{key}"><small>{e(f['latin'])}</small><h2>{e(f['name'])}</h2>
        <p>{e(f['care'])}</p><p>{e(notes[key])}</p>
        <a href="flowers.html#{key}">Фотография и сезон →</a></article>""")
    page('care.html','Как ухаживать за букетом в вазе — 50 видов цветов',assets+f"""
    <div class="lead"><small>ДОМА　 /　 50 ЦВЕТОВ</small><h1>Уход за срезанными цветами</h1>
    <p>Вымойте вазу, уберите листья ниже воды и проверьте рекомендации для своего цветка перед подрезкой.
    Ежедневно проверяйте воду и меняйте её при помутнении. Берегите букет от батарей и созревающих фруктов.</p>
    <a href="#rose">Роза</a> · <a href="#hydrangea-macrophylla">Гортензия</a> · <a href="#lilium">Лилии и кошки</a> · <a href="#narcissus-pseudonarcissus">Нарциссы в смешанном букете</a></div>
    <div class="filters"><label>Поиск по цветку или проблеме<input type="search" id="find" placeholder="Например, поникла"></label>
    <span role="status" id="matches"></span></div><div class="grid results care">{''.join(cards)}</div>
    <p><a href="seasons.html">Какие цветы выбрать в этом месяце?</a></p>""")

    def flower_link(key):
        return f'<a href="care.html#{key}">{e(flowers[key]["name"])}</a>'

    months, tabs = [], []
    for n, (title,(key,tip)) in enumerate(zip(MONTHS,IDEAS),1):
        choices = [k for k,f in flowers.items() if format(n,'x') in WINDOWS[f['season']]]
        assert key in choices
        tabs.append(f'<a href="#m{n}">{title}</a>')
        amounts = [f'<a href="builder.html#{i}">{e(stems[i]["name"])} · {e(price(stems[i]))}</a>'
                   for k in choices for i in flowers[k]['item_ids'] if i in stems]
        months.append(f"""<section class="month" id="m{n}"><div>
        <a href="flowers.html#{key}"><img loading="lazy" src="{e(flowers[key]['image'])}" alt="{e(flowers[key]['name'])}"></a>
        <small>{flower_link(key)} · <a href="flowers.html#{key}">Автор фото и лицензия</a></small></div>
        <div><h2>{title}</h2><p>{tip}</p><details><summary>Все цветы месяца и уход ({len(choices)})</summary>
        <p>{' · '.join(map(flower_link,choices))}</p></details>
        <p><strong>Из каталога на дату сверки</strong></p>{'<br>'.join(amounts)}</div></section>""")
    page('seasons.html','Сезонный календарь цветов по месяцам',assets+f"""
    <div class="lead"><small>РОСТОВ-НА-ДОНУ　 /　 {date}</small><h1>Цветы по месяцам</h1>
    <p>Выберите месяц, чтобы найти идею для букета. Сроки цветения и срезки ориентировочные.
    Поставки в Ростов зависят от сорта и погоды. Цены указаны на дату сверки, без доставки.
    Наличие и цену к празднику подтвердит флорист.</p><a href="calendar-2027.html">Календарь праздников 2027 →</a></div>
    <nav class="menu">{''.join(tabs)}</nav>{''.join(months)}""")

    rows = []
    for key,x in stems.items():
        name = e(x['name'])
        rows.append(f"""<div class="stem" id="{key}">
        <img src="{e(x['photo'])}" alt="{e(x['description'])}">
        <div><a href="{e(x['url'])}">{name}</a><small>{e(price(x))}</small></div>
        <input aria-label="{name}, количество" type="number" min="0" max="999" step="1" value="0"
        data-name="{name}" data-cost="{x['price']}" data-mode="{x['price_type']}" inputmode="numeric"></div>""")
    page('builder.html','Конструктор букета в Ростове-на-Дону',assets+f"""
    <div class="lead"><small>РОСТОВ-НА-ДОНУ　 /　 {date}</small><h1>Конструктор букета</h1>
    <p>Выберите сочетание или <a href="#composition">укажите состав вручную</a>.
    Палитру и количество цветов можно менять. Наличие, оттенки и итоговую стоимость согласуйте с флористом.</p>
    <a href="seasons.html">Что сейчас в сезоне?</a> · <a href="meanings.html">Язык цветов</a></div>
    <noscript>Включите JavaScript для расчёта и подготовки сообщения.</noscript>
    <div class="workshop">{bouquet_recipes(stems)}
    <div><h2 id="composition" tabindex="-1">Состав букета</h2>{''.join(rows)}</div>
    <div class="estimate"><h2>Ваш букет</h2>
    <label>Палитра<select id="tone"><option>На выбор флориста</option><option>Кремовая</option><option>Нежно-розовая</option><option>Коралловая</option><option>Контрастная</option></select></label>
    <div id="preview"></div><output aria-live="polite" id="sum"></output>
    <small>Только цветы. Упаковка и доставка отдельно.</small>
    <p id="advice"></p><label for="request">Сообщение флористу</label>
    <textarea readonly id="request" rows="6"></textarea>
    <button id="copy">Скопировать</button> <button id="clear">Сбросить</button>
    <small role="status" id="status"></small><p><a href="https://t.me/cvetyvpotoke">Написать флористу ↗</a></p>
    <a href="https://cvetyvpotoke.ru/">Заказать на сайте студии ↗</a>
    <small>Вставьте текст самостоятельно. Заказ автоматически не отправляется.</small></div></div>
    <nav class="menu"><a href="calculator.html">Учесть упаковку и доставку</a><a href="budget.html">Сравнить с готовыми букетами</a><a href="greetings.html">Выбрать открытку</a><a href="care.html">Уход за букетом</a></nav>""")


def track(out):
    """Mark only outbound anchor destinations, after auditing the canonical links."""
    import re
    from html import unescape
    from urllib.parse import urlsplit, urlencode
    for path in out.glob('*.html'):
        def tag(match):
            url = urlsplit(unescape(match[1]))
            params = urlencode(dict(utm_source='github',utm_medium='referral',
                                    utm_campaign='cvety_guide',utm_content=path.stem.lower()))
            query = '&'.join(filter(None,[url.query,params]))
            return 'href="' + e(url._replace(query=query).geturl()) + '"'
        path.write_text(re.sub(r'href="(https://cvetyvpotoke\.ru/[^"]*)"', tag, path.read_text()))
