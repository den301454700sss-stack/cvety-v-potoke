"""Exercise updates without network access or writing repository files."""
import json
from pathlib import Path
from unittest import TestCase, main

from catalog import update, table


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

    def test_new_product(self):
        new = """<article data-item-id="test-new">
            <a class="card-image" href="/tovary/new/" aria-label="Пионы">
            <img src="/assets/flowers.jpg"></a><p class="card-category">Букеты</p>
            <p class="card-price">5 000 ₽</p></article>"""
        self.read(self.cards + [new])
        self.assertEqual(self.data['items'][-1]['price'], 5000)


if __name__ == '__main__':
    main()
