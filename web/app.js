const $ = (id) => document.getElementById(id)
const esc = (x) =>
  String(x ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  )
const seconds = (n) => (n == null ? '—' : n.toFixed(1) + ' s')
const meters = (n) => (n == null ? '—' : n.toFixed(1) + ' m')
const code = (id) => ({ A1: 'U1', A2: 'U2', H0: 'R1', H1: 'R2', H2: 'R3' })[id] || id
const display = (msg) => String(msg).replace(/\b(A[12]|H[012])\b/g, code)
const clock = (t) => new Date(t * 1000).toLocaleTimeString('en-GB', { hour12: false })
const caseLabel = (id) => 'TL-' + String(id).padStart(3, '0')
const elapsed = (t) => {
  const n = Math.max(0, Math.floor(state.now - t))
  return Math.floor(n / 60) + 'm ' + (n % 60) + 's ago'
}
const label = (x) => String(x || '—').replaceAll('_', ' ')
const api = async (path, body) => {
  let r = await fetch('/api' + path, {
    signal: AbortSignal.timeout(8000),
    ...(body === undefined
      ? {}
      : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
  })
  if (!r.ok) {
    let j = await r.json().catch(() => ({}))
    throw Object.assign(
      new Error(typeof j.detail === 'string' ? j.detail : 'Request failed (' + r.status + ')'),
      { status: r.status },
    )
  }
  return r.json()
}
let fixture,
  state,
  caseId = null,
  role = location.hash.slice(1) || 'control',
  map,
  layers,
  routeKey = '',
  crew = 'A2',
  receiver = 'H1',
  locationChoice = 'S1',
  serviceChoice = 'CT',
  offline = false,
  busy = false,
  revision = 0,
  editing = null,
  streaming = false
if (!['control', 'citizen', 'crew', 'hospital'].includes(role)) role = 'control'
const roleLabels = {
  control: ['Response desk', 'Choose the accessible responder and coordinate receiving readiness.'],
  citizen: ['Report an incident', 'Submit a controlled exercise; a dispatcher confirms the access point.'],
  crew: [
    'Ambulance operations',
    'Update crew status. Treat destination readiness as a separate confirmation.',
  ],
  hospital: [
    'Receiving department',
    'Manage declared exercise capability, readiness and case acknowledgement.',
  ],
}
function alertText(msg = '') {
  $('alert').textContent = msg
}
function net(on) {
  offline = !on
  $('dot').classList.toggle('connected', on)
  $('net').textContent = on ? (streaming ? 'Local server' : 'Local polling') : 'Offline · stale'
  $('offline').hidden = on
  lockControls()
}
function lockControls() {
  document
    .querySelectorAll('button[data-act],#newcase,#case,#scene,#service,#crew,#receiver')
    .forEach((el) => {
      el.disabled = busy || offline
    })
  $('pending').hidden = !busy
}
function pill(t, c = '') {
  return '<span class="pill ' + c + '">' + esc(t) + '</span>'
}
function metric(k, v, s, good = false) {
  return (
    '<div class="metric ' +
    (good ? 'good' : '') +
    '"><span>' +
    esc(k) +
    '</span><b>' +
    esc(v) +
    '</b><small>' +
    esc(s) +
    '</small></div>'
  )
}
function titleBlock(t, d) {
  return '<h2>' + esc(t) + '</h2><p class="section-note">' + esc(d) + '</p>'
}
function btn(text, act, klass = 'primary', data = '') {
  return '<button class="' + klass + '" data-act="' + act + '" ' + data + '>' + esc(text) + '</button>'
}
async function refresh(force = false) {
  if ((busy || refresh.pending) && !force) return
  refresh.pending = true
  const ticket = ++revision
  try {
    const next = await api('/state' + (caseId ? '?incident_id=' + caseId : ''))
    if (ticket !== revision) return
    const r = next.incident
    if (editing !== String(r?.id) + ':' + r?.version) {
      locationChoice = r?.scene || 'S1'
      serviceChoice = r?.service || 'CT'
      editing = String(r?.id) + ':' + r?.version
    }
    state = next
    caseId = r?.id || null
    busy = false
    net(true)
    render()
  } catch (e) {
    if (ticket !== revision) return
    busy = false
    if (e.status === 404 && caseId) {
      caseId = null
      editing = null
      alertText('That incident is no longer present. Select a current exercise.')
      return refresh(true)
    }
    net(false)
    if (e.name !== 'TimeoutError' && e.message !== 'Failed to fetch') alertText(e.message)
  } finally {
    if (ticket === revision) refresh.pending = false
  }
}
function setContent(id, html) {
  const el = $(id)
  if (el._html === html) return
  const active = document.activeElement
  const focus = el.contains(active)
  el.innerHTML = html
  el._html = html
  if (focus) {
    const match = [...el.querySelectorAll('button,select')].find((t) =>
      active.id
        ? t.id === active.id
        : t.dataset.act === active.dataset.act && t.textContent === active.textContent,
    )
    ;(match || el.querySelector('button,select') || el).focus({ preventScroll: true })
  }
}
function render() {
  if (!state) return
  const r = state.incident,
    b = state.baseline
  const dirty = r?.status === 'LOCATED' && (locationChoice !== r.scene || serviceChoice !== r.service)
  const p = dirty ? null : state.recommended
  const target = r?.receiver || r?.offer
  const inTransit = ['TRANSPORTING', 'ARRIVED'].includes(r?.status)
  const review = ['REVIEW REQUIRED', 'OFFER EXPIRED'].includes(r?.commitment_state)
  const closed = r?.status === 'HANDED_OVER'
  const journey =
    p ||
    (!dirty &&
      target &&
      !r.offer_issue && {
        unit: r.unit,
        receiver: target,
        access_s: fixture.routes[r.unit + '-' + r.scene]?.duration_s,
        transport_s: fixture.routes[r.scene + '-' + target]?.duration_s,
      })
  const total =
    journey?.access_s != null && journey.transport_s != null ? journey.access_s + journey.transport_s : null
  $('title').textContent = roleLabels[role][0]
  $('subtitle').textContent = roleLabels[role][1]
  document.title = 'TraumaLink | ' + roleLabels[role][0]
  document.querySelectorAll('nav button').forEach((el) => {
    el.classList.toggle('selected', el.dataset.role === role)
    el.setAttribute('aria-pressed', String(el.dataset.role === role))
  })
  setContent(
    'case',
    state.incidents.length
      ? state.incidents
          .map(
            (v) =>
              '<option value="' + v.id + '">' + caseLabel(v.id) + ' · ' + esc(label(v.status)) + '</option>',
          )
          .join('')
      : '<option>No incident</option>',
  )
  if (caseId) $('case').value = String(caseId)
  $('summary').innerHTML =
    metric(
      'Incident',
      label(r?.status),
      r ? caseLabel(r.id) + ' · ' + elapsed(r.created) : 'Start a local exercise',
    ) +
    metric(
      p ? 'Recommended approach' : 'Unit approach',
      seconds(journey?.access_s),
      journey
        ? code(journey.unit) + ' · cached OSRM'
        : r?.unit
          ? code(r.unit) + ' assigned'
          : r?.scene && !dirty
            ? 'Manual review'
            : 'Confirm access and service',
      !!p,
    ) +
    metric(
      'Estimated driving',
      seconds(total),
      journey ? code(journey.unit) + ' → ' + code(journey.receiver) + ' · both legs' : 'No scored journey',
      !!p,
    ) +
    metric(
      'Receiving status',
      label(r?.commitment_state),
      target
        ? code(target) +
            (r.lease_until
              ? ' · hold until ' + clock(r.lease_until)
              : r.offer_until
                ? ' · offer until ' + clock(r.offer_until)
                : '')
        : 'No receiving slot held',
    )
  let warning = review
    ? inTransit
      ? 'Human review required during transport. No automatic diversion.'
      : (r.offer_issue || 'Receiving confirmation needs review') + '. Review the next offer.'
    : ''
  if (warning) warning += ' Continue crew response independently. Use authorized manual coordination.'
  $('review').textContent = warning
  let content = ''
  if (role === 'citizen') {
    content =
      titleBlock(
        'Incident report',
        'We use two pre-captured access hypotheses at Vandalur. No personal or clinical information is collected.',
      ) +
      '<div class="notice">The dispatcher must confirm the access point and requested service before ranking.</div>' +
      btn('Report test incident', 'new') +
      (r
        ? '<div class="resource" style="margin-top:16px"><b>TL-' +
          String(r.id).padStart(3, '0') +
          '</b><p>' +
          esc(label(r.status)) +
          '</p>' +
          pill(r.scene ? 'Access ' + r.scene : 'Awaiting access confirmation', r.scene ? 'ok' : 'warn') +
          '</div>'
        : '')
  } else if (role === 'control') {
    content = titleBlock(
      'Dispatch decision',
      'Use the operator-confirmed access point and exercise service requirement.',
    )
    if (!r)
      content +=
        '<div class="empty">Start an exercise to compare route options.</div>' + btn('Create exercise', 'new')
    else if (['REPORTED', 'LOCATED'].includes(r.status)) {
      content +=
        '<div class="inputs"><div class="field"><label for="scene">Operator access</label><select id="scene"><option value="S1" ' +
        (locationChoice === 'S1' ? 'selected' : '') +
        '>S1 · Access A</option><option value="S2" ' +
        (locationChoice === 'S2' ? 'selected' : '') +
        '>S2 · Opposite side</option></select></div>' +
        '<div class="field"><label for="service">Requested service</label><select id="service"><option value="CT" ' +
        (serviceChoice === 'CT' ? 'selected' : '') +
        '>CT support</option><option value="TRAUMA" ' +
        (serviceChoice === 'TRAUMA' ? 'selected' : '') +
        '>General trauma</option></select></div></div>'
      if (!r.scene || dirty)
        content +=
          '<div class="notice warn">Access or service unconfirmed. Ranking is paused.</div>' +
          btn('Confirm access and service', 'locate')
    }
    if (r?.scene && !dirty) {
      if (closed)
        content +=
          '<div class="notice">Handover complete. The exercise unit and receiving slot are free.</div>'
      else if (!p && target && !review)
        content +=
          '<div class="resource"><b>' +
          code(r.unit) +
          ' → ' +
          code(target) +
          '</b><p>' +
          esc(r.commitment_state) +
          ' · ' +
          r.scene +
          ' · ' +
          r.service +
          '</p></div>'
      if (r.rejected.length && !closed)
        content +=
          '<div class="notice warn">' +
          r.rejected.map(code).join(', ') +
          ' declined this case. ' +
          code(r.unit) +
          ' remains assigned.</div>'
      if (p) {
        const compare = (v, caption) =>
          '<div class="compare"><small>' +
          code(v.unit) +
          ' · ' +
          caption +
          '</small><strong>' +
          seconds(v.access_s) +
          '</strong><small>' +
          meters(v.access_m) +
          ' direct<br>' +
          meters(fixture.routes[v.unit + '-' + r.scene]?.distance_m) +
          ' by road</small></div>'
        const other = state.pairs.find((v) => v.unit !== p.unit && v.receiver === p.receiver)
        content +=
          '<div class="comparison">' +
          compare(other, other.unit === b.unit ? 'Nearest unit' : 'Other unit') +
          compare(p, r.unit ? 'Retained unit' : 'Recommended') +
          '</div>'
        const delta = other.eligible ? Math.round((other.drive_s - p.drive_s) * 10) / 10 : 0
        content +=
          '<div class="rec-card"><div class="rec-head">ELIGIBLE PAIR' +
          pill('Needs approval', 'ok') +
          '</div><div class="rec-value">' +
          code(p.unit) +
          ' → ' +
          code(p.receiver) +
          ' · ' +
          seconds(p.drive_s) +
          '</div>' +
          '<p>' +
          r.scene +
          ' · ' +
          r.service +
          ' declared · ' +
          seconds(p.access_s) +
          ' to scene + ' +
          seconds(p.transport_s) +
          ' to receiver</p>' +
          (delta > 0
            ? '<p>' +
              seconds(delta) +
              ' less driving than ' +
              code(other.unit) +
              ' → ' +
              code(other.receiver) +
              ' (' +
              seconds(other.drive_s) +
              ').</p>'
            : '') +
          btn(
            r.unit
              ? 'Send new offer to ' + code(p.receiver)
              : 'Assign ' + code(p.unit) + ' & offer to ' + code(p.receiver),
            'plan',
            'primary',
            'data-unit="' + p.unit + '" data-receiver="' + p.receiver + '"',
          ) +
          '</div>'
      } else if (!closed && !inTransit && (!target || review))
        content +=
          '<div class="notice warn">No eligible pair. Escalate for manual review. Keep the required service.</div>'
      if (state.pairs.length) {
        content +=
          '<h3>Candidate pairs · cached driving estimates</h3><table><thead><tr><th>Pair</th><th>Drive</th><th>Exercise eligibility</th></tr></thead><tbody>' +
          state.pairs
            .map(
              (v) =>
                '<tr><td>' +
                code(v.unit) +
                ' / ' +
                code(v.receiver) +
                '</td><td>' +
                seconds(v.drive_s) +
                '</td><td>' +
                pill(v.eligible ? 'Eligible' : 'Excluded', v.eligible ? 'ok' : 'warn') +
                (v.reasons.length
                  ? '<small>' + esc(v.reasons.join(' · ').replace('Required service', r.service)) + '</small>'
                  : '') +
                '</td></tr>',
            )
            .join('') +
          '</tbody></table>'
      }
    }
  } else if (role === 'crew') {
    content =
      titleBlock(
        'Crew status',
        'Each action writes a real timestamped event. No route instruction is provided for a real ambulance.',
      ) +
      '<div class="field"><label for="crew">Exercise unit</label><select id="crew">' +
      state.units
        .map(
          (v) =>
            '<option value="' +
            v.id +
            '" ' +
            (crew === v.id ? 'selected' : '') +
            '>' +
            code(v.id) +
            ' · ' +
            esc(v.label) +
            '</option>',
        )
        .join('') +
      '</select></div>'
    if (r?.unit === crew && !closed) {
      content +=
        '<div class="resource"><b>Assigned TL-' +
        String(r.id).padStart(3, '0') +
        '</b><p>' +
        esc(label(r.status)) +
        ' · ' +
        esc(r.scene) +
        ' · ' +
        (target ? code(target) : 'No receiver') +
        '</p>' +
        pill(r.commitment_state, r.commitment_state === 'CONFIRMED' ? 'ok' : 'warn') +
        '</div>'
      const next = {
        ASSIGNED: 'Accept & depart',
        EN_ROUTE: 'Arrive at scene',
        ON_SCENE: 'Begin transport',
        TRANSPORTING: 'Arrive at receiver',
      }[r.status]
      if (next) content += '<div class="button-row">' + btn(next, 'advance') + '</div>'
      content +=
        '<div class="notice">Digital confirmation never replaces clinical judgment or official communication. If unconfirmed, use authorized manual coordination.</div>'
    } else content += '<div class="empty">No assignment for this unit on the selected incident.</div>'
  } else {
    content =
      titleBlock(
        'Hospital reception',
        'Declared services and logical capacity belong to the exercise only. No actual facility or bed availability is asserted.',
      ) +
      '<div class="field"><label for="receiver">Exercise receiver</label><select id="receiver">' +
      state.receivers
        .map(
          (v) =>
            '<option value="' +
            v.id +
            '" ' +
            (receiver === v.id ? 'selected' : '') +
            '>' +
            code(v.id) +
            ' · ' +
            esc(v.label) +
            '</option>',
        )
        .join('') +
      '</select></div>'
    const h = state.receivers.find((v) => v.id === receiver)
    const resource =
      '<div class="resource"><div class="row"><b>' +
      esc(h.label) +
      '</b>' +
      pill(
        h.ready && h.fresh ? 'Ready (exercise)' : 'Unavailable / stale',
        h.ready && h.fresh ? 'ok' : 'warn',
      ) +
      '</div><p>Updated ' +
      clock(h.updated) +
      ' local · Services ' +
      esc(h.capabilities.join(', ')) +
      '</p><p>' +
      esc(h.occupied ? 'Slot committed' : 'Uncommitted exercise slot') +
      '</p><div class="button-row">' +
      btn('Declare ready', 'ready', 'subtle', 'data-ready="1"') +
      btn('Unavailable', 'ready', 'danger', 'data-ready="0"') +
      '</div></div>'
    if (r?.offer === receiver && !r.offer_issue) {
      content +=
        '<div class="rec-card"><div class="rec-head">INCOMING PRE-ALERT</div><div class="rec-value">TL-' +
        String(r.id).padStart(3, '0') +
        '</div><p>Requested exercise service · ' +
        esc(r.service) +
        '</p><p>Unit ' +
        code(r.unit) +
        ' · ' +
        seconds(fixture.routes[r.scene + '-' + receiver]?.duration_s) +
        ' cached OSRM transport estimate</p>' +
        btn('Confirm receiving slot', 'respond', 'primary', 'data-accept="1"') +
        btn('Decline request', 'respond', 'danger', 'data-accept="0"') +
        '</div>'
    } else if (r?.offer === receiver)
      content += '<div class="notice warn">' + esc(r.offer_issue) + '. Operator review required.</div>'
    else if (r?.receiver === receiver && !closed) {
      content +=
        '<div class="rec-card"><div class="rec-head">RECEIVING COMMITMENT</div><div class="rec-value">' +
        esc(label(r.commitment_state)) +
        '</div><p>Time-limited commitment · confirm when stale</p>' +
        btn('Reconfirm slot', 'renew') +
        (r.status === 'ARRIVED' ? btn('Acknowledge handover', 'handover') : '') +
        '</div>'
    } else content += '<div class="empty">No incoming offer for this receiver.</div>'
    content += resource
  }
  setContent('role-content', content)
  lockControls()
  setContent(
    'events',
    state.events.length
      ? '<table><thead><tr><th>Time (local)</th><th>Actor</th><th>Event</th></tr></thead><tbody>' +
          state.events
            .map(
              (e) =>
                '<tr><td>' +
                clock(e.at) +
                '</td><td>' +
                esc(code(e.actor)) +
                '</td><td>' +
                esc(display(e.message)) +
                '</td></tr>',
            )
            .join('') +
          '</tbody></table>'
      : '<div class="empty" style="padding:18px">No exercise activity yet.</div>',
  )
  if (map) drawMap(dirty ? null : r, journey, dirty ? null : b)
}
function drawMap(r, p, b) {
  const k = JSON.stringify([r?.scene, r?.service, p?.unit, p?.receiver, b?.unit, r?.unit, r?.receiver])
  if (k === routeKey) return
  routeKey = k
  layers.clearLayers()
  const coords = (point) => [point.lat, point.lon]
  const line = (x, color, dash) => {
    if (!x) return
    L.polyline(
      x.geometry.map(([a, b]) => [b, a]),
      { color, weight: 5, opacity: 0.9, dashArray: dash },
    ).addTo(layers)
  }
  const selected = r?.scene
  if (b && p && b.unit !== p.unit) line(fixture.routes[b.unit + '-' + selected], '#d18b2b', '7 6')
  if (p) {
    line(fixture.routes[p.unit + '-' + selected], '#087d72')
    line(fixture.routes[selected + '-' + p.receiver], '#286399', '')
  } else if (r?.unit) line(fixture.routes[r.unit + '-' + selected], '#087d72')
  for (let [id, v] of Object.entries(fixture.pins)) {
    if (id.startsWith('S') && id !== selected) continue
    const type = id.startsWith('A') ? 'unit' : id.startsWith('H') ? 'receiver' : 'scene'
    const label = code(id)
    const icon = L.divIcon({
      className: 'map-pin ' + type,
      html: esc(label),
      iconSize: [28, 28],
      iconAnchor: type === 'unit' ? [28, 22] : [0, 14],
    })
    L.marker(coords(v), { icon, title: v.label })
      .addTo(layers)
      .bindTooltip(esc(v.label), { direction: 'top' })
  }
  map.fitBounds(layers.getBounds(), { padding: [36, 36], maxZoom: 16, animate: false })
  const times = Object.values(fixture.routes)
    .map((route) => route.captured_at)
    .sort()
  $('map-caption').textContent = selected
    ? 'Vandalur flyover · ' + selected + ' · ' + r.service
    : 'Vandalur flyover · access unconfirmed'
  $('map-foot').textContent =
    (times.length
      ? 'Cached OSRM · ' +
        new Date(times[0]).toLocaleDateString('en-GB', {
          day: 'numeric',
          month: 'short',
          year: 'numeric',
          timeZone: 'UTC',
        })
      : 'Route cache unavailable') + ' · © OpenStreetMap contributors · Exercise positions'
}
async function act(a, data) {
  if (busy || offline || !state) return
  const keyboardFocus = document.activeElement?.matches(':focus-visible')
  ++revision
  busy = true
  lockControls()
  alertText()
  try {
    let r = state.incident,
      i = r?.id
    if (a === 'new') {
      let j = await api('/incidents', {})
      caseId = j.id
      locationChoice = 'S1'
      serviceChoice = 'CT'
    } else if (a === 'locate')
      await api('/incidents/' + i + '/locate', {
        version: r.version,
        scene: locationChoice,
        service: serviceChoice,
      })
    else if (a === 'plan')
      await api('/incidents/' + i + '/plan', { version: r.version, unit: data.unit, receiver: data.receiver })
    else if (a === 'respond')
      await api('/incidents/' + i + '/respond', { version: r.version, receiver, accept: data.accept === '1' })
    else if (a === 'renew') await api('/incidents/' + i + '/renew', { version: r.version, receiver })
    else if (a === 'advance') await api('/incidents/' + i + '/advance', { version: r.version, unit: crew })
    else if (a === 'handover') await api('/incidents/' + i + '/handover', { version: r.version, receiver })
    else if (a === 'ready') await api('/receivers/' + receiver + '/ready', { ready: data.ready === '1' })
  } catch (e) {
    alertText(
      e.name === 'TimeoutError' || e instanceof TypeError
        ? 'Delivery unknown. Check the event log before retrying.'
        : e.message,
    )
  } finally {
    await refresh(true)
    if (keyboardFocus && !offline) {
      const next = $('role-content').querySelector(
        '[data-act="plan"],[data-act="advance"],#scene,#receiver,#crew,button',
      )
      ;(next || $('case')).focus({ preventScroll: true })
    }
  }
}
document.addEventListener('click', (e) => {
  const t = e.target.closest('button[data-act]')
  if (t) act(t.dataset.act, t.dataset)
})
document.addEventListener('change', async (e) => {
  const x = e.target
  if (x.id === 'case') {
    caseId = Number(x.value)
    alertText()
    busy = true
    lockControls()
    await refresh(true)
    if (!offline) x.focus({ preventScroll: true })
    return
  }
  if (x.id === 'scene') locationChoice = x.value
  else if (x.id === 'service') serviceChoice = x.value
  else if (x.id === 'crew') crew = x.value
  else if (x.id === 'receiver') receiver = x.value
  else return
  render()
})
$('nav').onclick = (e) => {
  const t = e.target.closest('[data-role]')
  if (t) location.hash = t.dataset.role
}
window.addEventListener('hashchange', () => {
  role = Object.hasOwn(roleLabels, location.hash.slice(1)) ? location.hash.slice(1) : 'control'
  alertText()
  render()
})
$('newcase').onclick = () => act('new', {})
$('fit').onclick = () => {
  if (layers?.getLayers().length)
    map.fitBounds(layers.getBounds(), { padding: [36, 36], maxZoom: 16, animate: false })
}
$('export').onclick = () => {
  if (!state) return
  let a = document.createElement('a')
  a.href = URL.createObjectURL(
    new Blob(
      [
        JSON.stringify(
          {
            mode: 'exercise only',
            labels: Object.fromEntries(Object.keys(fixture.pins).map((id) => [id, code(id)])),
            route_fixture: fixture,
            state,
          },
          null,
          2,
        ),
      ],
      { type: 'application/json' },
    ),
  )
  a.download = 'traumalink-evidence.json'
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
async function start() {
  try {
    fixture = await api('/routes')
  } catch (e) {
    net(false)
    setTimeout(start, 5000)
    return
  }
  if (window.L) {
    map = L.map('map', { scrollWheelZoom: false, zoomSnap: 0.25, attributionControl: true }).setView(
      [12.879, 80.08],
      13,
    )
    const tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    })
    tiles.on('tileerror', () => {
      $('tile-status').hidden = false
    })
    tiles.addTo(map)
    layers = L.featureGroup().addTo(map)
  } else alertText('Local map library unavailable. Check the route table.')
  await refresh()
  setInterval(refresh, 5000)
  window.addEventListener('offline', () => {
    net(false)
  })
  window.addEventListener('online', () => refresh())
  if (window.EventSource) {
    const sse = new EventSource('/api/stream')
    sse.onmessage = () => {
      streaming = true
      refresh()
    }
    sse.onerror = () => {
      streaming = false
      refresh()
    }
  }
}
start()
