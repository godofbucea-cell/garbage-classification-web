"""Interactive local web reviewer for YOLO dataset annotations.
Draws all bounding boxes + class labels on every flagged image,
persists user decisions to JSON, and applies decisions to runs/clean_data_v1.
"""
import csv
import json
import mimetypes
import shutil
import threading
from collections import Counter
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
DATA_ROOT = ROOT / 'runs/clean_data_v1'
AUDIT_DIR = ROOT / 'runs/audit_v1'
DECISIONS_PATH = AUDIT_DIR / 'review_decisions.json'
LOG_PATH = ROOT.parent / '升级记录/数据清洗与训练优化日志.md'

NAMES = ['youhai', 'khs', 'chuyu', 'qita']
CN_NAMES = ['有害', '可回收', '厨余', '其他']
COLORS = ['#ff3b30', '#007aff', '#34c759', '#ff9500']

LOCK = threading.Lock()


def load_items():
    """Collect every image in clean_data_v1 that has at least one box with area > 0.95."""
    items = []
    for split in ('train', 'val'):
        img_dir = DATA_ROOT / split / 'images'
        lbl_dir = DATA_ROOT / split / 'labels'
        if not img_dir.exists():
            continue
        for img_p in sorted(p for p in img_dir.iterdir() if p.suffix.lower() in {'.jpg', '.jpeg', '.png'}):
            lbl_p = lbl_dir / f'{img_p.stem}.txt'
            if not lbl_p.exists():
                continue
            boxes = []
            has_full = False
            for idx, ln in enumerate(lbl_p.read_text(encoding='utf-8', errors='ignore').splitlines()):
                parts = ln.strip().split()
                if len(parts) != 5:
                    continue
                cid = int(parts[0])
                x, y, w, h = map(float, parts[1:])
                area = w * h
                is_full = area > 0.95
                if is_full:
                    has_full = True
                boxes.append({
                    'idx': idx,
                    'cid': cid,
                    'label': CN_NAMES[cid] if 0 <= cid < 4 else str(cid),
                    'code': NAMES[cid] if 0 <= cid < 4 else str(cid),
                    'color': COLORS[cid] if 0 <= cid < 4 else '#ffffff',
                    'x': x, 'y': y, 'w': w, 'h': h,
                    'area': round(area * 100, 1),
                    'is_full': is_full,
                })
            if has_full:
                items.append({
                    'id': f'{split}/{img_p.name}',
                    'split': split,
                    'name': img_p.name,
                    'boxes': boxes,
                })
    return items


def load_decisions():
    if DECISIONS_PATH.exists():
        try:
            return json.loads(DECISIONS_PATH.read_text(encoding='utf-8'))
        except Exception:
            return {}
    return {}


def save_decisions(dec):
    DECISIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    DECISIONS_PATH.write_text(json.dumps(dec, ensure_ascii=False, indent=2), encoding='utf-8')


def apply_decisions():
    """Apply saved decisions (keep / drop_box / drop_image) to runs/clean_data_v1."""
    with LOCK:
        dec = load_decisions()
        stats = Counter()
        for item_id, action in list(dec.items()):
            if action not in ('drop_box', 'drop_image'):
                if action == 'keep':
                    stats['kept'] += 1
                continue
            split, name = item_id.split('/', 1)
            img_p = DATA_ROOT / split / 'images' / name
            lbl_p = DATA_ROOT / split / 'labels' / f'{Path(name).stem}.txt'
            if not img_p.exists():
                continue
            if action == 'drop_image':
                img_p.unlink(missing_ok=True)
                lbl_p.unlink(missing_ok=True)
                stats['dropped_images'] += 1
            elif action == 'drop_box' and lbl_p.exists():
                kept_lines = []
                removed_here = 0
                for ln in lbl_p.read_text(encoding='utf-8', errors='ignore').splitlines():
                    parts = ln.strip().split()
                    if len(parts) != 5:
                        continue
                    w, h = float(parts[3]), float(parts[4])
                    if w * h > 0.95:
                        removed_here += 1
                    else:
                        kept_lines.append(ln.strip())
                if not kept_lines:
                    img_p.unlink(missing_ok=True)
                    lbl_p.unlink(missing_ok=True)
                    stats['dropped_empty_after_box_removal'] += 1
                else:
                    lbl_p.write_text('\n'.join(kept_lines) + '\n', encoding='utf-8')
                    stats['dropped_full_boxes'] += removed_here

        # Recount remaining dataset
        remaining = {}
        for split in ('train', 'val'):
            imgs = list((DATA_ROOT / split / 'images').glob('*.*'))
            box_cnt = 0
            for ip in imgs:
                lp = DATA_ROOT / split / 'labels' / f'{ip.stem}.txt'
                if lp.exists():
                    box_cnt += sum(1 for ln in lp.read_text(encoding='utf-8', errors='ignore').splitlines() if ln.strip())
            remaining[split] = {'images': len(imgs), 'boxes': box_cnt}

        ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        entry = (
            f"\n## {ts} · 人工网页审核满图框更新（`review_server.py`）\n\n"
            f"- 保留图片：{stats['kept']} 张\n"
            f"- 删除满图框（保留其余框）：{stats['dropped_full_boxes']} 个框\n"
            f"- 删框后无剩余标注而移除的图片：{stats['dropped_empty_after_box_removal']} 张\n"
            f"- 直接删除整张图：{stats['dropped_images']} 张\n"
            f"- 更新后 `runs/clean_data_v1` 规模：训练集 {remaining['train']['images']} 张（{remaining['train']['boxes']} 框），"
            f"验证集 {remaining['val']['images']} 张（{remaining['val']['boxes']} 框）\n"
        )
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open('a', encoding='utf-8') as f:
            f.write(entry)
        return {'stats': dict(stats), 'remaining': remaining}


HTML_PAGE = r'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>满图框标注人工审核台（全部样本）</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif; background: #14161a; color: #e8eaed; }
  header { position: sticky; top: 0; z-index: 20; background: #1e222a; border-bottom: 1px solid #303642; padding: 10px 16px; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between; }
  .stats { font-size: 13px; color: #b8c0cc; display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
  .stats b { color: #fff; }
  .controls { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  button, select { background: #2b313c; color: #fff; border: 1px solid #404857; border-radius: 6px; padding: 6px 11px; font-size: 13px; cursor: pointer; }
  button:hover { background: #38404f; }
  button.primary { background: #2563eb; border-color: #2563eb; }
  button.primary:hover { background: #1d4ed8; }
  button.keep { background: #15803d; border-color: #15803d; }
  button.dropbox { background: #d97706; border-color: #d97706; }
  button.dropimg { background: #dc2626; border-color: #dc2626; }
  .legend { padding: 8px 16px; background: #191c22; font-size: 12px; color: #9aa4b2; display: flex; flex-wrap: wrap; gap: 14px; align-items: center; border-bottom: 1px solid #262b35; }
  .dot { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 4px; vertical-align: middle; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 14px; padding: 14px 16px 80px; }
  .card { background: #1e222a; border: 2px solid #2d333f; border-radius: 10px; overflow: hidden; display: flex; flex-direction: column; }
  .card.st-keep { border-color: #22c55e; }
  .card.st-drop_box { border-color: #f59e0b; }
  .card.st-drop_image { border-color: #ef4444; }
  .img-wrap { position: relative; width: 100%; background: #0d0f12; display: flex; align-items: center; justify-content: center; min-height: 240px; }
  .img-stage { position: relative; display: inline-block; max-width: 100%; }
  .img-stage img { display: block; max-width: 100%; max-height: 300px; width: auto; height: auto; }
  .img-stage svg { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
  .meta { padding: 8px 10px; font-size: 12px; color: #c7d0dc; line-height: 1.5; border-top: 1px solid #2b313c; }
  .tag { display: inline-block; padding: 1px 6px; border-radius: 4px; font-size: 11px; margin-right: 4px; margin-bottom: 2px; color: #fff; font-weight: 600; }
  .actions { display: flex; gap: 6px; padding: 8px 10px 10px; }
  .actions button { flex: 1; padding: 7px 4px; font-size: 12px; font-weight: 600; opacity: 0.72; }
  .actions button.active { opacity: 1; outline: 2px solid #fff; }
  .pager { position: fixed; bottom: 0; left: 0; right: 0; background: #1e222a; border-top: 1px solid #303642; padding: 8px 16px; display: flex; justify-content: space-between; align-items: center; z-index: 20; }
  #toast { position: fixed; top: 64px; right: 16px; background: #111827; border: 1px solid #3b82f6; color: #fff; padding: 10px 14px; border-radius: 8px; font-size: 13px; display: none; z-index: 50; }
</style>
</head>
<body>
<header>
  <div class="stats">
    <span>全部满图框样本: <b id="s-total">0</b></span>
    <span>已保留: <b id="s-keep" style="color:#4ade80">0</b></span>
    <span>仅删满图框: <b id="s-dropbox" style="color:#fbbf24">0</b></span>
    <span>删整张图: <b id="s-dropimg" style="color:#f87171">0</b></span>
    <span>未审核: <b id="s-todo">0</b></span>
  </div>
  <div class="controls">
    <select id="filter">
      <option value="all">显示：全部</option>
      <option value="todo">显示：未审核</option>
      <option value="keep">显示：已保留</option>
      <option value="drop_box">显示：仅删满图框</option>
      <option value="drop_image">显示：删整张图</option>
      <option value="train">仅看 train</option>
      <option value="val">仅看 val</option>
    </select>
    <button onclick="batchPage('keep')">本页全部保留</button>
    <button onclick="batchPage('drop_box')">本页全部删框</button>
    <button onclick="batchPage('drop_image')">本页全部删图</button>
    <button class="primary" onclick="applyAll()">应用选择并更新数据集</button>
  </div>
</header>
<div class="legend">
  <span>颜色说明：</span>
  <span><i class="dot" style="background:#ff3b30"></i>有害 (youhai)</span>
  <span><i class="dot" style="background:#007aff"></i>可回收 (khs)</span>
  <span><i class="dot" style="background:#34c759"></i>厨余 (chuyu)</span>
  <span><i class="dot" style="background:#ff9500"></i>其他 (qita)</span>
  <span>| <b>粗虚线框</b> = 面积 &gt; 95% 的满图框；所有选择实时自动保存至 <code>runs/audit_v1/review_decisions.json</code></span>
</div>
<div id="grid" class="grid"></div>
<div class="pager">
  <div>
    <button onclick="goPage(-1)">上一页</button>
    <span id="page-info" style="margin:0 12px;font-size:13px">第 1 / 1 页</span>
    <button onclick="goPage(1)">下一页</button>
  </div>
  <div style="font-size:12px;color:#9aa4b2">每页 24 张 · 点「应用选择并更新数据集」才会正式写入 <code>runs/clean_data_v1</code> 并记录日志</div>
</div>
<div id="toast"></div>
<script>
let ITEMS = [];
let DECISIONS = {};
let PAGE = 1;
const PAGE_SIZE = 24;

function toast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.style.display = 'block';
  clearTimeout(window._tt);
  window._tt = setTimeout(() => el.style.display = 'none', 2600);
}

async function init() {
  const res = await fetch('/api/items');
  const data = await res.json();
  ITEMS = data.items;
  DECISIONS = data.decisions || {};
  render();
}

function filteredItems() {
  const f = document.getElementById('filter').value;
  return ITEMS.filter(it => {
    const d = DECISIONS[it.id];
    if (f === 'all') return true;
    if (f === 'todo') return !d;
    if (f === 'train' || f === 'val') return it.split === f;
    return d === f;
  });
}

function updateStats() {
  let keep = 0, dropbox = 0, dropimg = 0;
  for (const it of ITEMS) {
    const d = DECISIONS[it.id];
    if (d === 'keep') keep++;
    else if (d === 'drop_box') dropbox++;
    else if (d === 'drop_image') dropimg++;
  }
  document.getElementById('s-total').textContent = ITEMS.length;
  document.getElementById('s-keep').textContent = keep;
  document.getElementById('s-dropbox').textContent = dropbox;
  document.getElementById('s-dropimg').textContent = dropimg;
  document.getElementById('s-todo').textContent = ITEMS.length - keep - dropbox - dropimg;
}

function buildSvg(boxes) {
  const parts = [];
  for (const b of boxes) {
    const x = ((b.x - b.w / 2) * 100).toFixed(2);
    const y = ((b.y - b.h / 2) * 100).toFixed(2);
    const w = (b.w * 100).toFixed(2);
    const h = (b.h * 100).toFixed(2);
    const dash = b.is_full ? 'stroke-dasharray="6,4"' : '';
    const sw = b.is_full ? '3.5' : '2';
    const tx = Math.max(0.5, Math.min(82, parseFloat(x) + 0.5)).toFixed(2);
    const ty = Math.max(4, Math.min(96, parseFloat(y) + 5)).toFixed(2);
    parts.push(`<rect x="${x}%" y="${y}%" width="${w}%" height="${h}%" fill="none" stroke="${b.color}" stroke-width="${sw}" ${dash}/>`);
    parts.push(`<text x="${tx}%" y="${ty}%" fill="#fff" stroke="#000" stroke-width="2.5" paint-order="stroke" font-size="13" font-weight="700">${b.label} ${b.area}%${b.is_full ? ' [满图]' : ''}</text>`);
  }
  return `<svg viewBox="0 0 1000 1000" preserveAspectRatio="none">${parts.join('')}</svg>`;
}

function render() {
  updateStats();
  const list = filteredItems();
  const totalPages = Math.max(1, Math.ceil(list.length / PAGE_SIZE));
  if (PAGE > totalPages) PAGE = totalPages;
  if (PAGE < 1) PAGE = 1;
  document.getElementById('page-info').textContent = `第 ${PAGE} / ${totalPages} 页（当前筛选 ${list.length} 张）`;

  const slice = list.slice((PAGE - 1) * PAGE_SIZE, PAGE * PAGE_SIZE);
  const grid = document.getElementById('grid');
  grid.innerHTML = slice.map(it => {
    const d = DECISIONS[it.id] || '';
    const tags = it.boxes.map(b => `<span class="tag" style="background:${b.color}">${b.label} ${b.area}%${b.is_full ? ' ★满图' : ''}</span>`).join('');
    return `
      <div class="card ${d ? 'st-' + d : ''}" data-id="${it.id}">
        <div class="img-wrap">
          <div class="img-stage">
            <img src="/img/${encodeURIComponent(it.split)}/${encodeURIComponent(it.name)}" loading="lazy">
            ${buildSvg(it.boxes)}
          </div>
        </div>
        <div class="meta">
          <div><b>[${it.split}] ${it.name}</b>（共 ${it.boxes.length} 框）</div>
          <div style="margin-top:4px">${tags}</div>
        </div>
        <div class="actions">
          <button class="keep ${d==='keep'?'active':''}" onclick="decide('${it.id}','keep')">保留</button>
          <button class="dropbox ${d==='drop_box'?'active':''}" onclick="decide('${it.id}','drop_box')">仅删满图框</button>
          <button class="dropimg ${d==='drop_image'?'active':''}" onclick="decide('${it.id}','drop_image')">删整张图</button>
        </div>
      </div>`;
  }).join('');
  window.scrollTo({ top: 0, behavior: 'instant' });
}

async function decide(id, action) {
  DECISIONS[id] = action;
  await fetch('/api/decision', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ updates: { [id]: action } })
  });
  const card = document.querySelector(`.card[data-id="${CSS.escape(id)}"]`);
  if (card) {
    card.className = 'card st-' + action;
    card.querySelectorAll('.actions button').forEach(b => b.classList.remove('active'));
    const cls = action === 'keep' ? '.keep' : (action === 'drop_box' ? '.dropbox' : '.dropimg');
    card.querySelector(cls)?.classList.add('active');
  }
  updateStats();
}

async function batchPage(action) {
  const list = filteredItems();
  const slice = list.slice((PAGE - 1) * PAGE_SIZE, PAGE * PAGE_SIZE);
  const updates = {};
  for (const it of slice) {
    DECISIONS[it.id] = action;
    updates[it.id] = action;
  }
  await fetch('/api/decision', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ updates })
  });
  render();
  toast(`本页 ${slice.length} 张已批量标记并保存`);
}

function goPage(delta) {
  PAGE += delta;
  render();
}

async function applyAll() {
  if (!confirm('确认将当前所有「仅删满图框 / 删整张图」的选择正式应用到 runs/clean_data_v1 并写入日志吗？（不影响原始数据集）')) return;
  const res = await fetch('/api/apply', { method: 'POST' });
  const data = await res.json();
  toast(`已更新！删图 ${data.stats.dropped_images || 0}，删满图框 ${data.stats.dropped_full_boxes || 0}，日志已写入`);
  await init();
}

document.getElementById('filter').addEventListener('change', () => { PAGE = 1; render(); });
init();
</script>
</body>
</html>
'''


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, obj, code=200):
        raw = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == '/':
            raw = HTML_PAGE.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif parsed.path == '/api/items':
            self._send_json({'items': load_items(), 'decisions': load_decisions()})
        elif parsed.path.startswith('/img/'):
            parts = parsed.path[5:].split('/', 1)
            if len(parts) != 2 or parts[0] not in ('train', 'val'):
                self.send_error(404)
                return
            from urllib.parse import unquote
            img_p = (DATA_ROOT / parts[0] / 'images' / unquote(parts[1])).resolve()
            if not img_p.exists() or DATA_ROOT.resolve() not in img_p.parents:
                self.send_error(404)
                return
            ctype = mimetypes.guess_type(str(img_p))[0] or 'image/jpeg'
            data = img_p.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_error(404)

    def do_POST(self):
        parsed = urlparse(self.path)
        length = int(self.headers.get('Content-Length', '0'))
        body = self.rfile.read(length) if length > 0 else b'{}'
        if parsed.path == '/api/decision':
            payload = json.loads(body.decode('utf-8'))
            with LOCK:
                dec = load_decisions()
                dec.update(payload.get('updates', {}))
                save_decisions(dec)
            self._send_json({'ok': True, 'count': len(dec)})
        elif parsed.path == '/api/apply':
            result = apply_decisions()
            self._send_json(result)
        else:
            self.send_error(404)


def main():
    srv = ThreadingHTTPServer(('127.0.0.1', 8765), Handler)
    print('Review server running at http://127.0.0.1:8765', flush=True)
    srv.serve_forever()


if __name__ == '__main__':
    main()
