"""Validate generated pages, feeds and incremental notification behavior."""
from pathlib import Path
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
