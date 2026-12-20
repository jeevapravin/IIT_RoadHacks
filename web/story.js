// Opening sequence. Draws the captured OSRM geometry on a canvas, with no map tiles.
const SCALE = 40 // one second on screen is 40 modelled seconds
const LANE_GAP = 20 // minimum screen gap between carriageways, so both sides stay readable
const INTRO_MS = 2000
const PAUSE_MS = 1500
const BEAT_MS = 700
const INK = '#16191C'
const ROAD = '#cfccc3'
const SIGNAL = '#FFC20E'
const PAPER = '#F4F2EC'
// Same sphere as the server's straight-line distances.
const M_LAT = 111195
const M_LON = 111195 * Math.cos((12.879 * Math.PI) / 180)
const unitName = { A1: 'U1', A2: 'U2' }
const whole = (n) => Math.round(n).toLocaleString('en-IN')
const clamp = (x) => Math.max(0, Math.min(1, x))
const ease = (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2)

export function createStory(root, fixture) {
  const q = (s) => root.querySelector(s)
  const canvas = q('#story-canvas')
  const ctx = canvas.getContext('2d')
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)')
  const origin = fixture.pins.S1
  const metres = (lon, lat) => [(lon - origin.lon) * M_LON, (lat - origin.lat) * M_LAT]

  // Turn the road so that it fills the screen: Tambaram is right on wide screens, up on narrow ones.
  const first = fixture.routes['A1-S1'].geometry.map(([a, b]) => metres(a, b))
  const south = first.reduce((m, p) => (p[1] < m[1] ? p : m))
  const bearing = Math.atan2(first[0][1] - south[1], first[0][0] - south[0])

  let width = 0
  let height = 0
  let wide = true
  let side = 'S1'
  let phase = 'idle'
  let started = 0
  let frame = 0
  let cam = null
  let camFrom = null
  let routes = {}
  let active = false

  function rotate([x, y]) {
    const turn = wide ? -bearing : Math.PI / 2 - bearing
    return [x * Math.cos(turn) - y * Math.sin(turn), -(x * Math.sin(turn) + y * Math.cos(turn))]
  }
  function build() {
    routes = {}
    for (const unit of ['A1', 'A2'])
      for (const scene of ['S1', 'S2']) {
        const r = fixture.routes[unit + '-' + scene]
        const pts = []
        for (const [lon, lat] of r.geometry) {
          const p = rotate(metres(lon, lat))
          const last = pts[pts.length - 1]
          if (!last || Math.hypot(p[0] - last[0], p[1] - last[1]) > 0.5) pts.push(p)
        }
        const at = [0]
        for (let i = 1; i < pts.length; i++)
          at.push(at[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
        // Left-hand normal in the direction of travel (screen y points down).
        const normal = pts.map((p, i) => {
          const a = pts[Math.max(0, i - 1)]
          const b = pts[Math.min(pts.length - 1, i + 1)]
          const d = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1
          return [(b[1] - a[1]) / d, -(b[0] - a[0]) / d]
        })
        routes[unit + scene] = {
          pts,
          at,
          normal,
          length: at[at.length - 1],
          metres: r.distance_m,
          seconds: r.duration_s,
        }
      }
  }
  const direct = (unit) => {
    const p = fixture.pins[unit]
    const s = fixture.pins[side]
    const a = metres(p.lon, p.lat)
    const b = metres(s.lon, s.lat)
    return Math.hypot(a[0] - b[0], a[1] - b[1])
  }
  const best = () => (routes['A1' + side].seconds < routes['A2' + side].seconds ? 'A1' : 'A2')

  function stage() {
    const top = q('.story-copy').getBoundingClientRect().bottom - root.getBoundingClientRect().top
    const bottom = q('.story-board').getBoundingClientRect().top - root.getBoundingClientRect().top
    const pad = wide ? 70 : 34
    const head = wide ? 16 : 54
    return { x: pad, y: top + head, w: width - pad * 2, h: Math.max(90, bottom - top - head - 22) }
  }
  function fit(points, margin) {
    const xs = points.map((p) => p[0])
    const ys = points.map((p) => p[1])
    const box = stage()
    const x0 = Math.min(...xs)
    const x1 = Math.max(...xs)
    const y0 = Math.min(...ys)
    const y1 = Math.max(...ys)
    const scale = Math.min(
      box.w / Math.max(30, (x1 - x0) * margin),
      box.h / Math.max(30, (y1 - y0) * margin),
      wide ? 7 : 3.2,
    )
    return {
      x: (x0 + x1) / 2,
      y: (y0 + y1) / 2,
      scale,
      cx: box.x + box.w / 2,
      cy: box.y + box.h / 2,
    }
  }
  const close = () => fit([routes.A1S1.pts[0], routes.A2S1.pts.at(-1), routes.A1S2.pts.at(-1)], wide ? 2 : 1.5)
  const full = () => fit([...routes['A1' + side].pts, ...routes['A2' + side].pts], 1.06)
  const between = (a, b, t) =>
    Object.fromEntries(
      Object.keys(a).map((k) => [
        k,
        k === 'scale' ? a.scale * Math.pow(b.scale / a.scale, t) : a[k] + (b[k] - a[k]) * t,
      ]),
    )
  function project(p, n) {
    const extra = Math.max(0, (LANE_GAP - 12 * cam.scale) / 2)
    return [
      cam.cx + (p[0] - cam.x) * cam.scale + (n ? n[0] * extra : 0),
      cam.cy + (p[1] - cam.y) * cam.scale + (n ? n[1] * extra : 0),
    ]
  }
  function trace(route, share) {
    const limit = route.length * share
    const out = []
    for (let i = 0; i < route.pts.length; i++) {
      if (route.at[i] <= limit) {
        out.push(project(route.pts[i], route.normal[i]))
        continue
      }
      const t = (limit - route.at[i - 1]) / (route.at[i] - route.at[i - 1])
      const a = project(route.pts[i - 1], route.normal[i - 1])
      const b = project(route.pts[i], route.normal[i])
      out.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t])
      break
    }
    return out
  }
  function stroke(points, color, size, dash = []) {
    if (points.length < 2) return
    ctx.beginPath()
    points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)))
    ctx.strokeStyle = color
    ctx.lineWidth = size
    ctx.setLineDash(dash)
    ctx.lineJoin = 'round'
    ctx.lineCap = dash.length ? 'butt' : 'round'
    ctx.stroke()
    ctx.setLineDash([])
  }
  function tag(text, [x, y], fill, color, dx, dy) {
    const size = wide ? 18 : 14
    ctx.font = '700 ' + size + "px Bahnschrift, 'DIN Alternate', 'Arial Narrow', sans-serif"
    const w = ctx.measureText(text).width + 16
    const h = size + 12
    const left = Math.max(4, Math.min(width - w - 4, x + dx - w / 2))
    const top = y + dy - h / 2
    stroke(
      [
        [x, y],
        [left + w / 2, top + h / 2],
      ],
      INK,
      2,
    )
    ctx.fillStyle = fill
    ctx.fillRect(left, top, w, h)
    ctx.strokeStyle = INK
    ctx.lineWidth = 2
    ctx.strokeRect(left, top, w, h)
    ctx.fillStyle = color
    ctx.textBaseline = 'middle'
    ctx.textAlign = 'center'
    ctx.fillText(text, left + w / 2, top + h / 2 + 1)
  }
  function dot([x, y], radius, fill) {
    ctx.beginPath()
    ctx.arc(x, y, radius, 0, Math.PI * 2)
    ctx.fillStyle = fill
    ctx.fill()
    ctx.strokeStyle = INK
    ctx.lineWidth = 3
    ctx.stroke()
  }
  function draw(share, showDirect) {
    const ratio = window.devicePixelRatio || 1
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
    ctx.fillStyle = PAPER
    ctx.fillRect(0, 0, width, height)
    // Keep the road out of the headline.
    const copyEnd = q('.story-copy').getBoundingClientRect().bottom - root.getBoundingClientRect().top
    ctx.save()
    ctx.beginPath()
    ctx.rect(0, copyEnd, width, height)
    ctx.clip()
    const lane = Math.max(9, Math.min(52, 8.5 * cam.scale))
    for (const key of ['A1S1', 'A2S2', 'A1S2', 'A2S1']) stroke(trace(routes[key], 1), ROAD, lane)

    const winner = best()
    const slow = winner === 'A1' ? 'A2' : 'A1'
    const line = wide ? 8 : 7
    for (const unit of [slow, winner]) {
      const points = share[unit] > 0 ? trace(routes[unit + side], share[unit]) : []
      // U1 is the yellow route and U2 the white one, on both sides of the road.
      stroke(points, INK, line + 7)
      stroke(points, unit === 'A1' ? SIGNAL : '#ffffff', line)
    }
    const end = (unit, scene, i) => {
      const r = routes[unit + scene]
      return project(r.pts.at(i), r.normal.at(i))
    }
    const crash = end('A1', side, -1)
    const u1 = end('A1', 'S1', 0)
    const u2 = end('A2', 'S1', 0)
    if (showDirect > 0)
      stroke([u1, [u1[0] + (crash[0] - u1[0]) * showDirect, u1[1] + (crash[1] - u1[1]) * showDirect]], INK, 3, [
        9, 7,
      ])

    // Labels sit on the outer side of each carriageway: northbound is left of southbound.
    const out = wide ? 44 : 50
    const northbound = wide ? [0, -out] : [-out, 0]
    const southbound = wide ? [0, out] : [out, 0]
    const crashSide = side === 'S1' ? northbound : southbound
    const fill = (unit) => (unit === 'A1' ? SIGNAL : '#ffffff')
    const nudge = wide ? [52, 0] : [0, -34]
    tag('U1', u1, fill('A1'), INK, southbound[0] + nudge[0], southbound[1] + nudge[1])
    if (phase !== 'intro') tag('U2', u2, fill('A2'), INK, northbound[0], northbound[1])
    tag(wide ? 'CRASH · ' + side : 'CRASH', crash, INK, '#ffffff', crashSide[0] - nudge[0], crashSide[1] - nudge[1])
    dot(u1, 7, SIGNAL)
    if (phase !== 'intro') dot(u2, 7, '#ffffff')
    for (const unit of ['A1', 'A2'])
      if (share[unit] > 0 && share[unit] < 1)
        dot(trace(routes[unit + side], share[unit]).at(-1), 11, unit === 'A1' ? SIGNAL : '#ffffff')
    ctx.lineCap = 'butt'
    for (const a of [1, -1]) {
      stroke([[crash[0] - 11, crash[1] - 11 * a], [crash[0] + 11, crash[1] + 11 * a]], INK, 9)
      stroke([[crash[0] - 9, crash[1] - 9 * a], [crash[0] + 9, crash[1] + 9 * a]], '#ffffff', 3)
    }
    // Road ends, like a direction sign.
    ctx.font = '600 ' + (wide ? 17 : 13) + "px Bahnschrift, 'DIN Alternate', 'Arial Narrow', sans-serif"
    ctx.fillStyle = INK
    ctx.textBaseline = 'middle'
    const box = stage()
    if (wide) {
      ctx.textAlign = 'left'
      ctx.fillText('←  Chengalpattu', 32, box.y + box.h - 6)
      ctx.textAlign = 'right'
      ctx.fillText('Tambaram  →', width - 32, box.y + box.h - 6)
    } else {
      ctx.textAlign = 'left'
      ctx.fillText('↑ Tambaram', 16, box.y - 34)
      ctx.fillText('↓ Chengalpattu', 16, box.y + box.h - 4)
    }
    ctx.restore()
  }
  function board(share) {
    const winner = best()
    const settled = share.A1 >= 1 && share.A2 >= 1
    for (const unit of ['A1', 'A2']) {
      const r = routes[unit + side]
      const row = q('[data-unit-row="' + unit + '"]')
      const idle = share[unit] <= 0
      row.querySelector('[data-away]').textContent = whole(direct(unit)) + ' m away'
      row.querySelector('[data-m]').textContent = idle ? '–' : whole(r.metres * share[unit])
      row.querySelector('[data-s]').textContent = idle ? '–' : whole(r.seconds * share[unit])
      row.classList.toggle('wins', settled && unit === winner)
      row.querySelector('[data-verdict]').textContent = settled ? (unit === winner ? 'Arrives first' : 'Long way round') : ''
    }
  }
  function say(line, sub) {
    const h = q('#story-line')
    if (h.textContent !== line) h.textContent = line
    const p = q('#story-sub')
    if (p.textContent !== sub) p.textContent = sub
  }
  const copy = {
    S1: () => [
      'U2 gets there first.',
      'It started ' + whole(direct('A2')) + ' m away, on the same side as the crash. U1 was nearer, across the divider.',
    ],
    S2: () => [
      'Now it is U1.',
      'Same road, same two ambulances. The crash moved about 12 metres, across the divider, and the answer reversed.',
    ],
  }
  function finish() {
    cancelAnimationFrame(frame)
    phase = 'done'
    const share = { A1: 1, A2: 1 }
    say(...copy[side]())
    root.classList.add('is-done')
    board(share)
    cam = full()
    draw(share, 0)
    q('#story-skip').textContent = 'Replay'
  }
  function tick(now) {
    const t = now - started
    const share = { A1: 0, A2: 0 }
    const run = (unit, from) => clamp((t - from) / ((routes[unit + side].seconds / SCALE) * 1000))
    if (phase === 'flip') {
      share.A1 = run('A1', BEAT_MS)
      share.A2 = run('A2', BEAT_MS)
      cam = between(camFrom, full(), ease(clamp(t / BEAT_MS)))
      const lead = best()
      say(
        share[lead] >= 1 ? (lead === 'A1' ? 'U1 is already there.' : 'U2 is already there.') : 'Other side of the divider.',
        share[lead] >= 1 ? 'The other ambulance still has to go the long way round.' : 'Same ambulances. Same clock.',
      )
      board(share)
      draw(share, 0)
      if (share.A1 >= 1 && share.A2 >= 1) return finish()
    } else {
      const long = (routes.A1S1.seconds / SCALE) * 1000
      const second = INTRO_MS + long + PAUSE_MS
      share.A1 = run('A1', INTRO_MS)
      share.A2 = run('A2', second)
      phase = t < INTRO_MS ? 'intro' : 'play'
      cam = between(close(), full(), ease(clamp((t - INTRO_MS + 250) / 1500)))
      if (t < INTRO_MS) say('77 metres away.', 'An ambulance is this close to a crash on GST Road. But there is a divider.')
      else if (share.A1 < 1) say('77 metres away.', 'U1 must drive to the next turn and come back.')
      else if (t < second) say('3 kilometres to drive.', 'Now the ambulance that looked seven times farther away.')
      else say('3 kilometres to drive.', 'U2 is on the right side of the road.')
      board(share)
      draw(share, share.A1 > 0 ? 0 : ease(clamp((t - 300) / 800)))
      if (share.A2 >= 1 && t > second + (routes.A2S1.seconds / SCALE) * 1000 + BEAT_MS) return finish()
    }
    frame = requestAnimationFrame(tick)
  }
  function size() {
    const box = root.getBoundingClientRect()
    if (!box.width) return
    width = box.width
    height = box.height
    wide = width > 760
    const ratio = window.devicePixelRatio || 1
    canvas.width = Math.round(width * ratio)
    canvas.height = Math.round(height * ratio)
    build()
    cam = full()
  }
  function play() {
    cancelAnimationFrame(frame)
    setSide('S1')
    size()
    if (motion.matches) return finish()
    root.classList.remove('is-done')
    q('#story-skip').textContent = 'Skip animation'
    phase = 'intro'
    started = performance.now()
    frame = requestAnimationFrame(tick)
  }
  function setSide(next) {
    side = next
    root.querySelectorAll('[data-story-side]').forEach((b) => {
      b.setAttribute('aria-pressed', String(b.dataset.storySide === side))
    })
  }
  function flip(next) {
    if (next === side && phase === 'done') return
    cancelAnimationFrame(frame)
    setSide(next)
    if (motion.matches) return finish()
    root.classList.remove('is-done')
    q('#story-skip').textContent = 'Skip animation'
    camFrom = cam
    phase = 'flip'
    started = performance.now()
    frame = requestAnimationFrame(tick)
  }

  q('#story-skip').onclick = () => (phase === 'done' ? play() : finish())
  root.querySelectorAll('[data-story-side]').forEach((b) => (b.onclick = () => flip(b.dataset.storySide)))
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && active && phase !== 'done') finish()
  })
  q('#story-scale').textContent = 'Time shown at ' + SCALE + '×, at even speed'
  window.addEventListener('resize', () => {
    if (!active) return
    size()
    if (phase === 'done') finish()
  })
  return {
    show() {
      if (active) return
      active = true
      play()
    },
    hide() {
      active = false
      cancelAnimationFrame(frame)
      phase = 'idle'
    },
  }
}
