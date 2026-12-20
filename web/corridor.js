// Corridor strip. Shows only what GET /api/corridor returns.
const NS = 'http://www.w3.org/2000/svg'
const isNum = (x) => typeof x === 'number' && Number.isFinite(x)
const fmt = (n) => (isNum(n) ? n.toLocaleString('en-IN', { maximumFractionDigits: 1 }) : String(n ?? '–'))
const words = (k) => String(k).replaceAll('_', ' ')
const acronyms = (s) => s.replace(/\bosrm\b/gi, 'OSRM').replace(/\bosm\b/gi, 'OSM').replace(/\bpct\b/g, '%')

function node(tag, text, klass) {
  const el = document.createElement(tag)
  if (text != null) el.textContent = text
  if (klass) el.className = klass
  return el
}
function flatten(value, path = []) {
  if (Array.isArray(value)) {
    if (value.every((v) => v === null || typeof v !== 'object'))
      return [[path.map(words).join(' · '), value.map(fmt).join(' to ')]]
    return value.flatMap((v, i) => flatten(v, [...path, v?.leg || v?.name || i + 1]))
  }
  if (value && typeof value === 'object')
    return Object.entries(value).flatMap(([k, v]) => flatten(v, [...path, k]))
  return [[path.map(words).join(' · '), typeof value === 'number' ? fmt(value) : String(value ?? '–')]]
}
function rows(value) {
  const dl = node('dl', null, 'facts')
  for (const [k, v] of flatten(value)) {
    const row = node('div')
    row.append(node('dt', acronyms(k)), node('dd', v))
    dl.append(row)
  }
  return dl
}
const place = (name) =>
  String(name ?? '')
    .replace(/^near\s+/i, '')
    .replace(/\s*\(.*\)\s*$/, '')

export function createCorridor(root) {
  const body = root.querySelector('#corridor-body')
  let data = null
  let points = []
  let chosen = 0
  let active = false
  let request = 0

  function empty(title, text) {
    data = null
    const box = node('div', null, 'corridor-empty')
    box.append(node('strong', title), node('p', text))
    const again = node('button', 'Check again', 'primary')
    again.onclick = load
    box.append(again)
    body.replaceChildren(box)
  }
  async function load() {
    const ticket = ++request
    let response
    try {
      response = await fetch('/api/corridor', { signal: AbortSignal.timeout(8000) })
      if (ticket !== request) return
      if (response.status === 404)
        return empty(
          'No corridor study on this server yet.',
          'This view needs data/corridor.json. Nothing is estimated or filled in without it.',
        )
      if (!response.ok) throw new Error('status ' + response.status)
      data = await response.json()
    } catch {
      if (ticket === request)
        empty('The corridor study could not be read.', 'Check that the local server is running, then try again.')
      return
    }
    if (ticket !== request) return
    points = (Array.isArray(data?.points) ? data.points : [])
      .filter((p) => isNum(p?.km) && isNum(p?.wrong_side_penalty_s))
      .sort((a, b) => a.km - b.km)
    if (!points.length)
      return empty('The corridor file has no measured points.', 'Run the corridor study again, then check here.')
    chosen = points.reduce((m, p, i) => (p.wrong_side_penalty_s > points[m].wrong_side_penalty_s ? i : m), 0)
    build()
  }
  function build() {
    const read = node('div', null, 'corridor-read')
    const big = node('p', null, 'corridor-big')
    big.id = 'corridor-value'
    const where = node('p', null, 'corridor-where')
    where.id = 'corridor-where'
    read.append(where, big)
    const strip = node('div', null, 'strip')
    strip.id = 'strip'
    const control = node('label', null, 'strip-control')
    const range = node('input')
    range.type = 'range'
    range.min = 0
    range.max = points.length - 1
    range.value = chosen
    range.id = 'strip-range'
    range.oninput = () => choose(Number(range.value))
    control.append(node('span', 'Move along the road'), range)
    body.replaceChildren(read, strip, control)

    const info = node('div', null, 'corridor-info')
    const section = (title, content) => {
      const s = node('section')
      s.append(node('h2', title), content)
      info.append(s)
    }
    if (data.headline && Object.keys(data.headline).length) section('Result', rows(data.headline))
    if (Array.isArray(data.assumptions) && data.assumptions.length) {
      const ul = node('ul')
      data.assumptions.forEach((a) => ul.append(node('li', typeof a === 'string' ? a : JSON.stringify(a))))
      section('Assumptions', ul)
    }
    if (data.validation && Object.keys(data.validation).length) section('Check against OSRM', rows(data.validation))
    body.append(info)
    const when = new Date(data.generated_at)
    const source = typeof data.source === 'string' ? data.source : flatten(data.source ?? '').map((x) => x[1]).join(' · ')
    body.append(
      node(
        'p',
        [source, data.license, isNaN(when) ? '' : 'Generated ' + when.toLocaleString('en-GB')]
          .filter(Boolean)
          .join(' · '),
        'corridor-source',
      ),
    )
    draw()
    choose(chosen)
  }
  function choose(i) {
    chosen = Math.max(0, Math.min(points.length - 1, i))
    const p = points[chosen]
    const range = body.querySelector('#strip-range')
    range.value = chosen
    range.setAttribute(
      'aria-valuetext',
      `${place(p.name)}, kilometre ${fmt(p.km)}, ${fmt(p.wrong_side_penalty_s)} seconds`,
    )
    body.querySelector('#corridor-where').textContent = `${place(p.name) || p.id} · km ${p.km.toFixed(1)} from Tambaram`
    const big = body.querySelector('#corridor-value')
    big.replaceChildren(node('b', fmt(Math.round(p.wrong_side_penalty_s))), node('span', 's added if the side is wrong'))
    // A rate up to 1 is a share. Anything above is taken as a percentage.
    if (isNum(p.flip_rate)) {
      const rate = p.flip_rate <= 1 ? p.flip_rate * 100 : p.flip_rate
      big.append(node('small', `The best ambulance changes with the side in ${fmt(rate)}% of modelled cases.`))
    }
    body.querySelectorAll('.bar').forEach((b, n) => b.classList.toggle('on', n === chosen))
  }
  function draw() {
    const holder = body.querySelector('#strip')
    if (!holder) return
    const w = holder.clientWidth
    if (!w) return
    const tall = w < 640
    const start = tall ? 30 : 72 // room for the minute labels on wide screens
    const along = tall ? Math.max(460, points.length * 3.2) : w - start - 30
    const reach = tall ? w - 180 : 210
    const svg = document.createElementNS(NS, 'svg')
    const h = tall ? along + 60 : reach + 108
    svg.setAttribute('width', w)
    svg.setAttribute('height', h)
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`)
    svg.setAttribute('role', 'img')
    svg.setAttribute('aria-label', 'Seconds added by a wrong road side, from Tambaram to Chengalpattu')
    const add = (tag, attrs, text) => {
      const el = document.createElementNS(NS, tag)
      for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v)
      if (text != null) el.textContent = text
      svg.append(el)
      return el
    }
    const km0 = points[0].km
    const km1 = points.at(-1).km
    const span = km1 - km0 || 1
    const most = Math.max(60, ...points.map((p) => p.wrong_side_penalty_s))
    const pos = (km) => start + ((km - km0) / span) * (along - 4)
    const len = (s) => (Math.max(0, s) / most) * reach
    const base = tall ? 154 : reach + 24
    // Guide lines at whole minutes.
    const step = Math.max(1, Math.ceil(most / 60 / 4)) * 60
    for (let s = step; s <= most; s += step) {
      const d = len(s)
      if (tall) {
        add('line', { x1: base + d, x2: base + d, y1: 24, y2: h - 24, class: 'guide' })
        add('text', { x: base + d, y: 16, class: 'guide-text', 'text-anchor': 'middle' }, s / 60 + ' min')
      } else {
        add('line', { x1: 26, x2: w - 26, y1: base - d, y2: base - d, class: 'guide' })
        add('text', { x: 26, y: base - d - 5, class: 'guide-text' }, s / 60 + ' min')
      }
    }
    // The road: two carriageways and the divider.
    for (const [offset, klass] of [
      [4, 'lane'],
      [18, 'lane'],
      [14, 'divider'],
    ]) {
      const size = klass === 'lane' ? 10 : 4
      add(
        'rect',
        tall
          ? { x: base - offset - size, y: 24, width: size, height: along + 8, class: klass }
          : { x: start - 6, y: base + offset, width: along + 8, height: size, class: klass },
      )
    }
    const thick = Math.max(2, Math.min(26, (along / points.length) * 0.68))
    points.forEach((p, i) => {
      const d = Math.max(1, len(p.wrong_side_penalty_s))
      const at = pos(p.km) - thick / 2
      const bar = add(
        'rect',
        tall
          ? { x: base, y: at, width: d, height: thick, class: 'bar' }
          : { x: at, y: base - d, width: thick, height: d, class: 'bar' },
      )
      const tip = document.createElementNS(NS, 'title')
      tip.textContent = `${p.name ?? p.id}: ${fmt(p.wrong_side_penalty_s)} s`
      bar.append(tip)
      bar.dataset.i = i
    })
    const groups = new Map()
    for (const p of points) {
      const name = place(p.name)
      if (name) groups.set(name, [...(groups.get(name) || []), p.km])
    }
    let last = -1e9
    let lastEnd = -1e9
    for (const [name, kms] of groups) {
      const c = pos(kms.reduce((a, b) => a + b, 0) / kms.length)
      const half = tall ? 9 : name.length * 3.8 + 5
      if (tall ? c - last < 20 : c - half < lastEnd) continue
      last = c
      lastEnd = c + half
      if (tall) add('text', { x: base - 34, y: c + 4, class: 'town', style: 'font-size:14px', 'text-anchor': 'end' }, name)
      else {
        const edge = c < 70 ? 'start' : c > w - 70 ? 'end' : 'middle'
        add('text', { x: edge === 'start' ? 26 : edge === 'end' ? w - 26 : c, y: base + 50, class: 'town', 'text-anchor': edge }, name)
      }
    }
    if (!tall) {
      add('text', { x: 24, y: base + 76, class: 'end' }, '← Tambaram')
      add('text', { x: w - 24, y: base + 76, class: 'end', 'text-anchor': 'end' }, 'Chengalpattu →')
    }
    const pick = (e) => {
      const box = svg.getBoundingClientRect()
      const at = tall ? e.clientY - box.top : e.clientX - box.left
      const km = km0 + ((at - start) / (along - 4)) * span
      choose(points.reduce((m, p, i) => (Math.abs(p.km - km) < Math.abs(points[m].km - km) ? i : m), 0))
    }
    svg.addEventListener('pointermove', (e) => e.pointerType === 'mouse' && pick(e))
    svg.addEventListener('click', pick)
    holder.replaceChildren(svg)
  }
  window.addEventListener('resize', () => {
    if (active && data) {
      draw()
      choose(chosen)
    }
  })
  return {
    show() {
      if (active) return
      active = true
      if (!data) load()
    },
    hide() {
      active = false
    },
  }
}
