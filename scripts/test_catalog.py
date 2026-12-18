"""Exercise updates without network access or writing repository files."""
import json
from pathlib import Path
from unittest import TestCase, main

from catalog import update, table, refresh
from unittest.mock import patch
from tempfile import TemporaryDirectory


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

    def test_new_product(self):
        new = """<article data-item-id="test-new">
            <a class="card-image" href="/tovary/new/" aria-label="Пионы">
            <img src="/assets/flowers.jpg"></a><p class="card-category">Букеты</p>
            <p class="card-price">5 000 ₽</p></article>"""
        self.read(self.cards + [new])
        self.assertEqual(self.data['items'][-1]['price'], 5000)


if __name__ == '__main__':
    main()
