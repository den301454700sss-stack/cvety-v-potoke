"""Notify only for changed pages after successful deployment."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

BASE = 'https://den301454700sss-stack.github.io/cvety-v-potoke/'
STATE = Path('.github/indexnow.json')


def filename(url):
    name = url.removeprefix(BASE) or 'index.html'
    if not url.startswith(BASE) or not re.fullmatch(r'[\w-]+\.html', name):
        raise ValueError('Invalid project URL')
    return name


def snapshot(site):
    urls = [el.text for el in ET.parse(site/'sitemap.xml').findall('{*}url/{*}loc')]
    hashes = {}
    for url in urls:
        body = (site/filename(url)).read_text()
        # Ignore the date of the routine price check. Keep editorial dates.
        body = re.sub(r'(Цены каталога на |Цены сверены |Дата сверки каталога — |РОСТОВ-НА-ДОНУ　 /　 )\d\d\.\d\d\.\d{4}', r'\1', body)
        body = re.sub(r'Сверено \d{4}-\d\d-\d\d с ', 'Сверено с ', body)
        hashes[url] = hashlib.sha256(body.encode()).hexdigest()
    if not hashes or len(hashes) != len(urls):
        raise ValueError('Empty or duplicate URLs')
    return hashes


def changes(old, new):
    return sorted(url for url in set(old) | set(new) if old.get(url) != new.get(url))


def submit(new, key):
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    urls = changes(old, new)
    if not urls:
        print('No changed URLs')
        return
    for url in urls:
        filename(url)
    if not re.fullmatch('[a-f0-9]{32}', key):
        raise ValueError('Invalid key format')
    location = BASE+key+'.txt'
    with urlopen(location,timeout=20) as res:
        if res.url != location or res.read(128).decode().strip() != key:
            raise ValueError('Check public key file')
    body = dict(host=urlsplit(BASE).hostname, key=key, keyLocation=location, urlList=urls)
    req = Request('https://api.indexnow.org/indexnow', json.dumps(body).encode(),
                  {'Content-Type':'application/json; charset=utf-8'})
    with urlopen(req,timeout=30) as res:
        if res.status not in (200,202):
            raise ValueError('Unexpected IndexNow response')
        print(f'IndexNow HTTP {res.status}, submitted {len(urls)} URLs')
    STATE.write_text(json.dumps(new,indent=2,sort_keys=True)+'\n')


if __name__ == '__main__':
    if sys.argv[1] == 'manifest':
        site = Path('_site')
        key, = [f.stem for f in site.glob('*.txt') if re.fullmatch('[a-f0-9]{32}',f.stem)]
        with open(os.environ['GITHUB_OUTPUT'],'a') as log:
            print('manifest='+json.dumps(snapshot(site),sort_keys=True),file=log)
            print('key='+key,file=log)
    elif sys.argv[1] == 'submit':
        submit(json.loads(os.environ['MANIFEST']), os.environ['PUBLIC_KEY'])
