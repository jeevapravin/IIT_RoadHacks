// Optional local acceptance test. Starts its own loopback server and disposable DB.
const { spawn, spawnSync } = require('node:child_process')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const assert = require('node:assert/strict')
const { once } = require('node:events')
const { setTimeout: delay } = require('node:timers/promises')
const root = path.resolve(__dirname, '..')

// playwright or playwright-core, from PLAYWRIGHT_DIR, the repo, NODE_PATH or the Codex runtime.
// PLAYWRIGHT_DIR may be the install folder, its node_modules, or the package itself.
function loadPlaywright() {
  const dir = process.env.PLAYWRIGHT_DIR && path.resolve(process.env.PLAYWRIGHT_DIR)
  if (dir && /^playwright(-core)?$/.test(path.basename(dir)) && fs.existsSync(path.join(dir, 'package.json')))
    return require(dir)
  const paths = [
    ...(dir ? [dir, path.dirname(dir)] : []),
    root,
    ...(process.env.NODE_PATH || '').split(path.delimiter).filter(Boolean),
    path.join(os.homedir(), '.cache/codex-runtimes/codex-primary-runtime/dependencies/node'),
  ]
  for (const base of paths) {
    for (const name of ['playwright', 'playwright-core']) {
      let found
      try {
        found = require.resolve(name, { paths: [base] })
      } catch {
        continue
      }
      return require(found)
    }
  }
  throw new Error('Playwright not found. Run "npm i playwright-core" in any folder and set PLAYWRIGHT_DIR to it.')
}

// First interpreter that can import the server's dependencies.
function findPython() {
  const usable = (exe) =>
    spawnSync(exe, ['-c', 'import fastapi, uvicorn'], { cwd: root, stdio: 'ignore' }).status === 0
  const explicit = process.env.TRAUMALINK_PYTHON
  if (explicit) {
    assert(usable(explicit), 'TRAUMALINK_PYTHON cannot import fastapi and uvicorn: ' + explicit)
    return explicit
  }
  const venv = ['.venv/Scripts/python.exe', '.venv/bin/python'].map((p) => path.join(root, p)).filter((p) => fs.existsSync(p))
  const found = [...venv, 'python', 'python3'].find(usable)
  assert(found, 'No Python with the packages in requirements.txt. Create .venv or set TRAUMALINK_PYTHON.')
  return found
}

function hasChrome() {
  const win = ['PROGRAMFILES', 'PROGRAMFILES(X86)', 'LOCALAPPDATA']
    .filter((key) => process.env[key])
    .map((key) => path.join(process.env[key], 'Google/Chrome/Application/chrome.exe'))
  const files = {
    win32: win,
    darwin: ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'],
    linux: ['/opt/google/chrome/chrome'],
  }
  return (files[process.platform] || []).some((file) => fs.existsSync(file))
}

async function exercise(browser, base, dir) {
  const errors = []
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  const mobile = await browser.newContext({
    viewport: { width: 390, height: 844 },
    isMobile: true,
    hasTouch: true,
  })
  async function open(role, ctx = context) {
    const page = await ctx.newPage()
    page.setDefaultTimeout(15000)
    page.on('pageerror', (e) => errors.push(e.message))
    page.on('console', (m) => {
      if (m.type() === 'error' && !m.location().url.startsWith('https://tile.openstreetmap.org/'))
        errors.push(m.text())
    })
    await page.goto(base + '/#' + role, { waitUntil: 'domcontentloaded' })
    await page.locator('#role-content h2').waitFor()
    return page
  }
  const [c, r, a, h] = await Promise.all([
    open('control'),
    open('citizen'),
    open('crew'),
    open('hospital', mobile),
  ])
  const click = (page, action) => page.locator('[data-act="' + action + '"]').click()
  const shows = (page, selector, text) => page.locator(selector).filter({ hasText: text }).first().waitFor()
  const capture = async (page, file) => {
    await page
      .waitForFunction(
        () => Array.from(document.querySelectorAll('.leaflet-tile')).every((img) => img.complete),
        null,
        { timeout: 6000 },
      )
      .catch(() => {})
    await page.evaluate(() => window.scrollTo(0, 0))
    assert(
      await page.evaluate(
        () =>
          document.documentElement.scrollWidth <= innerWidth &&
          [...document.querySelectorAll('.panel, .metric, #nav, .controls')].every(
            (el) => el.scrollWidth <= el.clientWidth + 1,
          ),
      ),
      file + ' horizontal overflow',
    )
    await page.screenshot({ path: path.join(dir, file), animations: 'disabled' })
  }
  await click(r, 'new')
  await c.locator('#scene').waitFor()
  assert.equal(await c.locator('[data-act=plan]').count(), 0)
  assert.equal(await c.locator('#scene').inputValue(), '')
  assert.equal(await c.locator('[data-act=locate]').count(), 0)
  await c.locator('[data-side="S1"]').click()
  await click(c, 'locate')
  await shows(c, '.rec-value', 'U2 → R2')
  await c.selectOption('#scene', 'S2')
  assert.equal(await c.locator('[data-act=plan]').count(), 0)
  await click(c, 'locate')
  await shows(c, '.rec-value', 'U1 → R3')
  await c.selectOption('#scene', 'S1')
  await click(c, 'locate')
  await shows(c, '.rec-value', 'U2 → R2')
  const comparison = await c.locator('#role-content').innerText()
  for (const value of [
    '77.4 m',
    '3000.6 m',
    '197.3 s',
    '541.4 m',
    '539.2 m',
    '51.2 s',
    '414.4 s',
    '268.3 s',
    '146.1 s',
    'CT not declared',
  ])
    assert(comparison.includes(value), value)
  assert.equal(await c.locator('.leaflet-overlay-pane path').count(), 3)
  await capture(c, 'control-desktop.png')
  await click(c, 'plan')
  await shows(h, '.rec-head', 'INCOMING')
  await capture(h, 'hospital-mobile.png')
  await click(a, 'advance')
  await shows(h, '#summary', 'EN ROUTE')
  await h.locator('[data-accept="0"]').click()
  await shows(c, '.rec-value', 'U2 → R3 · 408.8 s')
  await click(c, 'plan')
  await h.selectOption('#receiver', 'H2')
  await h.locator('[data-accept="1"]').click()
  await shows(a, '#role-content .pill', /^CONFIRMED$/)
  for (const label of ['Arrive at scene', 'Begin transport', 'Arrive at receiver']) {
    await a.getByRole('button', { name: label, exact: true }).click()
  }
  await click(h, 'handover')
  await shows(c, '#summary', 'HANDOVER COMPLETE')
  const download = c.waitForEvent('download')
  await c.locator('#export').click()
  const file = path.join(dir, 'browser-evidence.json')
  await (await download).saveAs(file)
  const { state } = JSON.parse(fs.readFileSync(file))
  assert.equal(state.incident.status, 'HANDED_OVER')
  assert(!state.units.some((u) => u.busy) && !state.receivers.some((x) => x.occupied))
  assert.equal(state.events.length, 13)
  for (const page of [c, r, a, h]) {
    assert.equal(await page.locator('#alert').textContent(), '')
    await shows(page, '#net', 'Local server')
  }
  assert.deepEqual(errors, [])
  for (const name of ['control-desktop.png', 'hospital-mobile.png', 'browser-evidence.json']) {
    fs.copyFileSync(path.join(dir, name), path.join(root, 'docs', name))
  }
  console.log('Four browser tabs passed. Inspect the two PNGs and browser-evidence.json in docs/.')
}
async function run() {
  let browser, server
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'traumalink-'))
  try {
    const python = findPython()
    browser = await loadPlaywright().chromium.launch(hasChrome() ? { channel: 'chrome' } : {})
    server = spawn(
      python,
      ['-m', 'uvicorn', 'backend.main:app', '--host', '127.0.0.1', '--port', '0', '--no-access-log'],
      {
        cwd: root,
        env: { ...process.env, TRAUMALINK_DB: path.join(dir, 'browser.sqlite3') },
        stdio: ['ignore', 'ignore', 'pipe'],
      },
    )
    let logs = ''
    server.stderr.on('data', (part) => (logs += part))
    server.on('error', (err) => (logs += err.message))
    for (let i = 0; i < 150 && !logs.includes('Uvicorn running on') && server.exitCode === null; i++)
      await delay(100)
    const base = logs.match(/http:\/\/127\.0\.0\.1:\d+/)?.[0]
    assert(base, logs || 'Local server did not start')
    await exercise(browser, base, dir)
  } finally {
    if (browser) await browser.close()
    if (server?.pid && server.exitCode === null) {
      const stopped = once(server, 'exit')
      server.kill('SIGTERM')
      await stopped
    }
    // Windows can hold the SQLite files briefly after the server exits.
    fs.rmSync(dir, { recursive: true, force: true, maxRetries: 20, retryDelay: 200 })
  }
}
run().catch((err) => {
  console.error(err)
  process.exitCode = 1
})
