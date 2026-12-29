"""Optimized YOLO26 training script with minority-class oversampling and diagnostic plots."""
import argparse
import json
from pathlib import Path
import yaml
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parent


def build_oversampled_train_list(data_root: Path, out_txt: Path, repeat_minority: int = 4):
    img_dir = data_root / 'train' / 'images'
    lbl_dir = data_root / 'train' / 'labels'
    lines = []
    minority_imgs = 0
    for img_p in sorted(p for p in img_dir.iterdir() if p.suffix.lower() in {'.jpg', '.jpeg', '.png'}):
        lbl_p = lbl_dir / f'{img_p.stem}.txt'
        classes = set()
        if lbl_p.exists():
            for ln in lbl_p.read_text(encoding='utf-8', errors='ignore').splitlines():
                parts = ln.strip().split()
                if len(parts) == 5:
                    classes.add(int(parts[0]))
        lines.append(str(img_p.resolve()))
        if 0 in classes or 3 in classes:  # youhai or qita
            minority_imgs += 1
            for _ in range(max(0, repeat_minority - 1)):
                lines.append(str(img_p.resolve()))
    out_txt.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return len(lines), minority_imgs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data-root', type=Path, default=Path('runs/clean_data_v1'))
    ap.add_argument('--model', default='yolo26m.pt')
    ap.add_argument('--epochs', type=int, default=50)
    ap.add_argument('--batch', type=int, default=8)
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--oversample', type=int, default=4, help='repeat factor for youhai/qita images')
    ap.add_argument('--name', default='web_clean50_26m')
    ap.add_argument('--device', default='0')
    a = ap.parse_args()

    dest = ROOT / 'runs' / a.name
    dest.mkdir(parents=True, exist_ok=False)
    data_root = a.data_root.resolve()
    train_txt = dest / 'train_oversampled.txt'
    total_entries, minority_imgs = build_oversampled_train_list(data_root, train_txt, a.oversample)
    cfg_path = dest / 'data_v2.yaml'
    cfg_path.write_text(yaml.safe_dump(dict(
        path=data_root.as_posix(),
        train=train_txt.as_posix(),
        val='val/images',
        names=['youhai', 'khs', 'chuyu', 'qita'],
    )), encoding='utf-8')

    model = YOLO(a.model)
    model.train(
        data=str(cfg_path),
        device=a.device,
        imgsz=640,
        epochs=a.epochs,
        batch=a.batch,
        workers=a.workers,
        amp=True,
        cos_lr=True,
        close_mosaic=10,
        patience=15,
        copy_paste=0.1,
        mixup=0.1,
        seed=405,
        project=str(dest),
        name='fit',
        plots=True,
    )
    best = YOLO(dest / 'fit/weights/best.pt')
    metrics = best.val(data=str(cfg_path), device=a.device, imgsz=640, batch=1, workers=0,
                       project=str(dest), name='evaluation', plots=True)
    report = dict(
        data=str(cfg_path),
        model=a.model,
        epochs=a.epochs,
        batch=a.batch,
        oversample=a.oversample,
        train_entries=total_entries,
        minority_images=minority_imgs,
        map50=float(metrics.box.map50),
        map5095=float(metrics.box.map),
        per_class_ap50=[float(x) for x in metrics.box.ap50],
        speed_ms=metrics.speed,
    )
    (dest / 'metrics.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
