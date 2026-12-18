const main = document.querySelector('.article')
const headings = Array.from(main.querySelectorAll('h3'))
const normalize = text => text.toLowerCase().replaceAll('ё','е')
const pairs = headings.map(h => [h,h.nextElementSibling,normalize(h.textContent+' '+h.nextElementSibling.textContent)])
const form = document.createElement('form')
form.id = 'faq-search'
form.className = 'filters'
form.innerHTML = '<label>Поиск<input type="search" placeholder="Розы, Левенцовка, 8 Марта"></label><output aria-live="polite"></output>'
main.querySelector('h1').after(form)
form.onsubmit = e => e.preventDefault()
const extra = Array.from(main.children).filter(el => !['H1','H3','FORM','ASIDE'].includes(el.tagName) && el.previousElementSibling?.tagName !== 'H3')
form.oninput = () => {
  const terms = normalize(form.querySelector('input').value).trim().split(/\s+/).filter(Boolean)
    .map(word => word.replace(/^(левенцовк|александровк|каменк|нахичеван|гортензи|роз|лили|калл|пион|тюльпан|овечк|доставк|букет|композици|фигурк|подарк)(а|е|и|у|я|ы|ь|ов|ой|ю)$/, (_, stem) => stem))
  extra.forEach(el => el.hidden = !!terms.length)
  let count = 0
  for (const [h,p,text] of pairs) {
    h.hidden = p.hidden = !terms.every(word => text.includes(word))
    if (!h.hidden) count++
  }
  form.querySelector('output').textContent = count ? 'Найдено '+count : 'Нет совпадений. Сократите запрос.'
}
