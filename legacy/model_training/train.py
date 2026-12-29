"""训练迁移后的 YOLOv8 四分类垃圾检测模型。"""

import argparse
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
DATA_CONFIG = ROOT / "waste3.yaml"
DATASET_DIR = ROOT / "merged_dataset"
PRETRAINED_MODEL = ROOT / "pretrained" / "yolov8n.pt"
RUNS_DIR = ROOT / "runs" / "detect"


def build_runtime_data_config():
    """Build an absolute-path YAML so training works from any current directory."""
    if not DATA_CONFIG.is_file():
        raise FileNotFoundError(f"找不到数据配置: {DATA_CONFIG}")
    if not (DATASET_DIR / "train" / "images").is_dir():
        raise FileNotFoundError(f"找不到融合训练集: {DATASET_DIR}")

    config = yaml.safe_load(DATA_CONFIG.read_text(encoding="utf-8"))
    config["path"] = DATASET_DIR.as_posix()
    runtime_config = ROOT / ".waste3.runtime.yaml"
    runtime_config.write_text(
        yaml.safe_dump(config, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return runtime_config


def parse_args():
    parser = argparse.ArgumentParser(description="训练 YOLOv8 四分类垃圾检测模型")
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--device", default=None, help="例如 0、cpu；默认自动选择")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--name", default="waste4class")
    return parser.parse_args()


def main():
    args = parse_args()
    config_dir = ROOT / ".yolo_config"
    config_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("YOLO_CONFIG_DIR", str(config_dir))

    from ultralytics import YOLO

    model_source = PRETRAINED_MODEL if PRETRAINED_MODEL.is_file() else "yolov8n.pt"
    model = YOLO(str(model_source))
    train_args = {
        "data": str(build_runtime_data_config()),
        "epochs": args.epochs,
        "imgsz": args.imgsz,
        "batch": args.batch,
        "workers": args.workers,
        "project": str(RUNS_DIR),
        "name": args.name,
        "exist_ok": True,
    }
    if args.device:
        train_args["device"] = args.device
    model.train(**train_args)

    best_path = RUNS_DIR / args.name / "weights" / "best.pt"
    print("\n训练完成，最佳权重位于:")
    print(f"  {best_path}")


if __name__ == "__main__":
    main()
