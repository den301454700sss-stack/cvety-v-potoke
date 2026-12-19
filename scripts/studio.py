"""Reader tools built from the public catalog and editorial files."""
from html import escape as e
from pathlib import Path
from shutil import copy
from lxml import html
import json

from catalog import price
from seo import BASE


def load(name):
    return json.loads(Path(name).read_text())


def rose_examples(stems):
    """Compare the cost of flowers alone with a sample all-in budget."""
    def rub(amount):
        return f'{amount:,} ₽'.replace(',', ' ')

    budget = 5000
    rows = []
    for key in ('ohara', 'candlelight'):
        if key not in stems:
            continue
        rose = stems[key]
        minimum = rose['price_type'] == 'from'
        for count in (9, 11):
            total = count * rose['price']
            balance = budget - total
            if balance < 0:
                remainder = 'Бюджет превышен'
            elif balance == 0:
                remainder = '0 ₽'
            else:
                remainder = ('до ' if minimum else '') + rub(balance)
            rows.append(f"""<tr><th scope="row">{e(rose['name'])} × {count}</th>
            <td>{'от ' if minimum else ''}{rub(total)}</td><td>{remainder}</td></tr>""")
    if not rows:
        return ''
    return f"""<section class="rose-budget">
    <h2>Как распределить {rub(budget)} на букет и доставку</h2>
    <p>Умножьте цену за стебель на количество роз и вычтите сумму из бюджета.
    Сравните, сколько останется, если взять 9 роз вместо 11.</p>
    <table><thead><tr><th scope="col">Сорт и количество</th><th scope="col">Только цветы</th>
    <th scope="col">Остаток на упаковку и доставку</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
    <p>При цене «от» в последнем столбце указан максимальный остаток.
    <a href="districts.html">Уточните стоимость доставки по вашему адресу в Ростове-на-Дону</a>
    и введите её в калькулятор вместе со стоимостью оформления.</p>
    <p><a href="roses.html">Чем отличаются сорта роз</a> ·
    <a href="budget.html">Готовые букеты по бюджету</a></p></section>"""


def studio(out, items, flowers, page, write, paths, dates):
    for name in ('AGENTS.md', 'scripts/studio.js', 'scripts/studio.css'):
        copy(name, out)
    paths.update(openapi=BASE+'openapi.json', agents=BASE+'AGENTS.md', jsonl=BASE+'knowledge.jsonl')
    stems = {row['id']: row for row in items
             if row['unit'] in ('стебель', 'шапочка') and not row['quote_required']}
    stem_rows = []
    for row in stems.values():
        title = e(row['name'])
        stem_rows.append(f"""<div class="stem">
        <img src="{e(row['photo'].removeprefix(BASE))}" alt="{e(row['description'])}">
        <div><a href="{e(row['url'])}">{title}</a><small>{e(price(row))}</small></div>
        <input type="number" aria-label="{title}, количество" data-cost="{row['price']}"
        data-mode="{row['price_type']}" min="0" max="999" step="1" value="0" inputmode="numeric"></div>""")
    if not stem_rows:
        raise ValueError('No single flowers')
    page('calculator.html','Калькулятор стоимости букета', f"""
    <div class="lead"><small>РОСТОВ-НА-ДОНУ　 /　 {dates}</small><h1>Калькулятор стоимости букета</h1>
    <p>Укажите количество каждого цветка. Одна шапочка гортензии считается за один стебель.
    Если хотя бы одна цена указана «от», результат покажет минимальную сумму.</p></div>
    <noscript>Для пересчёта включите JavaScript. Цены за единицу приведены ниже.</noscript>
    <form id="bouquet"><div><h2>Состав букета</h2>{''.join(stem_rows)}</div>
    <div class="estimate"><h2>Ваш расчёт</h2>
    <p id="count">Выберите цветы</p>
    <label>Оформление, ₽<input name="wrap" type="number" min="0" max="1000000" placeholder="Не учтено" inputmode="numeric"></label>
    <label>Доставка, ₽<input name="trip" type="number" min="0" max="1000000" placeholder="Не учтена" inputmode="numeric"></label>
    <label>Ваш бюджет, ₽<input name="limit" type="number" min="0" max="10000000" placeholder="Необязательно" inputmode="numeric"></label>
    <output aria-live="polite">0 ₽</output><p id="balance"></p>
    <small>Пустые поля не входят в сумму. Введите согласованные с флористом расходы. Цены сверены {dates}. Наличие, сочетание цветов и итог уточните в студии.</small>
    <p><button type="reset">Очистить</button> <a href="delivery.html">Условия доставки</a></p>
    <a href="https://t.me/cvetyvpotoke">Обсудить состав с флористом ↗</a></div></form>
    <p><a href="meanings.html">Что означают цветы?</a> · <a href="builder.html">Собрать букет и написать флористу</a> · <a href="greetings.html">Подписать открытку</a></p>
    {rose_examples(stems)}
    <script defer src="studio.js"></script>""")

    groups = {}
    greetings = []
    for line in Path('scripts/greetings.txt').read_text().splitlines():
        if line.startswith('# '):
            topic = line[2:]
            groups[topic] = []
        elif line.strip():
            key = 'card-'+str(len(greetings)+1)
            greetings.append(dict(id=key, topic=topic, text=line, url=BASE+'greetings.html#'+key))
            groups[topic].append(f"""<article class="note" id="{key}"><p>{e(line)}</p>
            <button type="button" hidden>Скопировать</button></article>""")
    if len(groups)!=20 or any(len(g)!=10 for g in groups.values()) or len({g['text'].casefold() for g in greetings})!=200:
        raise ValueError('Expected 20 topics with ten distinct messages each')
    paths['greetings'] = write('greetings.json',greetings)
    options = ''.join(f'<option>{e(t)}</option>' for t in groups)
    body = ''.join(f'<section><h2>{e(t)}</h2><div class="grid">{"".join(g)}</div></section>' for t,g in groups.items())
    page('greetings.html','200 поздравлений для открыток', f"""
    <div class="lead"><small>20 ТЕМ / 200 ТЕКСТОВ</small><h1>Что написать на открытке?</h1>
    <p>Выберите повод или найдите знакомые слова. Добавьте имя и маленькую деталь, которую помните только вы двое.</p>
    <a href="calculator.html">Рассчитать букет →</a></div>
    <form class="filters" id="messages" hidden><label>Тема<select><option value="">Все темы</option>{options}</select></label>
    <label>Поиск<input type="search" placeholder="Мама, выпускной, кофе"></label>
    <button type="reset">Сбросить</button><output aria-live="polite"></output></form>
    <div id="letters">{body}</div><script defer src="studio.js"></script>""")

    library = {x['id']:x for x in flowers}
    meanings, cards = [], []
    for line in Path('scripts/meanings.txt').read_text().splitlines():
        key, label, note = line.split('|')
        x = library[key]
        meanings.append(dict(id=key,name=x['name'],association=label,advice=note,
                             url=BASE+'meanings.html#'+key, flower=x['api_url']))
        c = x['credit']
        license = e(c['license'])
        if c['license_url']:
            license = f'<a href="{e(c["license_url"])}">{license}</a>'
        cards.append(f"""<article id="{key}">
        <img loading="lazy" alt="{e(x['name'])}" src="{e(x['image'].removeprefix(BASE))}">
        <details><summary>Иллюстрация</summary><small><a href="{e(c['source'])}">{e(c['file'])}</a> · {e(c['author'])} · {license} · Wikimedia Commons</small></details>
        <h3>{e(x['name'])}</h3><strong>{e(label)}</strong><p>{e(note)}</p>
        <a href="flowers.html#{key}">Сезон и уход →</a></article>""")
    if len(cards)!=50 or set(library)!={m['id'] for m in meanings}:
        raise ValueError('Each flower needs one meaning')
    paths['meanings'] = write('meanings.json',meanings)
    page('meanings.html','Язык цветов — 50 растений, оттенки и количество',f"""
    <div class="lead"><small>ЭНЦИКЛОПЕДИЯ / 50 РАСТЕНИЙ</small><h1>Язык цветов</h1>
    <p>Хотите сказать «спасибо», признаться в любви или пожелать удачи? Здесь собраны ассоциации флористов.
    У разных семей и культур свои традиции. Любимый цветок получателя часто говорит больше любого символа.</p>
    <a href="greetings.html">Подобрать слова к букету →</a></div>
    <h2>Как подобрать оттенок</h2>
    <div class="grid"><div><h3>Красный и розовый</h3><p>Алый подчёркивает страсть и торжественность.
    Пудрово-розовый подойдёт для нежного признания или благодарности маме.</p></div>
    <div><h3>Белый и кремовый</h3><p>Белый часто выбирают для свадеб и официальных встреч. Кремовый добавляет тепла.
    Уточните отношение семьи к полностью белому букету.</p></div>
    <div><h3>Жёлтый и оранжевый</h3><p>Солнечные оттенки можно подарить в честь успеха. Если получатель связывает жёлтый с разлукой, добавьте открытку с пожеланием радости.</p></div>
    <div><h3>Синий и сиреневый</h3><p>Синий поддержит пожелание спокойствия, сиреневый напомнит о весне. Для выпускного соедините ирисы со светлыми цветами.</p></div>
    <div><h3>Зелёный и бордовый</h3><p>Зелёный ассоциируется с ростом, бордовый придаёт букету торжественный вид. Вместе они подойдут к открытию нового дела.</p></div></div>
    <h2>Сколько цветов подарить</h2><p>В России для поздравлений часто выбирают нечётное число стеблей.
    Один выразительный цветок удобен для прогулки, три или пять — для небольшого знака внимания, семь или девять — для более объёмного букета.
    У кустовой розы считают стебли, даже если бутонов несколько. Чётное число традиционно связано с трауром.</p>
    <p><a href="calculator.html">Сравнить стоимость вариантов →</a></p>
    <form class="filters" id="symbols" hidden><label>Цветок, чувство или повод<input type="search" placeholder="Например, дружба"></label>
    <button type="reset">Сбросить</button><output aria-live="polite"></output></form>
    <div class="grid flora results" id="dictionary">{''.join(cards)}</div><script defer src="studio.js"></script>""")


def export(out):
    api = out/'api/v1'
    records = []

    def add(kind, key, source, data):
        records.append(dict(id=f'{kind}:{key}', type=kind, source=source, data=data))

    for item in load(api/'catalog.json')['items']:
        add('product', item['id'], item['url'], item)
    for resource in ('flowers','meanings','greetings'):
        for item in load(api/(resource+'.json')):
            add(resource, item['id'], item['url'], item)
    gifts = load(api/'gifts.json')
    for g in gifts['scenarios']:
        add('gift',g['id'],BASE+'gifts.html#gift-'+str(g['id']),
            dict(g, checked=gifts['checked'], currency='RUB', delivery_included=False, historical=True))
    faq = html.fromstring((out/'FAQ.html').read_text())
    for n,h in enumerate(faq.xpath('//main//h3'),1):
        add('faq',n,BASE+'FAQ.html#'+h.get('id'),dict(question=h.text_content().split('. ',1)[1],
            answer=h.getnext().text_content(), pricing_note='Исторические примеры. Сверяйте суммы с каталогом.'))
    for line in Path('scripts/dates.txt').read_text().splitlines():
        day,title,key,advice = line.split('|')
        add('occasion',day,BASE+'calendar-2027.html#day'+day,
            dict(date='2027-'+day[:2]+'-'+day[2:],title=title,item_id=key,advice=advice))
    for n,line in enumerate(Path('scripts/districts.txt').read_text().splitlines(),1):
        area, place, *pairs, key = line.split('|')
        add('district',n,BASE+'districts.html#d'+str(n),dict(area=area,place=place,
            delivery='Стоимость и возможность поездки согласуются по адресу.',item_id=key,
            tips=[dict(question=q,answer=a) for q,a in zip(pairs[::2],pairs[1::2])]))
    if len({r['id'] for r in records})!=len(records):
        raise ValueError('Duplicate record')
    (out/'knowledge.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records))
    spec = specification()
    (out/'openapi.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2)+'\n')


def specification():
    string = {'type':'string'}
    number = {'type':'integer'}
    boolean = {'type':'boolean'}
    url = dict(string,format='uri')
    day = dict(string,format='date')

    def obj(**fields):
        return dict(type='object',required=list(fields),properties=fields)

    def array(row):
        return dict(type='array',items=row)

    def ref(name):
        return {'$ref':'#/components/schemas/'+name}

    schemas = {
        'Product':obj(id=string,name=string,price=dict(number,minimum=1),
                      price_type=dict(string,enum=['fixed','from'],description='from — нижняя граница'),
                      quote_required=dict(boolean,description='При true уточните цену конкретной работы'),
                      unit=string,currency=dict(string,enum=['RUB']),delivery_included=boolean,
                      checked=day,url=url,photo=url,api_url=url,category=string,description=string),
        'Flower':obj(id=string,name=string,latin=string,season=string,care=string,choice=string,
                     image=url,credit={'type':'object'},url=url,api_url=url,item_ids=array(string)),
        'Meaning':obj(id=string,name=string,association=string,advice=string,flower=url,url=url),
        'Greeting':obj(id=string,topic=string,text=string,url=url),
        'Record':obj(id=string,type=dict(string,enum=['product','flowers','meanings','greetings','gift','faq','occasion','district']),
                     source=url,data={'type':'object'})
    }
    routes = {}

    def endpoint(path, operation, title, schema, media='application/json'):
        op = dict(operationId=operation,summary=title,responses={'200':dict(
            description=title,content={media:{'schema':schema}})})
        if '{id}' in path:
            op['parameters'] = [{'name':'id','in':'path','required':True,
                                 'schema':dict(string,pattern='^[a-z0-9-]+$')}]
            op['responses']['404'] = {'description':'Запись не найдена'}
        routes[path] = {'get':op}

    endpoint('/api/v1/index.json','listResources','Ресурсы справочника',
             obj(version=number,resources=dict(type='object',additionalProperties=url),language=string,studio=string,city=string))
    endpoint('/api/v1/catalog.json','getCatalog','Каталог с ценами без доставки',
             obj(items=array(ref('Product')),checked=day,currency=string,source=url))
    endpoint('/api/v1/items/{id}.json','getProduct','Работа по идентификатору',ref('Product'))
    endpoint('/api/v1/flowers.json','listFlowers','Энциклопедия растений',array(ref('Flower')))
    endpoint('/api/v1/flowers/{id}.json','getFlower','Описание растения',ref('Flower'))
    endpoint('/api/v1/meanings.json','listMeanings','Ассоциации и советы',array(ref('Meaning')))
    endpoint('/api/v1/greetings.json','listGreetings','Тексты открыток по темам',array(ref('Greeting')))
    endpoint('/api/v1/gifts.json','listGifts','Примеры расчётов на дату checked',
             obj(currency=string,checked=day,delivery_included=boolean,catalog=url,
                 scenarios=array(obj(id=number,title=string,advice=string,item_id=string,quantity=number,subtotal_rub=dict(number,nullable=True,description="При расчёте по запросу сумма отсутствует")))))
    endpoint('/health.json','getHealth','Последняя проверка ссылок',
             obj(checked_at=string,catalog_date=day,pages=number,distinct_images=number,review={'type':'object'}))
    endpoint('/knowledge.jsonl','readKnowledge','UTF-8, по одному объекту Record на строку',
             dict(string,description='JSON Lines. Каждая строка соответствует components/schemas/Record.'),'application/octet-stream')
    endpoint('/llms-full.txt','readHandbook','Полный текст справочника',string,'text/plain')
    return {'openapi':'3.0.3','info':{'title':'Цветы в потоке','version':'1.1.0',
            'description':'Публичные файлы для чтения. Фильтрация на клиенте. Наличие и доставку уточните в студии.'},
            'servers':[{'url':BASE.rstrip('/')}],'paths':routes,'components':{'schemas':schemas}}
