"""Check local assets, publish an image sitemap and report remote failures separately."""
from pathlib import Path
from datetime import date, datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit, unquote
from xml.etree import ElementTree as ET
import json
import subprocess
from lxml import html
from seo import BASE

IMG = 'http://www.google.com/schemas/sitemap-image/1.1'
ET.register_namespace('image', IMG)


def status(url):
    result = subprocess.run(['curl','-q','-4','-s','--max-time','7','--connect-timeout','4',
                             '--max-filesize','6000000','-o','/dev/null','-w','%{http_code} %{content_type}',url],
                            capture_output=True, text=True)
    code, _, mime = result.stdout.partition(' ')
    if result.returncode:
        return 'unverified'
    if code != '200':
        return 'HTTP '+code
    if urlsplit(url).path.lower().endswith(('.jpg','.jpeg','.png','.webp')) and not mime.startswith('image/'):
        return 'unexpected image type'
    return 'ok'


def audit(out, data):
    checked = date.fromisoformat(data['checked'])
    now = datetime.now(timezone.utc)
    age = (now.date()-checked).days
    if age > 2 or age < -1:
        raise ValueError('Review catalog date before publishing')
    sitemap = ET.parse(out/'sitemap.xml')
    images = ET.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    docs = {f.name: html.fromstring(f.read_text()) for f in out.glob('*.html')}
    seen, remote = set(), set()
    for name, doc in docs.items():
        for link in doc.xpath('//@href | //@src'):
            url = urljoin(BASE+name,link)
            if urlsplit(url).hostname == 'cvetyvpotoke.ru' and url.startswith('https://cvetyvpotoke.ru/'):
                remote.add(url.split('#')[0])
            if url.startswith(BASE):
                path, _, anchor = unquote(url[len(BASE):]).partition('#')
                path = path or 'index.html'
                if path not in ('health.json','sitemap-images.xml') and not (out/path).is_file():
                    raise ValueError((name,path))
                if anchor and path in docs and not docs[path].xpath('//*[@id=$key or @name=$key]',key=anchor):
                    raise ValueError((name,path,anchor))
    for node in sitemap.findall('{*}url'):
        loc = node.findtext('{*}loc')
        name = loc.removeprefix(BASE) or 'index.html'
        group = None
        for src in docs[name].xpath('//main//img/@src'):
            url = urljoin(BASE,src)
            if url in seen:
                continue
            if url.startswith(BASE):
                pic = out/url.removeprefix(BASE)
                with pic.open('rb') as file:
                    header = file.read(12)
                if pic.stat().st_size < 256 or not header.startswith((b'\xff\xd8',b'RIFF',b'\x89PNG',b'GIF8')):
                    raise ValueError(pic)
            if group is None:
                group = ET.SubElement(images,'url')
                ET.SubElement(group,'loc').text = loc
            seen.add(url)
            ET.SubElement(ET.SubElement(group,'{'+IMG+'}image'),'{'+IMG+'}loc').text = url
    if not seen:
        raise ValueError('Missing images')
    ET.indent(images)
    ET.ElementTree(images).write(out/'sitemap-images.xml',encoding='utf-8',xml_declaration=True)
    # Keep the original feeds available for their existing subscribers.
    index = ET.Element('sitemapindex', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for feed in ('sitemap.xml', 'sitemap-images.xml'):
        ET.SubElement(ET.SubElement(index, 'sitemap'), 'loc').text = BASE + feed
    ET.indent(index)
    ET.ElementTree(index).write(out/'sitemap-index.xml', encoding='utf-8', xml_declaration=True)
    with (out/'robots.txt').open('a') as f:
        f.write('Sitemap: '+BASE+'sitemap-images.xml\n')
    urls = sorted(remote)
    with ThreadPoolExecutor(max_workers=4) as pool:
        # Avoid repeated requests when the runner cannot reach the studio.
        results = dict(zip(urls[:4],pool.map(status,urls[:4])))
        if set(results.values()) == {'unverified'}:
            results.update(dict.fromkeys(urls[4:], 'skipped after four network failures'))
        else:
            results.update(zip(urls[4:],pool.map(status,urls[4:])))
    errors = {k:v for k,v in results.items() if v!='ok'}
    if errors:
        print(f'::warning::{len(errors)} studio links need review. See health.json. Timeouts do not prove removal.')
    report = dict(checked_at=now.isoformat(), catalog_date=data['checked'], max_age_days=2,
                  pages=len(docs), distinct_images=len(seen), studio_links=len(results),
                  confirmed=sum(v=='ok' for v in results.values()), review=errors)
    (out/'health.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(report['distinct_images'],'images,',len(results),'studio links')
