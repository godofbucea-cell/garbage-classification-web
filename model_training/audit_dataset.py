"""Three-layer YOLO dataset audit and safe cleaning tool."""
import argparse
import csv
import html
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

NAMES = ['youhai', 'khs', 'chuyu', 'qita']
CN_NAMES = ['有害', '可回收', '厨余', '其他']


def box_iou_xywh(a, b):
    ax1, ay1, ax2, ay2 = a[0] - a[2] / 2, a[1] - a[3] / 2, a[0] + a[2] / 2, a[1] + a[3] / 2
    bx1, by1, bx2, by2 = b[0] - b[2] / 2, b[1] - b[3] / 2, b[0] + b[2] / 2, b[1] + b[3] / 2
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0:
        return 0.0
    union = a[2] * a[3] + b[2] * b[3] - inter
    return inter / union if union > 0 else 0.0


def file_prefix(stem: str) -> str:
    m = re.match(r'^([A-Za-z\u4e00-\u9fff]+[_-]?[A-Za-z\u4e00-\u9fff]*)', stem)
    if m and len(m.group(1)) >= 2:
        return m.group(1).rstrip('_-')
    if '_' in stem:
        return stem.split('_')[0]
    return stem[:4]


def compute_dhash(img_path: Path, hash_size: int = 8) -> int:
    with Image.open(img_path) as im:
        im = im.convert('L').resize((hash_size + 1, hash_size), Image.Resampling.BILINEAR)
        px = list(im.getdata())
    bits = 0
    for r in range(hash_size):
        row = px[r * (hash_size + 1):(r + 1) * (hash_size + 1)]
        for c in range(hash_size):
            bits = (bits << 1) | (1 if row[c] > row[c + 1] else 0)
    return bits


def run_static_audit(data_root: Path, out_dir: Path, do_dhash: bool = True):
    out_dir.mkdir(parents=True, exist_ok=True)
    issues = []
    stats = {
        'splits': {},
        'issue_counts': Counter(),
        'prefix_images': Counter(),
        'prefix_issues': Counter(),
        'prefix_classes': defaultdict(Counter),
        'dhash_exact_groups': 0,
        'dhash_train_val_leakage_images': 0,
        'dhash_cross_class_conflicts': 0,
    }
    dhash_map = defaultdict(list)

    for split in ('train', 'val'):
        img_dir = data_root / split / 'images'
        lbl_dir = data_root / split / 'labels'
        imgs = sorted(p for p in img_dir.iterdir() if p.suffix.lower() in {'.jpg', '.jpeg', '.png'})
        cls_counts = Counter()
        box_total = 0
        empty_labels = 0
        missing_labels = 0

        for img_p in imgs:
            pref = file_prefix(img_p.stem)
            stats['prefix_images'][pref] += 1
            lbl_p = lbl_dir / f'{img_p.stem}.txt'
            if not lbl_p.exists():
                missing_labels += 1
                issues.append((split, img_p.name, pref, 'missing_label', ''))
                stats['issue_counts']['missing_label'] += 1
                stats['prefix_issues'][pref] += 1
                continue

            raw_lines = [ln.strip() for ln in lbl_p.read_text(encoding='utf-8', errors='ignore').splitlines() if ln.strip()]
            if not raw_lines:
                empty_labels += 1
                issues.append((split, img_p.name, pref, 'empty_label', ''))
                stats['issue_counts']['empty_label'] += 1
                stats['prefix_issues'][pref] += 1
                continue

            boxes = []
            for li, ln in enumerate(raw_lines):
                parts = ln.split()
                if len(parts) != 5:
                    issues.append((split, img_p.name, pref, 'bad_format', f'line {li}: {ln}'))
                    stats['issue_counts']['bad_format'] += 1
                    stats['prefix_issues'][pref] += 1
                    continue
                try:
                    cid = int(parts[0])
                    x, y, w, h = map(float, parts[1:])
                except ValueError:
                    issues.append((split, img_p.name, pref, 'bad_number', f'line {li}: {ln}'))
                    stats['issue_counts']['bad_number'] += 1
                    stats['prefix_issues'][pref] += 1
                    continue

                if cid not in (0, 1, 2, 3):
                    issues.append((split, img_p.name, pref, 'bad_class', f'cid={cid}'))
                    stats['issue_counts']['bad_class'] += 1
                    stats['prefix_issues'][pref] += 1
                    continue

                cls_counts[cid] += 1
                stats['prefix_classes'][pref][cid] += 1
                box_total += 1

                if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0 and 0.0 < w <= 1.0 and 0.0 < h <= 1.0):
                    issues.append((split, img_p.name, pref, 'out_of_bounds', f'{cid} {x:.3f} {y:.3f} {w:.3f} {h:.3f}'))
                    stats['issue_counts']['out_of_bounds'] += 1
                    stats['prefix_issues'][pref] += 1
                area = w * h
                if area < 0.0005:
                    issues.append((split, img_p.name, pref, 'tiny_box', f'area={area:.6f} cls={NAMES[cid]}'))
                    stats['issue_counts']['tiny_box'] += 1
                    stats['prefix_issues'][pref] += 1
                elif area > 0.95:
                    issues.append((split, img_p.name, pref, 'full_image_box', f'area={area:.4f} cls={NAMES[cid]}'))
                    stats['issue_counts']['full_image_box'] += 1
                    stats['prefix_issues'][pref] += 1
                ar = max(w / max(h, 1e-6), h / max(w, 1e-6))
                if ar > 15.0:
                    issues.append((split, img_p.name, pref, 'extreme_aspect', f'ar={ar:.1f} cls={NAMES[cid]}'))
                    stats['issue_counts']['extreme_aspect'] += 1
                    stats['prefix_issues'][pref] += 1

                boxes.append((cid, (x, y, w, h)))

            n = len(boxes)
            for i in range(n):
                for j in range(i + 1, n):
                    iou = box_iou_xywh(boxes[i][1], boxes[j][1])
                    if iou > 0.85:
                        if boxes[i][0] == boxes[j][0]:
                            issues.append((split, img_p.name, pref, 'dup_box_same_cls', f'iou={iou:.3f} cls={NAMES[boxes[i][0]]}'))
                            stats['issue_counts']['dup_box_same_cls'] += 1
                            stats['prefix_issues'][pref] += 1
                        else:
                            issues.append((split, img_p.name, pref, 'conflict_box_diff_cls',
                                           f'iou={iou:.3f} {NAMES[boxes[i][0]]} vs {NAMES[boxes[j][0]]}'))
                            stats['issue_counts']['conflict_box_diff_cls'] += 1
                            stats['prefix_issues'][pref] += 1

            if do_dhash:
                try:
                    dh = compute_dhash(img_p)
                    cls_set = tuple(sorted({b[0] for b in boxes}))
                    dhash_map[dh].append((split, img_p.name, pref, cls_set))
                except Exception as e:
                    issues.append((split, img_p.name, pref, 'corrupt_image', str(e)))
                    stats['issue_counts']['corrupt_image'] += 1

        stats['splits'][split] = {
            'images': len(imgs),
            'boxes': box_total,
            'missing_labels': missing_labels,
            'empty_labels': empty_labels,
            'class_boxes': {NAMES[k]: cls_counts[k] for k in range(4)},
        }

    dhash_rows = []
    for dh, items in dhash_map.items():
        if len(items) > 1:
            stats['dhash_exact_groups'] += 1
            splits_present = {x[0] for x in items}
            cls_sets = {x[3] for x in items}
            is_leak = ('train' in splits_present and 'val' in splits_present)
            is_cls_conflict = len(cls_sets) > 1
            if is_leak:
                stats['dhash_train_val_leakage_images'] += sum(1 for x in items if x[0] == 'val')
            if is_cls_conflict:
                stats['dhash_cross_class_conflicts'] += 1
            dhash_rows.append((f'{dh:016x}', len(items), is_leak, is_cls_conflict,
                               '; '.join(f'{s}:{n}({c})' for s, n, _, c in items[:6])))

    with (out_dir / 'static_issues.csv').open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['split', 'image', 'prefix', 'issue_type', 'detail'])
        w.writerows(issues)

    with (out_dir / 'dhash_duplicates.csv').open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['dhash_hex', 'count', 'train_val_leak', 'class_conflict', 'samples'])
        w.writerows(dhash_rows)

    summary = {
        'splits': stats['splits'],
        'issue_counts': dict(stats['issue_counts']),
        'dhash_exact_groups': stats['dhash_exact_groups'],
        'dhash_train_val_leakage_val_images': stats['dhash_train_val_leakage_images'],
        'dhash_cross_class_conflict_groups': stats['dhash_cross_class_conflicts'],
        'top_prefixes': [
            {
                'prefix': p,
                'images': cnt,
                'issues': stats['prefix_issues'][p],
                'class_boxes': {NAMES[k]: stats['prefix_classes'][p][k] for k in range(4)},
            }
            for p, cnt in stats['prefix_images'].most_common(25)
        ],
    }
    (out_dir / 'static_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def run_model_audit(data_root: Path, weights: Path, out_dir: Path, splits=('val', 'train'),
                    conf_conflict=0.75, conf_missing=0.80, max_html=200):
    from ultralytics import YOLO
    out_dir.mkdir(parents=True, exist_ok=True)
    model = YOLO(str(weights))
    findings = []
    prefix_conflicts = Counter()
    prefix_total = Counter()
    confusion_pairs = Counter()

    for split in splits:
        img_dir = data_root / split / 'images'
        lbl_dir = data_root / split / 'labels'
        imgs = sorted(p for p in img_dir.iterdir() if p.suffix.lower() in {'.jpg', '.jpeg', '.png'})
        for start in range(0, len(imgs), 32):
            batch = imgs[start:start + 32]
            results = model.predict([str(p) for p in batch], imgsz=640, conf=0.05, verbose=False)
            for img_p, res in zip(batch, results):
                pref = file_prefix(img_p.stem)
                prefix_total[pref] += 1
                lbl_p = lbl_dir / f'{img_p.stem}.txt'
                gts = []
                if lbl_p.exists():
                    for ln in lbl_p.read_text(encoding='utf-8', errors='ignore').splitlines():
                        parts = ln.strip().split()
                        if len(parts) == 5:
                            gts.append((int(parts[0]), tuple(map(float, parts[1:]))))
                preds = []
                if res.boxes is not None and len(res.boxes):
                    xywhn = res.boxes.xywhn.cpu().tolist()
                    clss = res.boxes.cls.cpu().tolist()
                    confs = res.boxes.conf.cpu().tolist()
                    for b, c, cf in zip(xywhn, clss, confs):
                        preds.append((int(c), float(cf), tuple(b)))

                for pc, pcf, pb in preds:
                    best_iou, best_gc = 0.0, -1
                    for gc, gb in gts:
                        iou = box_iou_xywh(pb, gb)
                        if iou > best_iou:
                            best_iou, best_gc = iou, gc
                    if best_iou >= 0.60 and pc != best_gc and pcf >= conf_conflict:
                        findings.append((pcf, split, img_p.name, pref, 'class_conflict',
                                         f'GT={CN_NAMES[best_gc]} vs Pred={CN_NAMES[pc]} (conf={pcf:.2f}, iou={best_iou:.2f})',
                                         str(img_p)))
                        prefix_conflicts[pref] += 1
                        confusion_pairs[f'{CN_NAMES[best_gc]}->{CN_NAMES[pc]}'] += 1
                    elif best_iou < 0.10 and pcf >= conf_missing:
                        findings.append((pcf, split, img_p.name, pref, 'possible_missing_gt',
                                         f'Pred={CN_NAMES[pc]} (conf={pcf:.2f}, no GT)', str(img_p)))
                        prefix_conflicts[pref] += 1

    findings.sort(key=lambda x: x[0], reverse=True)
    with (out_dir / 'model_suspects.csv').open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['score', 'split', 'image', 'prefix', 'suspect_type', 'detail', 'path'])
        w.writerows(findings)

    cards = []
    for row in findings[:max_html]:
        score, split, name, pref, stype, detail, path = row
        uri = Path(path).resolve().as_uri()
        cards.append(
            f'<div class="card"><img src="{html.escape(uri)}" loading="lazy">'
            f'<div class="meta"><b>[{html.escape(split)}] {html.escape(name)}</b><br>'
            f'类型: {html.escape(stype)} | 前缀: {html.escape(pref)}<br>'
            f'{html.escape(detail)}</div></div>'
        )
    page = (
        '<!doctype html><meta charset="utf-8"><title>疑似脏标注复核</title>'
        '<style>body{font-family:sans-serif;background:#f5f5f5;margin:16px}'
        '.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}'
        '.card{background:#fff;border-radius:8px;padding:8px;box-shadow:0 1px 3px rgba(0,0,0,.1)}'
        '.card img{width:100%;height:220px;object-fit:contain;background:#111}'
        '.meta{font-size:12px;margin-top:6px;line-height:1.5}</style>'
        f'<h2>疑似脏标注复核（Top {min(len(findings), max_html)} / 共 {len(findings)} 条）</h2>'
        f'<div class="grid">{"".join(cards)}</div>'
    )
    (out_dir / 'review_suspects.html').write_text(page, encoding='utf-8')

    msum = {
        'total_suspects': len(findings),
        'by_type': dict(Counter(x[4] for x in findings)),
        'confusion_pairs': dict(confusion_pairs.most_common(12)),
        'top_conflict_prefixes': [
            {'prefix': p, 'suspects': c, 'total_images': prefix_total[p],
             'rate': round(c / max(prefix_total[p], 1), 3)}
            for p, c in prefix_conflicts.most_common(20)
        ],
    }
    (out_dir / 'model_audit_summary.json').write_text(json.dumps(msum, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(msum, ensure_ascii=False, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data-root', type=Path, default=Path('runs/fulltrain_data'))
    ap.add_argument('--out', type=Path, default=Path('runs/audit_v1'))
    ap.add_argument('--stage', choices=['static', 'model', 'all'], default='static')
    ap.add_argument('--weights', type=Path, default=None)
    args = ap.parse_args()
    if args.stage in ('static', 'all'):
        run_static_audit(args.data_root, args.out)
    if args.stage in ('model', 'all'):
        if not args.weights:
            ap.error('--weights is required for model stage')
        run_model_audit(args.data_root, args.weights, args.out)


if __name__ == '__main__':
    main()
