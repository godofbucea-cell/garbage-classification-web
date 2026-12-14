"""Render YOLO labels onto sample images for visual annotation review."""

import argparse
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
CLASS_NAMES = {
    0: "有害垃圾",
    1: "可回收垃圾",
    2: "厨余垃圾",
    3: "其他垃圾",
}
CLASS_COLORS = {
    0: (220, 53, 69),
    1: (53, 118, 202),
    2: (40, 167, 69),
    3: (108, 117, 125),
}


def get_font(size=18):
    for path in (
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render_one(image_path: Path, label_path: Path, output_path: Path):
    image = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(image)
    width, height = image.size
    font = get_font()

    for line in label_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        class_id_text, xc_text, yc_text, box_w_text, box_h_text = line.split()
        class_id = int(class_id_text)
        xc, yc, box_w, box_h = map(float, (xc_text, yc_text, box_w_text, box_h_text))
        x1 = int((xc - box_w / 2) * width)
        y1 = int((yc - box_h / 2) * height)
        x2 = int((xc + box_w / 2) * width)
        y2 = int((yc + box_h / 2) * height)
        color = CLASS_COLORS[class_id]
        label = CLASS_NAMES[class_id]
        draw.rectangle((x1, y1, x2, y2), outline=color, width=3)
        text_box = draw.textbbox((0, 0), label, font=font)
        text_width = text_box[2] - text_box[0]
        text_height = text_box[3] - text_box[1]
        text_y = max(0, y1 - text_height - 6)
        draw.rectangle((x1, text_y, x1 + text_width + 8, text_y + text_height + 4), fill=color)
        draw.text((x1 + 4, text_y + 1), label, fill=(248, 249, 250), font=font)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, quality=92)


def main():
    parser = argparse.ArgumentParser(description="生成 YOLO 标注抽样预览")
    parser.add_argument("--split", choices=("train", "val"), default="val")
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=ROOT / "annotation_previews")
    args = parser.parse_args()

    images_dir = ROOT / "merged_dataset" / args.split / "images"
    labels_dir = ROOT / "merged_dataset" / args.split / "labels"
    candidates = [
        image_path for image_path in images_dir.iterdir()
        if image_path.is_file() and (labels_dir / f"{image_path.stem}.txt").is_file()
    ]
    random.Random(args.seed).shuffle(candidates)

    for image_path in candidates[:max(0, args.count)]:
        render_one(
            image_path,
            labels_dir / f"{image_path.stem}.txt",
            args.output / f"{image_path.stem}.jpg",
        )
    print(f"已生成 {min(len(candidates), max(0, args.count))} 张标注预览: {args.output.resolve()}")


if __name__ == "__main__":
    main()
