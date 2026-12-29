# -*- coding: utf-8 -*-
"""Short GPU vs CPU training speed benchmark for YOLOv8n."""
from __future__ import annotations

import json
import platform
import time
from pathlib import Path

import torch
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parent
PRETRAINED = ROOT / "pretrained" / "yolov8n.pt"
OUT = ROOT / "_bench_gpu_cpu.json"

from train import build_runtime_data_config  # noqa: E402


def env_info() -> dict:
    info = {
        "python": platform.python_version(),
        "torch": torch.__version__,
        "cuda_build": torch.version.cuda,
        "cuda_available": torch.cuda.is_available(),
        "cpu": "Intel Core i9-14900HX (24C/32T)",
    }
    if torch.cuda.is_available():
        props = torch.cuda.get_device_properties(0)
        info["gpu"] = torch.cuda.get_device_name(0)
        info["vram_gb"] = round(props.total_memory / 1024**3, 2)
        info["compute_capability"] = f"{props.major}.{props.minor}"
        try:
            import subprocess

            smi = subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=driver_version",
                    "--format=csv,noheader",
                ],
                text=True,
            ).strip()
            info["nvidia_driver"] = smi
        except Exception:
            info["nvidia_driver"] = None
    return info


def run_one(device: str, epochs: int = 1, fraction: float = 0.03, batch: int = 8) -> dict:
    name = f"bench_{device.replace(':', '')}"
    data_yaml = build_runtime_data_config()
    model = YOLO(str(PRETRAINED))
    t0 = time.perf_counter()
    results = model.train(
        data=str(data_yaml),
        epochs=epochs,
        imgsz=640,
        batch=batch,
        workers=0 if device == "cpu" else 4,
        device=device,
        project=str(ROOT / "runs" / "detect"),
        name=name,
        exist_ok=True,
        pretrained=True,
        fraction=fraction,
        plots=False,
        save=False,
        val=True,
        verbose=False,
        amp=(device != "cpu"),
    )
    elapsed = time.perf_counter() - t0
    metrics = {}
    try:
        metrics = {
            "map50": float(results.results_dict.get("metrics/mAP50(B)", 0) or 0),
            "map50_95": float(results.results_dict.get("metrics/mAP50-95(B)", 0) or 0),
            "precision": float(results.results_dict.get("metrics/precision(B)", 0) or 0),
            "recall": float(results.results_dict.get("metrics/recall(B)", 0) or 0),
        }
    except Exception:
        pass
    return {
        "device": device,
        "epochs": epochs,
        "fraction": fraction,
        "batch": batch,
        "elapsed_sec": round(elapsed, 1),
        "sec_per_epoch": round(elapsed / max(epochs, 1), 1),
        "metrics": metrics,
    }


def main():
    # Make data path work from model_training dir
    import os

    os.chdir(ROOT)
    info = env_info()
    print("ENV", json.dumps(info, ensure_ascii=False))

    # Small subset so CPU finishes in reasonable time
    fraction = 0.03
    epochs = 1
    batch = 8

    gpu = run_one("0", epochs=epochs, fraction=fraction, batch=batch)
    print("GPU", gpu)
    cpu = run_one("cpu", epochs=epochs, fraction=fraction, batch=batch)
    print("CPU", cpu)

    speedup = round(cpu["elapsed_sec"] / gpu["elapsed_sec"], 2) if gpu["elapsed_sec"] else None
    # Extrapolate full training: original used full data 40 epochs
    # fraction 0.05 => scale time * (1/0.05) * 40 for rough estimate
    scale = (1.0 / fraction) * 40
    payload = {
        "env": info,
        "protocol": {
            "model": "YOLOv8n",
            "imgsz": 640,
            "batch": batch,
            "epochs": epochs,
            "fraction": fraction,
            "note": "同配置短训对比；全量 40 轮为按比例粗估，非实际全量 CPU 训练",
        },
        "gpu_run": gpu,
        "cpu_run": cpu,
        "speedup_x": speedup,
        "estimate_full_40ep_hours": {
            "gpu": round(gpu["elapsed_sec"] * scale / 3600, 2),
            "cpu": round(cpu["elapsed_sec"] * scale / 3600, 2),
        },
        "reference_full_gpu_metrics": {
            "source": "runs/detect/waste4class (device=auto, amp=true, 40 epochs)",
            "map50": 0.7585,
            "map50_95": 0.5278,
            "precision": 0.7815,
            "recall": 0.6622,
        },
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", OUT)


if __name__ == "__main__":
    main()
