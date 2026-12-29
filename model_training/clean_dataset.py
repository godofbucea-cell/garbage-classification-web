"""Safe copy-based Layer 1 dataset cleaner + full-image-box sample viewer."""
import csv
import html
import json
import shutil
from collections import Counter
from pathlib import Path

import yaml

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


def main():
    root = Path(__file__).resolve().parent
    src = root / 'runs/fulltrain_data'
    audit = root / 'runs/audit_v1'
    dst = root / 'runs/clean_data_v1'
    if dst.exists():
        shutil.rmtree(dst)

    # Load dHash leakage & cross-class conflict sets
    drop_images = {'train': set(), 'val': set()}
    leak_val_removed = 0
    conflict_img_removed = 0
    with (audit / 'dhash_duplicates.csv').open('r', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            is_leak = row['train_val_leak'] == 'True'
            is_conflict = row['class_conflict'] == 'True'
            samples = [s.strip() for s in row['samples'].split(';') if s.strip()]
            for item in samples:
                sp, rest = item.split(':', 1)
                img_name = rest.split('(', 1)[0]
                if is_conflict:
                    if img_name not in drop_images[sp]:
                        drop_images[sp].add(img_name)
                        conflict_img_removed += 1
                elif is_leak and sp == 'val':
                    if img_name not in drop_images['val']:
                        drop_images['val'].add(img_name)
                        leak_val_removed += 1

    # Generate visual HTML sample of full_image_box (top 60)
    full_samples = []
    with (audit / 'static_issues.csv').open('r', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            if row['issue_type'] == 'full_image_box' and len(full_samples) < 60:
                full_samples.append((row['split'], row['image'], row['detail']))
    cards = []
    for sp, name, detail in full_samples:
        p = (src / sp / 'images' / name).resolve()
        if p.exists():
            cards.append(
                f'<div class="card"><img src="{html.escape(p.as_uri())}" loading="lazy">'
                f'<div class="meta"><b>[{html.escape(sp)}] {html.escape(name)}</b><br>{html.escape(detail)}</div></div>'
            )
    page = (
        '<!doctype html><meta charset="utf-8"><title>满图框抽样复核（前60张）</title>'
        '<style>body{font-family:sans-serif;background:#f5f5f5;margin:16px}'
        '.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px}'
        '.card{background:#fff;border-radius:8px;padding:8px;box-shadow:0 1px 3px rgba(0,0,0,.1)}'
        '.card img{width:100%;height:190px;object-fit:contain;background:#111}'
        '.meta{font-size:12px;margin-top:6px}</style>'
        f'<h2>满图框（面积 > 95%）抽样复核（展示 {len(cards)} / 1147 条）</h2>'
        f'<div class="grid">{"".join(cards)}</div>'
    )
    (audit / 'full_image_box_sample.html').write_text(page, encoding='utf-8')

    # Clean and copy to runs/clean_data_v1
    report = {
        'source': str(src),
        'destination': str(dst),
        'dhash_val_leak_dropped': leak_val_removed,
        'dhash_conflict_images_dropped': conflict_img_removed,
        'removed_boxes': Counter(),
        'empty_after_clean_dropped': Counter(),
        'final_splits': {},
    }

    for split in ('train', 'val'):
        (dst / split / 'images').mkdir(parents=True, exist_ok=True)
        (dst / split / 'labels').mkdir(parents=True, exist_ok=True)
        imgs = sorted(p for p in (src / split / 'images').iterdir() if p.suffix.lower() in {'.jpg', '.jpeg', '.png'})
        kept_imgs = 0
        kept_boxes = 0
        cls_counts = Counter()

        for img_p in imgs:
            if img_p.name in drop_images[split]:
                continue
            lbl_p = src / split / 'labels' / f'{img_p.stem}.txt'
            if not lbl_p.exists():
                continue
            parsed = []
            for ln in lbl_p.read_text(encoding='utf-8', errors='ignore').splitlines():
                parts = ln.strip().split()
                if len(parts) != 5:
                    report['removed_boxes']['bad_format'] += 1
                    continue
                cid = int(parts[0])
                x, y, w, h = map(float, parts[1:])
                if cid not in (0, 1, 2, 3) or not (0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 and 0 < h <= 1):
                    report['removed_boxes']['out_of_bounds'] += 1
                    continue
                area = w * h
                ar = max(w / max(h, 1e-6), h / max(w, 1e-6))
                if area < 0.0005:
                    report['removed_boxes']['tiny_box'] += 1
                    continue
                if ar > 15.0:
                    report['removed_boxes']['extreme_aspect'] += 1
                    continue
                parsed.append((cid, (x, y, w, h), ln.strip()))

            # Deduplicate same-class & drop cross-class IoU > 0.85 conflicts
            n = len(parsed)
            bad_idx = set()
            for i in range(n):
                if i in bad_idx:
                    continue
                for j in range(i + 1, n):
                    if j in bad_idx:
                        continue
                    iou = box_iou_xywh(parsed[i][1], parsed[j][1])
                    if iou > 0.85:
                        if parsed[i][0] == parsed[j][0]:
                            bad_idx.add(j)
                            report['removed_boxes']['dup_box_same_cls'] += 1
                        else:
                            bad_idx.add(i)
                            bad_idx.add(j)
                            report['removed_boxes']['conflict_box_diff_cls'] += 2
                            break

            clean_lines = [parsed[k][2] for k in range(n) if k not in bad_idx]
            if not clean_lines:
                report['empty_after_clean_dropped'][split] += 1
                continue

            shutil.copy2(img_p, dst / split / 'images' / img_p.name)
            (dst / split / 'labels' / f'{img_p.stem}.txt').write_text('\n'.join(clean_lines) + '\n', encoding='utf-8')
            kept_imgs += 1
            for k in range(n):
                if k not in bad_idx:
                    cls_counts[parsed[k][0]] += 1
                    kept_boxes += 1

        report['final_splits'][split] = {
            'images': kept_imgs,
            'boxes': kept_boxes,
            'class_boxes': {NAMES[k]: cls_counts[k] for k in range(4)},
        }

    cfg = dst / 'clean_v1.yaml'
    cfg.write_text(yaml.safe_dump(dict(path=dst.as_posix(), train='train/images',
                   val='val/images', names=NAMES)), encoding='utf-8')
    report['removed_boxes'] = dict(report['removed_boxes'])
    report['empty_after_clean_dropped'] = dict(report['empty_after_clean_dropped'])
    (dst / 'clean_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
