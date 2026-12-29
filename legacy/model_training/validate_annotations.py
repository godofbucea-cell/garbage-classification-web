"""Validate the migrated YOLO image/label pairs and normalized boxes."""

import argparse
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_DATASET = ROOT / "merged_dataset"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
CLASS_NAMES = {
    0: "有害垃圾",
    1: "可回收垃圾",
    2: "厨余垃圾",
    3: "其他垃圾",
}


def validate_split(dataset_root: Path, split: str):
    images_dir = dataset_root / split / "images"
    labels_dir = dataset_root / split / "labels"
    errors = []
    class_counts = Counter()

    image_stems = {
        path.stem for path in images_dir.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    }
    label_paths = {
        path.stem: path for path in labels_dir.glob("*.txt") if path.is_file()
    }

    for stem in sorted(image_stems - set(label_paths)):
        errors.append(f"{split}: 图片缺少标签 {stem}")
    for stem in sorted(set(label_paths) - image_stems):
        errors.append(f"{split}: 标签缺少图片 {stem}")

    for stem in sorted(image_stems & set(label_paths)):
        path = label_paths[stem]
        lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not lines:
            errors.append(f"{split}: 空标签 {path.name}")
            continue
        for line_number, line in enumerate(lines, start=1):
            parts = line.split()
            if len(parts) != 5:
                errors.append(f"{split}: {path.name}:{line_number} 应有 5 列，实际 {len(parts)}")
                continue
            try:
                class_id = int(parts[0])
                x_center, y_center, width, height = map(float, parts[1:])
            except ValueError:
                errors.append(f"{split}: {path.name}:{line_number} 含非数字字段")
                continue
            if class_id not in CLASS_NAMES:
                errors.append(f"{split}: {path.name}:{line_number} 非法类别 {class_id}")
            if not all(0 <= value <= 1 for value in (x_center, y_center, width, height)):
                errors.append(f"{split}: {path.name}:{line_number} 坐标超出 [0, 1]")
            if width <= 0 or height <= 0:
                errors.append(f"{split}: {path.name}:{line_number} 框宽高必须大于 0")
            class_counts[class_id] += 1

    return {
        "images": len(image_stems),
        "labels": len(label_paths),
        "boxes": sum(class_counts.values()),
        "class_counts": class_counts,
        "errors": errors,
    }


def main():
    parser = argparse.ArgumentParser(description="校验 YOLO 四分类图片标注")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--max-errors", type=int, default=20)
    args = parser.parse_args()

    all_errors = []
    for split in ("train", "val"):
        result = validate_split(args.dataset.resolve(), split)
        all_errors.extend(result["errors"])
        print(
            f"{split}: images={result['images']} labels={result['labels']} "
            f"boxes={result['boxes']}"
        )
        for class_id, name in CLASS_NAMES.items():
            print(f"  {class_id} {name}: {result['class_counts'][class_id]}")

    if all_errors:
        print(f"\n发现 {len(all_errors)} 个标注问题:")
        for error in all_errors[:args.max_errors]:
            print(f"  - {error}")
        raise SystemExit(1)
    print("\n标注校验通过：图片、标签、类别与归一化坐标均有效。")


if __name__ == "__main__":
    main()
