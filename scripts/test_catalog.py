"""Exercise updates without network access or writing repository files."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from io import StringIO
import json
import os
from pathlib import Path
from subprocess import CompletedProcess
from unittest import TestCase, main

import fetch_catalog
from catalog import update, table, refresh, update_files, MOSCOW
from unittest.mock import call, patch
from tempfile import TemporaryDirectory


class FetchTest(TestCase):
    def check_attempts(self, replies, waits, error=None):
        responses = iter(replies)

        def fake_curl(args, **kwargs):
            code, status, retry = next(responses)
            if retry:
                Path(args[args.index('--dump-header') + 1]).write_text(f'Retry-After: {retry}\r\n')
            if status == 200:
                Path(args[args.index('--output') + 1]).write_bytes(b'catalog')
            return CompletedProcess(args, code, stdout=f'{status:03d} dns=0.1')

        with patch('fetch_catalog.subprocess.run', side_effect=fake_curl) as run, \
                patch('fetch_catalog.time.sleep') as sleep, patch('builtins.print'):
            if error:
                with self.assertRaises(error) as caught:
                    fetch_catalog.fetch()
                self.assertIs(type(caught.exception), error)
            else:
                self.assertEqual(fetch_catalog.fetch(), b'catalog')
            self.assertEqual(run.call_count, len(replies))
            self.assertEqual(sleep.call_args_list, [call(delay) for delay in waits])

    def test_timeout_then_success(self):
        self.check_attempts([(28, 0, None)] * 2 + [(0, 200, None)], [5, 15])

    def test_retry_limit(self):
        self.check_attempts([(22, 503, None)] * 3, [5, 15], fetch_catalog.TransientError)

    def test_retry_after(self):
        self.check_attempts([(22, 429, 12), (0, 200, None)], [12])
        self.check_attempts([(22, 429, 300)], [], fetch_catalog.TransientError)

    def test_permanent_failure(self):
        for status in (403, 404):
            self.check_attempts([(22, status, None)], [], ConnectionError)


class CatalogTest(TestCase):
    def setUp(self):
        self.data = json.loads(Path('catalog.json').read_text())
        self.cards = []
        for item in self.data['items']:
            if item['id'] == 'portrait':
                continue
            unit = {'шапочка': ' / шапочка', 'стебель': ' / шт.'}.get(item['unit'], '')
            self.cards.append(f"""<article data-item-id="{item['source_id']}">
                <a href="{item['url']}" class="card-image" aria-label="Тест">
                <img src="{item['source_photo']}"></a>
                <p class="card-category">Букеты</p>
                <p class="card-price">от 8 501 ₽{unit}</p></article>""")

    def read(self, cards):
        update(self.data, '<html>' + ''.join(cards) + '</html>')

    def test_price_and_series(self):
        self.read(self.cards)
        self.assertTrue(all(i['price'] == 8501 for i in self.data['items']))
        self.assertIn('от 8 501 ₽ / стебель', table(self.data))

    def test_bad_responses(self):
        for cards in ([], self.cards[1:], self.cards * 2,
                      [self.cards[0].replace('₽', '$')] + self.cards[1:]):
            with self.assertRaises(ValueError):
                self.read(cards)

    def responses(self, *pages):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        files = []
        for n, page in enumerate(pages):
            path = Path(folder.name)/f'{n}.html'
            path.write_text(page)
            files.append(path)
        return files

    def test_alternate_runner(self):
        valid = '<html>' + ''.join(self.cards) + '</html>'
        files = self.responses('<html>incomplete', valid, valid)
        with patch('catalog.fetch') as direct:
            result = refresh(self.data, files)
            direct.assert_not_called()
        self.assertEqual(result['items'][0]['price'], 8501)
        self.assertNotEqual(result, self.data)

    def test_conflicting_prices(self):
        valid = '<html>' + ''.join(self.cards) + '</html>'
        with self.assertRaisesRegex(ValueError, 'disagree'):
            refresh(self.data, self.responses(valid, valid.replace('501', '502')))

    def test_direct_fallback_and_total_failure(self):
        valid = '<html>' + ''.join(self.cards) + '</html>'
        with patch('catalog.fetch',return_value=valid.encode()):
            self.assertEqual(refresh(self.data, [])['items'][0]['price'],8501)
        original = json.dumps(self.data)
        with patch('catalog.fetch',side_effect=ConnectionError), self.assertRaises(ConnectionError):
            refresh(self.data, self.responses('<html>incomplete'))
        self.assertEqual(original,json.dumps(self.data))

    def saved_files(self, age):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / 'catalog.json'
        self.data['checked'] = (datetime.now(MOSCOW).date() - timedelta(days=age)).isoformat()
        path.write_text(json.dumps(self.data))
        path.with_suffix('.md').write_text(table(self.data))
        return path

    def test_outage_and_recovery(self):
        path = self.saved_files(1)
        markdown = path.with_suffix('.md')
        summary = path.with_name('summary')
        original = (path.read_bytes(), markdown.read_bytes())
        with patch('catalog.CAT', path), patch.dict(os.environ, GITHUB_STEP_SUMMARY=str(summary)), \
                patch('catalog.fetch', side_effect=fetch_catalog.TransientError), redirect_stdout(StringIO()) as log:
            self.assertFalse(update_files([]))
            self.assertIn('::warning::', log.getvalue())
            self.assertEqual(original, (path.read_bytes(), markdown.read_bytes()))
            self.assertIn(self.data['checked'], summary.read_text())
            valid = '<html>' + ''.join(self.cards) + '</html>'
            self.assertTrue(update_files(self.responses(valid)))
            restored = json.loads(path.read_text())
            self.assertEqual(restored['checked'], datetime.now(MOSCOW).date().isoformat())
            self.assertEqual(restored['items'][0]['price'], 8501)
            self.assertEqual(markdown.read_text(), table(restored))

    def test_bad_cache_or_invalid_source(self):
        with patch('catalog.fetch', side_effect=fetch_catalog.TransientError):
            for age in (3, -1):
                with patch('catalog.CAT', self.saved_files(age)), self.assertRaises(ValueError):
                    update_files([])
            path = self.saved_files(1)
            with patch('catalog.CAT', path):
                with self.assertRaisesRegex(ValueError, 'downloaded'):
                    update_files(self.responses('<html>broken'))
                path.with_suffix('.md').write_text('broken')
                with self.assertRaisesRegex(ValueError, 'inconsistent'):
                    update_files([])

    def test_new_product(self):
        new = """<article data-item-id="test-new">
            <a class="card-image" href="/tovary/new/" aria-label="Пионы">
            <img src="/assets/flowers.jpg"></a><p class="card-category">Букеты</p>
            <p class="card-price">5 000 ₽</p></article>"""
        self.read(self.cards + [new])
        self.assertEqual(self.data['items'][-1]['price'], 5000)


if __name__ == '__main__':
    main()
