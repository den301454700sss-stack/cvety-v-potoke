(() => {
  const get = id => document.getElementById(id)
  const field = get('find')
  if (field) {
    const cards = [...document.querySelectorAll('.care article')]
    const norm = s => s.toLowerCase().replaceAll('ё','е').trim()
    function filter() {
      let count = 0
      for (const card of cards) {
        card.hidden = !norm(card.textContent).includes(norm(field.value))
        if (!card.hidden) count++
      }
      get('matches').textContent = count ? 'Найдено: '+count : 'Попробуйте другое слово'
    }
    field.oninput = filter
    function reveal() {
      const card = get(location.hash.slice(1))
      if (card && card.hidden) {
        field.value = ''
        filter()
        card.scrollIntoView()
      }
    }
    window.onhashchange = reveal
    document.querySelectorAll('.lead a').forEach(a => a.onclick = () => {field.value = ''; filter()})
    filter()
    reveal()
  }
  const form = document.querySelector('.workshop')
  if (!form) return
  const inputs = [...form.querySelectorAll('input')]
  const tone = get('tone'), message = get('request'), copy = get('copy')
  function update() {
    const chosen = inputs.filter(i => +i.value > 0)
    const valid = inputs.every(i => i.validity.valid)
    get('status').textContent = ''
    get('preview').replaceChildren()
    get('advice').textContent = ''
    message.value = ''
    copy.disabled = !valid || !chosen.length
    if (copy.disabled) {
      get('sum').textContent = valid ? 'Выберите цветы' : 'Нужно целое число от 0 до 999'
      return
    }
    let total = 0, count = 0
    const lines = []
    for (const i of chosen) {
      count += +i.value
      total += i.value * i.dataset.cost
      lines.push(i.dataset.name+' × '+Number(i.value))
      get('preview').append(i.closest('.stem').querySelector('img').cloneNode())
    }
    const amount = (chosen.some(i => i.dataset.mode === 'from') ? 'от ' : '') +
      total.toLocaleString('ru-RU')+' ₽'
    get('sum').textContent = count+' шт. · '+amount
    get('advice').textContent = chosen.length === 1 ?
      'Для монобукета попросите подобрать бутоны разной степени раскрытия.' :
      chosen.some(i => i.closest('.stem').id === 'hydrangea') ?
      'Гортензия даст объём. Попросите разместить остальные цветы чуть выше её шапки.' :
      'Соберите крупные бутоны в центре, а более мелкие распределите по краю.'
    message.value = ['Здравствуйте! Хочу заказать букет.',...lines,'Палитра — '+tone.value+'.',
      'По каталогу цветы стоят '+amount+'. Что есть в наличии и сколько будет стоить букет с упаковкой и доставкой?'].join('\n')
  }
  function choose(recipe, palette) {
    for (const i of inputs) i.value = recipe[i.closest('.stem').id] || 0
    tone.selectedIndex = palette
    update()
  }
  for (const [title,recipe,palette] of [
    ['Облако · 5 шт.',{hydrangea:1,ohara:4},2],
    ['Персик · 7 шт.',{coral:3,candlelight:4},3],
    ['Румянец · 9 шт.',{sarah:5,ohara:4},2]
  ]) {
    if (!Object.keys(recipe).every(id => get(id)?.matches('.stem'))) continue
    const btn = document.createElement('button')
    btn.textContent = title
    btn.onclick = () => choose(recipe,palette)
    form.querySelector('.recipes').append(btn)
  }
  form.oninput = update
  get('clear').onclick = () => choose({},0)
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(message.value)
      get('status').textContent = 'Скопировано. Вставьте текст в чат с флористом.'
    } catch {
      message.select()
      get('status').textContent = 'Текст выделен. Выберите «Копировать».'
    }
  }
  update()
})()
