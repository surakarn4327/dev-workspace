#pragma once

// Control page served at "/". Colours and fonts are defined once in :root (see style.md).
static const char INDEX_HTML[] PROGMEM = R"HTML(<!doctype html>
<html lang="th">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>esp-midi</title>
<style>
:root {
  --bg: #12151c;
  --panel: #1c212b;
  --line: #2c3341;
  --text: #e8ecf3;
  --muted: #8b95a7;
  --accent: #3d8bfd;
  --ok: #2fbf71;
  --warn: #f0a92e;
  --bad: #e5484d;
  --font: system-ui, "Segoe UI", "Noto Sans Thai", sans-serif;
  --mono: ui-monospace, Consolas, monospace;
}
* { box-sizing: border-box; }
body { margin: 0; padding: 16px; background: var(--bg); color: var(--text); font: 16px/1.5 var(--font); }
main { max-width: 520px; margin: 0 auto; display: grid; gap: 12px; }
section { background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 14px; }
h1 { font-size: 20px; margin: 0; }
h2 { font-size: 14px; margin: 0 0 8px; color: var(--muted); font-weight: 600; }
.status { display: flex; align-items: center; gap: 8px; }
.dot { width: 12px; height: 12px; border-radius: 50%; background: var(--warn); flex: none; }
.dot.ok { background: var(--ok); }
.dot.bad { background: var(--bad); }
.patch { font-size: 64px; font-weight: 700; text-align: center; line-height: 1.1; font-variant-numeric: tabular-nums; }
.row { display: flex; gap: 8px; }
.row > * { flex: 1; }
button { font: inherit; font-weight: 600; color: var(--text); background: var(--line); border: 0; border-radius: 10px; padding: 14px 10px; cursor: pointer; }
button.primary { background: var(--accent); }
button:active { transform: scale(0.97); }
input { font: inherit; color: var(--text); background: var(--bg); border: 1px solid var(--line); border-radius: 10px; padding: 12px 10px; width: 100%; min-width: 0; }
label { font-size: 13px; color: var(--muted); display: grid; gap: 4px; }
.small { font-size: 13px; color: var(--muted); }
pre { font: 12px/1.4 var(--mono); margin: 0; white-space: pre-wrap; word-break: break-all; max-height: 260px; overflow-y: auto; }
details summary { cursor: pointer; color: var(--muted); font-size: 13px; }
</style>
</head>
<body>
<main>
  <section>
    <div class="status"><span class="dot" id="dot"></span><h1 id="state">กำลังเชื่อมต่อ…</h1></div>
    <div class="small" id="device"></div>
  </section>

  <section>
    <h2>Patch</h2>
    <div class="patch" id="patch">--</div>
    <div class="row">
      <button onclick="api('patch?d=-1')">◀ ก่อนหน้า</button>
      <button class="primary" onclick="api('patch?d=1')">ถัดไป ▶</button>
    </div>
    <div class="row" style="margin-top:8px">
      <input id="pnum" type="number" min="0" max="99" placeholder="เลข Patch 0–99">
      <button onclick="api('select?n=' + val('pnum'))">เลือก</button>
    </div>
  </section>

  <section>
    <button style="width:100%" onclick="api('tap')">Tap Tempo</button>
  </section>

  <section>
    <h2>ส่งคำสั่ง MIDI เอง</h2>
    <div class="row">
      <label>CC<input id="ccn" type="number" min="0" max="127" value="0"></label>
      <label>ค่า<input id="ccv" type="number" min="0" max="127" value="0"></label>
      <button style="align-self:end" onclick="api('cc?c=' + val('ccn') + '&v=' + val('ccv'))">ส่ง CC</button>
    </div>
    <div class="row" style="margin-top:8px">
      <label>MIDI Channel<input id="ch" type="number" min="1" max="16"></label>
      <button style="align-self:end" onclick="api('channel?ch=' + val('ch'))">ตั้งค่า</button>
    </div>
  </section>

  <section>
    <div class="row" style="margin-bottom:8px">
      <h2 style="margin:0;align-self:center">บันทึก</h2>
      <button onclick="api('rescan')">ค้นหา GP-50 ใหม่</button>
    </div>
    <pre id="log"></pre>
    <details style="margin-top:8px"><summary>อุปกรณ์ที่พบ / Service</summary><pre id="scan"></pre></details>
  </section>
</main>
<script>
const STATES = {
  idle: ['ยังไม่ได้เชื่อมต่อ', ''],
  scanning: ['กำลังค้นหา GP-50…', ''],
  connecting: ['กำลังเชื่อมต่อ…', ''],
  connected: ['เชื่อมต่อ GP-50 แล้ว', 'ok'],
  no_midi_service: ['เชื่อมต่อได้ แต่ไม่พบ Bluetooth MIDI', 'bad'],
};
const $ = id => document.getElementById(id);
const val = id => $(id).value;
let chSet = false;

async function api(path) {
  try { await fetch('/api/' + path, { method: 'POST' }); } catch (e) {}
  refresh();
}

async function refresh() {
  try {
    const res = await fetch('/api/status');
    if (!res.ok) throw new Error('status ' + res.status);  // bridge up but ESP32 not answering
    const s = await res.json();
    const [text, cls] = STATES[s.state] || [s.state, ''];
    $('state').textContent = text;
    $('dot').className = 'dot ' + cls;
    $('device').textContent = s.device ? 'อุปกรณ์: ' + s.device : '';
    $('patch').textContent = String(s.patch).padStart(2, '0');
    if (!chSet) { $('ch').value = s.channel; chSet = true; }
    const log = $('log');
    const atBottom = log.scrollTop + log.clientHeight >= log.scrollHeight - 4;
    log.textContent = s.log.join('\n');
    if (atBottom) log.scrollTop = log.scrollHeight;
    $('scan').textContent = 'Scan: ' + (s.scan || '-') + '\n\nServices: ' + (s.services || '-');
  } catch (e) {
    $('state').textContent = 'ติดต่อ ESP32 ไม่ได้';
    $('dot').className = 'dot bad';
  }
}
refresh();
setInterval(refresh, 1000);
</script>
</body>
</html>
)HTML";
