"""YOLO26m 四分类垃圾检测服务。

本模块只负责模型加载、推理、结果绘制和实时记录去重，不包含任何桌面 UI。
"""

from __future__ import annotations

import io
import os
import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image as PILImage
from PIL import ImageDraw, ImageFont


MODEL_CLASS_NAMES = {
    "youhai": "有害垃圾",
    "khs": "可回收垃圾",
    "chuyu": "厨余垃圾",
    "qita": "其他垃圾",
}

CATEGORY_COLORS = {
    "youhai": (255, 0, 0),
    "khs": (0, 200, 0),
    "chuyu": (255, 140, 0),
    "qita": (128, 128, 128),
}


class YoloService:
    """Thread-safe wrapper around the migrated Ultralytics YOLO26m model."""

    def __init__(
        self,
        model_path: Path,
        project_root: Path,
        confidence: float = 0.20,
        iou: float = 0.60,
        confirm_frames: int = 3,
        record_cooldown: float = 2.5,
    ):
        self.project_root = Path(project_root).resolve()
        self.model_path = Path(model_path).resolve()
        self.confidence = max(0.01, min(1.0, float(confidence)))
        self.iou = max(0.01, min(1.0, float(iou)))
        self.confirm_frames = max(1, int(confirm_frames))
        self.record_cooldown = max(0.0, float(record_cooldown))

        if not self.model_path.is_file():
            raise FileNotFoundError(f"未找到 YOLO26m 模型权重: {self.model_path}")

        # Ultralytics 会在导入期创建 settings.json。将其限定在项目目录，
        # 避免服务器账户或受限环境无法写入用户配置目录。
        config_dir = self.project_root / ".yolo_config"
        config_dir.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("YOLO_CONFIG_DIR", str(config_dir))

        import torch
        from ultralytics import YOLO

        if torch.cuda.is_available():
            self.device = 0
            self.device_name = f"cuda:{torch.cuda.current_device()}"
        elif getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
            self.device = "mps"
            self.device_name = "mps"
        else:
            self.device = "cpu"
            self.device_name = "cpu"

        self.model = YOLO(str(self.model_path))
        self.model_names = self._normalize_model_names(self.model.names)
        self._validate_model_classes()

        # Ultralytics/PyTorch model instances are not guaranteed to be safe for
        # simultaneous predict calls from Flask worker threads.
        self._inference_lock = threading.Lock()
        self._record_lock = threading.Lock()
        self._record_states = {}

        print(f"YOLO26m 模型文件: {self.model_path}")
        print(f"YOLO26m 推理设备: {self.device_name}")
        print(f"YOLO26m 类别: {self.model_names}")

    @staticmethod
    def _normalize_model_names(names):
        if isinstance(names, dict):
            return {int(key): str(value) for key, value in names.items()}
        if isinstance(names, (list, tuple)):
            return {index: str(value) for index, value in enumerate(names)}
        return {}

    def _validate_model_classes(self):
        actual = {name.lower() for name in self.model_names.values()}
        expected = set(MODEL_CLASS_NAMES)
        if actual != expected:
            raise ValueError(
                "模型类别与网页四分类不一致。"
                f"期望 {sorted(expected)}，实际 {sorted(actual)}"
            )

    @staticmethod
    def _load_chinese_font(size=18):
        for font_path in (
            "C:/Windows/Fonts/msyh.ttc",
            "C:/Windows/Fonts/simhei.ttf",
            "/System/Library/Fonts/PingFang.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        ):
            if os.path.exists(font_path):
                try:
                    return ImageFont.truetype(font_path, size)
                except OSError:
                    continue
        return ImageFont.load_default()

    @staticmethod
    def _open_image(img_bytes: bytes):
        if not img_bytes:
            raise ValueError("图像内容为空")
        try:
            return PILImage.open(io.BytesIO(img_bytes)).convert("RGB")
        except Exception as exc:
            raise ValueError("无法解析图像，请使用有效的 JPG、JPEG 或 PNG 文件") from exc

    def _predict(self, image: PILImage.Image):
        with self._inference_lock:
            predictions = self.model.predict(
                source=np.asarray(image),
                conf=self.confidence,
                iou=self.iou,
                imgsz=640,
                device=self.device,
                verbose=False,
            )
        return predictions[0] if predictions else None

    def _parse_result(self, prediction):
        if prediction is None or prediction.boxes is None:
            return []

        names = self._normalize_model_names(prediction.names)
        xyxy_values = prediction.boxes.xyxy.detach().cpu().tolist()
        confidence_values = prediction.boxes.conf.detach().cpu().tolist()
        class_values = prediction.boxes.cls.detach().cpu().tolist()

        results = []
        for xyxy, confidence, class_id in zip(
            xyxy_values, confidence_values, class_values
        ):
            class_index = int(class_id)
            model_name = names.get(class_index, str(class_index)).lower()
            display_name = MODEL_CLASS_NAMES.get(model_name, model_name)
            results.append({
                "class": class_index,
                "class_name": display_name,
                "model_class_name": model_name,
                "confidence": float(confidence),
                "bbox": [round(float(value), 2) for value in xyxy],
            })

        return sorted(results, key=lambda item: item["confidence"], reverse=True)

    def _draw_results(self, image: PILImage.Image, results):
        rendered = image.copy()
        draw = ImageDraw.Draw(rendered)
        font = self._load_chinese_font(22)

        for item in results:
            x1, y1, x2, y2 = [int(value) for value in item["bbox"]]
            model_name = item["model_class_name"]
            color = CATEGORY_COLORS.get(model_name, (40, 167, 69))
            label = f"{item['class_name']} {item['confidence']:.0%}"

            draw.rectangle((x1, y1, x2, y2), outline=color, width=3)
            text_box = draw.textbbox((0, 0), label, font=font)
            text_width = text_box[2] - text_box[0]
            text_height = text_box[3] - text_box[1]
            text_y = max(0, y1 - text_height - 8)
            draw.rectangle(
                (x1, text_y, x1 + text_width + 8, text_y + text_height + 6),
                fill=color,
            )
            draw.text((x1 + 4, text_y + 2), label, fill=(255, 255, 255), font=font)

        return rendered

    def detect(self, img_bytes: bytes):
        image = self._open_image(img_bytes)
        prediction = self._predict(image)
        results = self._parse_result(prediction)
        return results, self._draw_results(image, results)

    def detect_realtime(self, img_bytes: bytes, user_key=None):
        """Detect one browser camera frame while preserving frame coordinates."""
        results, rendered = self.detect(img_bytes)
        top_confidence = results[0]["confidence"] if results else 0.0
        return results, rendered, top_confidence

    def should_record(self, user_key, results, now=None):
        """Return True once for each stable object presentation.

        A class must be the top result for ``confirm_frames`` consecutive frames.
        It is not recorded again until the view has been empty or a different
        class becomes stable. The cooldown prevents quick remove/reinsert noise.
        """
        key = str(user_key or "anonymous")
        current_time = float(now if now is not None else time.monotonic())

        with self._record_lock:
            state = self._record_states.setdefault(key, {
                "candidate": None,
                "candidate_count": 0,
                "active": None,
                "empty_count": 0,
                "last_recorded": None,
                "last_recorded_at": 0.0,
            })

            if not results:
                state["empty_count"] += 1
                state["candidate"] = None
                state["candidate_count"] = 0
                if state["empty_count"] >= 2:
                    state["active"] = None
                return False

            state["empty_count"] = 0
            signature = results[0].get("model_class_name") or results[0].get("class_name")

            if signature == state["active"]:
                return False

            if signature == state["candidate"]:
                state["candidate_count"] += 1
            else:
                state["candidate"] = signature
                state["candidate_count"] = 1

            if state["candidate_count"] < self.confirm_frames:
                return False

            within_cooldown = (
                signature == state["last_recorded"]
                and current_time - state["last_recorded_at"] < self.record_cooldown
            )
            state["active"] = signature
            state["candidate"] = None
            state["candidate_count"] = 0
            if within_cooldown:
                return False

            state["last_recorded"] = signature
            state["last_recorded_at"] = current_time
            return True

    def status(self):
        return {
            "ready": True,
            "model": self.model_path.name,
            "device": self.device_name,
            "confidence_threshold": self.confidence,
            "iou_threshold": self.iou,
            "confirm_frames": self.confirm_frames,
            "record_cooldown_seconds": self.record_cooldown,
            "classes": [
                {
                    "id": class_id,
                    "code": model_name,
                    "name": MODEL_CLASS_NAMES[model_name.lower()],
                }
                for class_id, model_name in sorted(self.model_names.items())
            ],
        }
