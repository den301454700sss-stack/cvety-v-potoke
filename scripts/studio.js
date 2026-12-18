'use strict'
const bouquet = document.querySelector('#bouquet')
if (bouquet) {
  const stems = [...bouquet.querySelectorAll('[data-cost]')]
  const money = n => n.toLocaleString('ru-RU') + ' ₽'
  function calculate() {
    const total = bouquet.querySelector('output')
    const status = bouquet.querySelector('#balance')
    const count = bouquet.querySelector('#count')
    const {wrap, trip, limit} = bouquet.elements
    status.textContent = ''
    if (!bouquet.checkValidity()) {
      total.textContent = 'Проверьте поля'
      count.textContent = 'Введите целые числа в допустимых пределах. До 999 цветов каждого вида.'
      return
    }
    const qty = stems.reduce((n, s) => n + Number(s.value), 0)
    const cost = stems.reduce((n, s) => n + Number(s.value) * Number(s.dataset.cost), 0)
    const lower = stems.some(s => s.dataset.mode === 'from' && Number(s.value) > 0)
    const prefix = lower ? 'от ' : ''
    const sum = cost + Number(wrap.value) + Number(trip.value)
    count.textContent = qty ? 'Стеблей — ' + qty + ' · Цветы ' + prefix + money(cost) : 'Выберите цветы'
    total.textContent = qty ? prefix + money(sum) : '0 ₽'
    if (!qty) return
    const extra = []
    if (limit.value !== '') {
      const diff = Number(limit.value) - sum
      extra.push(diff < 0 ? 'Сверх бюджета ' + prefix + money(-diff) :
        (lower ? 'Остаток до ' : 'Остаток ') + money(diff))
    }
    if (!wrap.value) extra.push('Без оформления')
    if (!trip.value) extra.push('Без доставки')
    status.textContent = extra.join(' · ')
  }
  bouquet.oninput = calculate
  bouquet.onreset = () => requestAnimationFrame(calculate)
  bouquet.onsubmit = event => event.preventDefault()
  calculate()
}
const filters = document.querySelector('#messages, #symbols')
if (filters) {
  const fold = str => str.toLowerCase().replaceAll('ё', 'е')
  const entries = [...document.querySelectorAll('main article')].map(card => {
    const group = card.closest('section')?.querySelector('h2').textContent || ''
    const text = [...card.querySelectorAll('h3,strong,p')].map(el => el.textContent).join(' ')
    return {card, group, index: fold(group + ' ' + text)}
  })
  function filter() {
    const query = fold(filters.querySelector('input').value).trim().split(/\s+/)
    const group = filters.querySelector('select')?.value
    let matches = 0
    for (const entry of entries) {
      entry.card.hidden = Boolean(group && group !== entry.group) || !query.every(q => entry.index.includes(q))
      if (!entry.card.hidden) matches++
    }
    document.querySelectorAll('#letters section').forEach(s => {
      s.hidden = !s.querySelector('article:not([hidden])')
    })
    filters.querySelector('output').textContent = matches ? 'Найдено ' + matches : 'Нет совпадений. Измените запрос.'
  }
  filters.hidden = false
  filters.oninput = filter
  filters.onsubmit = e => e.preventDefault()
  filters.onreset = () => requestAnimationFrame(filter)
  filter()
  document.querySelectorAll('.note button').forEach(button => {
    button.hidden = false
    button.onclick = async () => {
      const p = button.previousElementSibling
      try {
        await navigator.clipboard.writeText(p.textContent)
        button.textContent = 'Скопировано'
      } catch {
        const range = document.createRange()
        range.selectNodeContents(p)
        getSelection().removeAllRanges()
        getSelection().addRange(range)
        button.textContent = 'Текст выделен. Скопируйте вручную'
      }
    }
  })
}
