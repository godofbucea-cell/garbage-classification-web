"""
下载并融合多种公开垃圾分类数据集，统一为 YOLO 四分类格式。

统一类别（waste3.yaml）:
  0 - youhai   有害垃圾
  1 - khs      可回收垃圾
  2 - chuyu    厨余垃圾
  3 - qita     其他垃圾

数据来源:
  1. HuggingFace keremberke/garbage-object-detection  (~10464 张, COCO)
  2. Roboflow 公开数据集 (可选, 需 ROBOFLOW_API_KEY)
  3. 本地 raw_datasets 目录下手动放置的数据集
  4. 项目内 部分数据集
"""

import argparse
import json
import os
import random
import shutil
import zipfile
from pathlib import Path

# 国内用户建议使用 HF 镜像
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "raw_datasets"
MERGED_DIR = ROOT / "merged_dataset"
LOCAL_PARTIAL = ROOT / "部分数据集"
LOCAL_CN_4CLASS = ROOT / "yolo垃圾分类数据集"

CLASS_NAMES = ["youhai", "khs", "chuyu", "qita"]
CLASS_NAMES_CN = ["有害垃圾", "可回收垃圾", "厨余垃圾", "其他垃圾"]

# ---------- 各类别映射规则 ----------

HF_MATERIAL_TO_CLASS = {
    "biodegradable": 2,
    "cardboard": 1,
    "glass": 1,
    "metal": 1,
    "paper": 1,
    "plastic": 1,
}

FOUR_CLASS_ALIASES = {
    "hazardous": 0,
    "hazardous waste": 0,
    "hazardous garbage": 0,
    "harmful": 0,
    "harmful waste": 0,
    "youhai": 0,
    "有害垃圾": 0,
    "有害": 0,
    "recyclable": 1,
    "recyclable waste": 1,
    "recyclables": 1,
    "khs": 1,
    "可回收垃圾": 1,
    "可回收": 1,
    "kitchen": 2,
    "kitchen waste": 2,
    "kitchen garbage": 2,
    "chuyu": 2,
    "厨余垃圾": 2,
    "厨余": 2,
    "food waste": 2,
    "other": 3,
    "other waste": 3,
    "others": 3,
    "qita": 3,
    "其他垃圾": 3,
    "其它垃圾": 3,
    "其他": 3,
    "trash": 3,
    "dry waste": 3,
}

# 原项目 17 细分类 -> 四分类
FINE_GRAINED_TO_CLASS = {
    "changweiyao": 0, "dianchi": 0, "ganmaoyao": 0, "yaoban": 0, "yaowan": 0,
    "pingzi": 1, "yangleduo": 1, "yilaguan": 1, "zhibei": 1,
    "bailuobo": 2, "huluobo": 2, "tudou": 2, "xiaomijiao": 2, "xihongshi": 2,
    "cipian": 3, "eluanshi": 3, "zhuantou": 3,
}

FINE_GRAINED_INDEX_TO_CLASS = {
    0: 0, 1: 0, 2: 0, 3: 0, 4: 0,
    5: 1, 6: 1, 7: 1, 8: 1,
    9: 2, 10: 2, 11: 2, 12: 2, 13: 2,
    14: 3, 15: 3, 16: 3,
}


def ensure_dir(path: Path):
    path.mkdir(parents=True, exist_ok=True)


def coco_bbox_to_yolo(bbox, img_w, img_h):
    x, y, w, h = bbox
    xc = (x + w / 2) / img_w
    yc = (y + h / 2) / img_h
    return xc, yc, w / img_w, h / img_h


def normalize_class_id(raw_id, class_names=None):
    if isinstance(raw_id, int):
        if class_names and 0 <= raw_id < len(class_names):
            name = class_names[raw_id].strip().lower()
            if name in FOUR_CLASS_ALIASES:
                return FOUR_CLASS_ALIASES[name]
        # 仅在细分类（17类）数据集时使用索引映射，避免与四分类 0~3 冲突
        if (
            raw_id in FINE_GRAINED_INDEX_TO_CLASS
            and (class_names is None or len(class_names) > 4)
        ):
            return FINE_GRAINED_INDEX_TO_CLASS[raw_id]
        if 0 <= raw_id <= 3 and (not class_names or len(class_names) == 4):
            return raw_id
        return None

    name = str(raw_id).strip().lower()
    if name in FOUR_CLASS_ALIASES:
        return FOUR_CLASS_ALIASES[name]
    if name in FINE_GRAINED_TO_CLASS:
        return FINE_GRAINED_TO_CLASS[name]
    if name in HF_MATERIAL_TO_CLASS:
        return HF_MATERIAL_TO_CLASS[name]
    return None


def write_yolo_label(label_path: Path, boxes):
    lines = []
    for cls_id, xc, yc, w, h in boxes:
        lines.append(f"{cls_id} {xc:.6f} {yc:.6f} {w:.6f} {h:.6f}")
    label_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def add_sample(samples, src_name, img_path: Path, boxes, split=None):
    boxes = [
        box for box in boxes
        if len(box) >= 5
        and box[3] > 0
        and box[4] > 0
        and all(0 <= value <= 1 for value in box[1:5])
    ]
    if not boxes:
        return
    samples.append(
        {
            "source": src_name,
            "image": img_path,
            "boxes": boxes,
            "split": split,
        }
    )


def import_coco_folder(extract_dir: Path, src_name, category_map):
    samples = []
    coco_json = extract_dir / "_annotations.coco.json"
    if not coco_json.exists():
        print(f"  [跳过] 未找到 COCO 标注: {extract_dir}")
        return samples

    data = json.loads(coco_json.read_text(encoding="utf-8"))
    cat_id_to_name = {c["id"]: c["name"] for c in data["categories"]}
    img_id_to_info = {img["id"]: img for img in data["images"]}
    img_id_to_annots = {}
    for ann in data["annotations"]:
        img_id_to_annots.setdefault(ann["image_id"], []).append(ann)

    for img_id, annots in img_id_to_annots.items():
        info = img_id_to_info[img_id]
        img_path = extract_dir / info["file_name"]
        if not img_path.exists():
            continue

        boxes = []
        for ann in annots:
            cat_name = cat_id_to_name[ann["category_id"]]
            cls_id = category_map.get(cat_name.lower())
            if cls_id is None:
                cls_id = normalize_class_id(cat_name)
            if cls_id is None:
                continue
            xc, yc, w, h = coco_bbox_to_yolo(
                ann["bbox"], info["width"], info["height"]
            )
            boxes.append((cls_id, xc, yc, w, h))

        add_sample(samples, src_name, img_path, boxes)

    print(f"  [COCO] {extract_dir.name}: {len(samples)} 张有效图片")
    return samples


def import_coco_zip(zip_path: Path, src_name, category_map):
    extract_dir = RAW_DIR / "extracted" / zip_path.stem
    ensure_dir(extract_dir)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(extract_dir)
    return import_coco_folder(extract_dir, src_name, category_map)


def import_cached_hf_dataset():
    """Read the migrated COCO folders without requiring network access."""
    samples = []
    extracted_root = RAW_DIR / "extracted"
    for split in ("train", "valid", "test"):
        folder = extracted_root / split
        if folder.is_dir():
            samples.extend(import_coco_folder(folder, "hf_garbage", HF_MATERIAL_TO_CLASS))
    return samples


def import_yolo_folder(folder: Path, src_name, class_names=None):
    samples = []
    image_exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

    images_dir = folder / "images"
    labels_dir = folder / "labels"
    if not images_dir.exists():
        images_dir = folder
    if not labels_dir.exists():
        labels_dir = folder

    class_file = folder / "classes.txt"
    if not class_file.exists():
        class_file = labels_dir / "classes.txt"
    if class_file.exists() and class_names is None:
        class_names = [
            line.strip()
            for line in class_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    for img_path in images_dir.rglob("*"):
        if img_path.suffix.lower() not in image_exts:
            continue
        label_path = labels_dir / f"{img_path.stem}.txt"
        if not label_path.exists():
            alt = folder / "labels" / f"{img_path.stem}.txt"
            label_path = alt if alt.exists() else label_path
        if not label_path.exists():
            continue

        boxes = []
        for line in label_path.read_text(encoding="utf-8").splitlines():
            parts = line.strip().split()
            if len(parts) < 5:
                continue
            raw_cls = int(parts[0]) if parts[0].isdigit() else parts[0]
            cls_id = normalize_class_id(raw_cls, class_names)
            if cls_id is None:
                continue
            boxes.append((cls_id, *map(float, parts[1:5])))

        add_sample(samples, src_name, img_path, boxes)

    print(f"  [YOLO] {folder.name}: {len(samples)} 张有效图片")
    return samples


def import_partial_dataset():
    samples = []
    labels_dir = LOCAL_PARTIAL / "labels"
    if not labels_dir.exists():
        return samples

    images_dir = LOCAL_PARTIAL / "images"
    if not images_dir.exists():
        print("  [提示] 部分数据集仅有 labels，请将对应图片放入 部分数据集/images/")
        return samples

    return import_yolo_folder(LOCAL_PARTIAL, "local_partial")


def download_hf_garbage():
    from huggingface_hub import hf_hub_download

    files = []
    for split in ("train", "valid", "test"):
        zip_path = hf_hub_download(
            "keremberke/garbage-object-detection",
            f"data/{split}.zip",
            repo_type="dataset",
        )
        files.append(Path(zip_path))
        print(f"  [下载] HF {split}.zip 就绪")
    return files


def download_roboflow_datasets():
    api_key = os.environ.get("ROBOFLOW_API_KEY", "").strip()
    if not api_key:
        print("  [跳过] 未设置 ROBOFLOW_API_KEY，无法自动下载 Roboflow 四分类数据集")
        print("         注册 https://roboflow.com 获取免费 API Key 后执行:")
        print("         set ROBOFLOW_API_KEY=你的密钥")
        return []

    from roboflow import Roboflow

    rf = Roboflow(api_key=api_key)
    targets = [
        ("person-idvy7", "garbage-recognition-icgj1", 1, "roboflow_garbage_recognition"),
        ("fyp-zulaikha", "waste-classification-kmyf6", 4, "roboflow_waste_classification"),
        ("konder", "rubbish-sort", 1, "roboflow_rubbish_sort"),
    ]

    folders = []
    for workspace, project, version, folder_name in targets:
        try:
            print(f"  [Roboflow] 下载 {workspace}/{project} v{version} ...")
            ds = rf.workspace(workspace).project(project).version(version).download(
                "yolov8", location=str(RAW_DIR / folder_name)
            )
            folders.append(Path(ds.location))
        except Exception as exc:
            print(f"  [警告] Roboflow 下载失败 {project}: {exc}")
    return folders


def scan_local_raw_datasets():
    folders = []
    if not RAW_DIR.exists():
        return folders
    for path in RAW_DIR.iterdir():
        if not path.is_dir() or path.name == "extracted":
            continue
        if (path / "data.yaml").exists() or (path / "images").exists() or list(path.glob("*.txt")):
            folders.append(path)
    return folders


def export_merged_dataset(all_samples, val_ratio=0.2, seed=42):
    random.seed(seed)
    random.shuffle(all_samples)

    if MERGED_DIR.exists():
        shutil.rmtree(MERGED_DIR)
    ensure_dir(MERGED_DIR)
    for split in ("train", "val"):
        ensure_dir(MERGED_DIR / split / "images")
        ensure_dir(MERGED_DIR / split / "labels")

    val_count = max(1, int(len(all_samples) * val_ratio))
    val_samples = all_samples[:val_count]
    train_samples = all_samples[val_count:]

    stats = {"train": {}, "val": {}, "sources": {}}

    def copy_split(split_name, sample_list):
        for idx, sample in enumerate(sample_list):
            ext = sample["image"].suffix.lower()
            filename = f"{sample['source']}_{idx:06d}{ext}"
            dst_img = MERGED_DIR / split_name / "images" / filename
            dst_lbl = MERGED_DIR / split_name / "labels" / f"{Path(filename).stem}.txt"

            shutil.copy2(sample["image"], dst_img)
            write_yolo_label(dst_lbl, sample["boxes"])

            stats["sources"][sample["source"]] = stats["sources"].get(sample["source"], 0) + 1
            for cls_id, *_ in sample["boxes"]:
                stats[split_name][cls_id] = stats[split_name].get(cls_id, 0) + 1

    copy_split("train", train_samples)
    copy_split("val", val_samples)

    yaml_path = ROOT / "waste3.yaml"
    yaml_content = """# 融合后的四分类垃圾检测数据集
# train.py 会在运行时转换为绝对路径
path: merged_dataset
train: train/images
val: val/images

nc: 4
names:
  0: youhai
  1: khs
  2: chuyu
  3: qita

# 中文名称: 有害垃圾, 可回收垃圾, 厨余垃圾, 其他垃圾
"""
    yaml_path.write_text(yaml_content, encoding="utf-8")

    readme = MERGED_DIR / "dataset_info.txt"
    lines = [
        "融合数据集统计",
        "=" * 40,
        f"训练集图片: {len(train_samples)}",
        f"验证集图片: {len(val_samples)}",
        f"总计图片: {len(all_samples)}",
        "",
        "各类别框数量 (train):",
    ]
    for i, cn in enumerate(CLASS_NAMES_CN):
        lines.append(f"  {i} {cn}: {stats['train'].get(i, 0)}")
    lines.extend(["", "各类别框数量 (val):"])
    for i, cn in enumerate(CLASS_NAMES_CN):
        lines.append(f"  {i} {cn}: {stats['val'].get(i, 0)}")
    lines.extend(["", "来源分布:"])
    for src, cnt in sorted(stats["sources"].items()):
        lines.append(f"  {src}: {cnt}")

    missing = [cn for i, cn in enumerate(CLASS_NAMES_CN) if stats["train"].get(i, 0) == 0]
    if missing:
        lines.extend([
            "",
            "⚠ 类别缺失提示:",
            f"  当前缺少: {', '.join(missing)}",
            "  补充方法 (任选其一):",
            "  1. 设置 Roboflow API Key 后重新运行 merge_dataset.py",
            "     set ROBOFLOW_API_KEY=你的密钥",
            "  2. 手动下载四分类2739张数据集，解压到:",
            f"     {RAW_DIR / 'cn_4class' / 'images'}",
            f"     {RAW_DIR / 'cn_4class' / 'labels'}",
            "     下载: https://gitcode.com/open-source-toolkit/3943f",
            "     或 Roboflow: garbage-recognition-icgj1 (5800张)",
        ])

    readme.write_text("\n".join(lines), encoding="utf-8")

    return len(train_samples), len(val_samples), yaml_path


def repair_existing_annotations(dataset_root=MERGED_DIR):
    """Remove invalid or degenerate boxes from an exported dataset."""
    changed_files = 0
    removed_boxes = 0
    for split in ("train", "val"):
        labels_dir = dataset_root / split / "labels"
        for label_path in labels_dir.glob("*.txt"):
            original_lines = [
                line.strip()
                for line in label_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            valid_lines = []
            for line in original_lines:
                parts = line.split()
                is_valid = False
                if len(parts) == 5:
                    try:
                        class_id = int(parts[0])
                        values = list(map(float, parts[1:]))
                        is_valid = (
                            0 <= class_id < len(CLASS_NAMES)
                            and all(0 <= value <= 1 for value in values)
                            and values[2] > 0
                            and values[3] > 0
                        )
                    except ValueError:
                        is_valid = False
                if is_valid:
                    valid_lines.append(line)
                else:
                    removed_boxes += 1

            if valid_lines != original_lines:
                label_path.write_text(
                    "\n".join(valid_lines) + ("\n" if valid_lines else ""),
                    encoding="utf-8",
                )
                changed_files += 1
    return changed_files, removed_boxes


def parse_args():
    parser = argparse.ArgumentParser(description="融合 YOLO 四分类垃圾数据集")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="仅使用已迁移到 raw_datasets 的缓存和本地数据，不访问网络",
    )
    parser.add_argument("--val-ratio", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--repair-only",
        action="store_true",
        help="只清理现有 merged_dataset 中的非法或零面积标注，不重新融合",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    if not 0 < args.val_ratio < 1:
        raise ValueError("--val-ratio 必须在 0 和 1 之间")
    if args.repair_only:
        changed_files, removed_boxes = repair_existing_annotations()
        print(f"修复完成: 修改 {changed_files} 个标签文件，移除 {removed_boxes} 个无效框")
        return

    print("=" * 50)
    print("垃圾分类数据集下载与融合")
    print("=" * 50)

    ensure_dir(RAW_DIR)
    all_samples = []

    # 1. HuggingFace 10464 张 (厨余+可回收)
    if args.offline:
        print("\n[1/5] 导入已迁移的 HuggingFace COCO 缓存 ...")
        all_samples.extend(import_cached_hf_dataset())
    else:
        print("\n[1/5] 下载 HuggingFace garbage-object-detection ...")
        try:
            hf_zips = download_hf_garbage()
            for zip_path in hf_zips:
                all_samples.extend(import_coco_zip(zip_path, "hf_garbage", HF_MATERIAL_TO_CLASS))
        except Exception as exc:
            print(f"  [警告] HF 数据集处理失败: {exc}")

    # 2. Roboflow 四分类 (可选)
    print("\n[2/5] 下载 Roboflow 四分类数据集 (可选) ...")
    rf_folders = [] if args.offline else download_roboflow_datasets()
    for folder in rf_folders:
        all_samples.extend(import_yolo_folder(folder, folder.name))

    # 3. 本地 raw_datasets 手动数据集
    print("\n[3/5] 扫描 raw_datasets 本地数据集 ...")
    for folder in scan_local_raw_datasets():
        if folder.name.startswith("roboflow_"):
            continue  # 已在步骤2处理
        all_samples.extend(import_yolo_folder(folder, folder.name))

    # 4. 用户下载的四分类 2739 张数据集
    print("\n[4/5] 导入 yolo垃圾分类数据集 ...")
    if LOCAL_CN_4CLASS.exists():
        all_samples.extend(import_yolo_folder(LOCAL_CN_4CLASS, "cn_4class"))
    else:
        print("  [跳过] 未找到 yolo垃圾分类数据集 文件夹")

    # 5. 项目自带部分数据集
    print("\n[5/5] 导入项目部分数据集 ...")
    all_samples.extend(import_partial_dataset())

    if not all_samples:
        print("\n未找到可用样本！请检查网络或手动下载数据集到 raw_datasets/")
        print("推荐手动下载（四分类 2739 张）放到:")
        print(f"  {RAW_DIR / 'cn_4class' / 'images'}")
        print(f"  {RAW_DIR / 'cn_4class' / 'labels'}")
        return

    # 去重：同路径图片只保留一份
    seen = set()
    unique_samples = []
    for s in all_samples:
        key = str(s["image"].resolve())
        if key in seen:
            continue
        seen.add(key)
        unique_samples.append(s)

    train_n, val_n, yaml_path = export_merged_dataset(
        unique_samples,
        val_ratio=args.val_ratio,
        seed=args.seed,
    )
    print("\n" + "=" * 50)
    print("融合完成!")
    print(f"  训练集: {train_n} 张")
    print(f"  验证集: {val_n} 张")
    print(f"  总计:   {len(unique_samples)} 张")
    print(f"  配置:   {yaml_path}")
    print(f"  统计:   {MERGED_DIR / 'dataset_info.txt'}")
    print("\n训练命令:")
    print("  yolo detect train data=waste3.yaml model=yolov8n.pt epochs=100 imgsz=640")
    print("=" * 50)


if __name__ == "__main__":
    main()
