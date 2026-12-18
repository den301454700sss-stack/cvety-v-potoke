"""Editorial dates and district tips with prices from the current catalog."""
from datetime import datetime
from html import escape as e
from pathlib import Path
from catalog import price

MONTHS = 'Январь Февраль Март Апрель Май Июнь Июль Август Сентябрь Октябрь Ноябрь Декабрь'.split()
DAYS = 'пн вт ср чт пт сб вс'.split()


def records(name, count):
    rows = [line.split('|') for line in Path('scripts/'+name+'.txt').read_text().splitlines()]
    if len(rows) != count or len(set(row[0] for row in rows)) != count:
        raise ValueError(name)
    return rows


def editions(data, page):
    items = {i['id']: i for i in data['items']}
    date = '.'.join(reversed(data['checked'].split('-')))

    def example(key):
        i = items[key]
        cost = 'Цена по запросу' if i['price_scope'] == 'series' else price(i)
        return f"""<a href="{e(i['url'])}"><img loading="lazy" src="{e(i['photo'])}" alt="{e(i['description'])}">
        <p>{e(i['name'])} · <strong>{e(cost)}</strong> ↗</p></a>"""

    stamp = f'<p>Цены сверены {date}. Доставка отдельно. Уточните состав, наличие и итог у флориста.</p>'
    contact = """<p><a href="https://t.me/cvetyvpotoke">Написать флористу</a> ·
    <a href="tel:+79508588822">+7 (950) 858-88-22</a> · <a href="FAQ.html">500 вопросов</a></p>"""
    menu, sections = [], []
    events = records('dates', 100)
    if events != sorted(events):
        raise ValueError('Check calendar order')
    for month, label in enumerate(MONTHS, 1):
        menu.append(f'<a href="#m{month}">{label}</a>')
        cards = []
        for day, title, key, advice in events:
            dt = datetime.strptime('2027'+day, '%Y%m%d')
            if dt.month == month:
                cards.append(f"""<article id="day{day}"><small><time datetime="{dt.date()}">{dt:%d.%m.%Y} · {DAYS[dt.weekday()]}</time></small>
                <h3>{e(title)}</h3>{example(key)}<p>{e(advice)}</p></article>""")
        if not cards:
            raise ValueError(label)
        sections.append(f'<section id="m{month}"><h2>{label}</h2><div class="grid results">{"".join(cards)}</div><a href="#months">К месяцам ↑</a></section>')
    page('calendar-2027.html','Календарь праздников и подарков на 2027 год',f"""
    <div class="lead"><small>РОСТОВ-НА-ДОНУ / 2027</small><h1>100 поводов подарить цветы</h1>
    <p>Семейные праздники, профессиональные даты и неофициальные поводы. Это календарь идей, а не график выходных.
    Цены приведены для сравнения и могут измениться к празднику.</p>{stamp}{contact}</div>
    <nav class="menu" id="months">{''.join(menu)}</nav>
    <a href="districts.html">Как договориться о доставке по Ростову</a>{''.join(sections)}""")

    menu, sections = [], []
    for n, (area, place, *pairs, key) in enumerate(records('districts', 8), 1):
        if len(pairs) != 6:
            raise ValueError(area)
        menu.append(f'<a href="#d{n}">{e(area)}</a>')
        tips = ''.join(f'<h3>{e(q)}</h3><p>{e(a)}</p>' for q,a in zip(pairs[::2],pairs[1::2]))
        sections.append(f"""<section id="d{n}"><h2>{e(area)} район</h2><small>{e(place)}</small>
        <div class="route"><div>{tips}<a href="#areas">Выбрать другой район ↑</a></div>
        <article><h3>Идея подарка</h3>{example(key)}<p>Цена без поездки</p></article></div></section>""")
    page('districts.html','Доставка цветов по районам Ростова-на-Дону',f"""
    <div class="lead"><h1>Доставка по Ростову-на-Дону</h1>
    <p>Выберите район и уточните место встречи. Флорист рассчитает поездку по точному адресу до оплаты.
    Примеры ниже не гарантируют доступность маршрута или время прибытия.</p>
    <a href="https://cvetyvpotoke.ru/dostavka-i-vozvrat.html">Условия студии</a> · <a href="delivery.html">Расчёт бюджета и самовывоз</a>{stamp}</div>
    <nav id="areas" class="menu">{''.join(menu)}</nav>
    <h2>Сообщение для флориста</h2>
    <p>«Хочу заказать [ссылка] на [дата, интервал]. Район [название], улица [улица], дом [номер], вход [ориентир].
    Бюджет с доставкой [сумма]. Сколько стоит поездка и когда возможно вручение?»</p>
    <p>Передавайте контакты только в личной переписке. Самовывоз согласуйте на Красноармейской, 105.</p>
    {contact}{''.join(sections)}{contact}""")
