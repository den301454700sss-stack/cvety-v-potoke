'use strict'
const form = document.querySelector('main form')
const fields = form.elements
const cards = Array.from(document.querySelectorAll('.results article'))
const statusText = document.querySelector('[role=status]')
const normalize = text => text.toLowerCase().replaceAll('ё','е').trim()
const rub = new Intl.NumberFormat('ru-RU')
function refresh() {
  const picking = form.id === 'picker'
  const valid = form.checkValidity()
  let count = 0
  for (const card of cards) {
    let show = valid
    if (picking) {
      const [people,events] = JSON.parse(card.dataset.tags)
      const {price,unit,kind} = card.dataset
      const qty = fields.qty.valueAsNumber
      const amount = Number(price) * (unit === '1' ? qty : 1)
      const limit = fields.limit.value
      if (fields.person.value && !people.includes(fields.person.value)) show = false
      if (fields.event.value && !events.includes(fields.event.value)) show = false
      if (limit !== '' && (kind === 'quote' || amount > Number(limit))) show = false
      if (fields.fixed.checked && kind !== 'fixed') show = false
      card.querySelector('b').textContent = unit === '1' && valid
        ? qty + ' шт. · ' + (kind === 'from' ? 'от ' : '') + rub.format(amount) + ' ₽' : ''
    } else {
      if (!normalize(Array.from(card.querySelectorAll("h2, p, :scope > small")).map(x => x.textContent).join(" ")).includes(normalize(fields.query.value))) show = false
      if (fields.stock.checked && !card.querySelector(':scope > a')) show = false
    }
    card.hidden = !show
    if (show) count++
  }
  statusText.textContent = !valid ? 'Укажите целый бюджет от 0 ₽ и количество от 1 до 999.'
    : count ? 'Найдено ' + count + ' из ' + cards.length
    : 'Совпадений нет. Измените один из фильтров или сбросьте их.'
}
form.hidden = false
form.addEventListener('input',refresh)
form.addEventListener('submit',e => e.preventDefault())
form.addEventListener('reset',() => setTimeout(refresh,0))
refresh()
