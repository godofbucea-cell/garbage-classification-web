<div align="center">

# 🗑️ 基于 YOLO26m 的垃圾分类智能识别平台
### Garbage Classification Web Platform · 浏览器摄像头实时识别 · YOLO26m 服务端推理

![Vue 3](https://img.shields.io/badge/Frontend-Vue%203%20%2B%20Vite-42b883)
![Flask](https://img.shields.io/badge/Backend-Flask-000000)
![YOLO26m](https://img.shields.io/badge/Detector-YOLO26m-00a3e0)
![JWT](https://img.shields.io/badge/Auth-JWT-orange)
![SQLite](https://img.shields.io/badge/Database-SQLite-003b57)

**打开浏览器，对准摄像头，垃圾类别即刻呈现。**

</div>

---

## ✨ 项目简介

这是一个面向真实使用场景的 **垃圾分类 Web 识别平台**（毕业实习项目）。用户无需安装任何客户端，在浏览器中授权摄像头后即可进行实时识别；系统以 **YOLO26m** 目标检测模型为核心，在服务端将画面中的垃圾定位并归入 **有害垃圾、可回收垃圾、厨余垃圾、其他垃圾** 四大类，同时自动沉淀识别历史，方便回溯与管理。

YOLO26m 使用经过规则审计和全量人工复核的四分类数据集训练，验证集 **mAP@0.5:0.95 为 0.5918**，**Precision 为 0.8403**。平台采用前后端分离架构，集成了用户体系、管理员后台与识别记录管理，打通了从数据清洗、模型训练、推理服务到 Web 交互的完整链路。边缘硬件端使用同一数据集训练的 YOLO26n，详见[生活垃圾智能分类分拣系统](https://github.com/godofbucea-cell/garbage-sorting-system)。

> **English:** A browser-based waste classification platform. The Vue 3 frontend streams camera frames to a Flask backend, where an Ultralytics **YOLO26m** detector trained on a cleaned and human-reviewed dataset localizes and classifies waste into four categories (hazardous, recyclable, kitchen, other). Includes JWT authentication, recognition history and an admin dashboard.

## 🖼️ 项目展示与效果截图

### Web 识别检测界面

![垃圾分类 Web 识别检测界面](media/demo_screenshot.jpg)

### YOLO26m 验证集检测效果

![YOLO26m 验证集检测效果](docs/assets/yolo26m_val_pred.jpg)

### 四分类数据集示例

![有害垃圾、可回收垃圾、厨余垃圾与其他垃圾数据集示例](garbage_classification_frontend/src/assets/dataset-four-class.jpg)

## 🚀 核心亮点

- 🎥 **摄像头优先的实时识别**：浏览器采集画面并逐帧提交，后端返回检测框、类别与置信度，前端实时叠加渲染。
- 🧠 **YOLO26m 服务端四分类检测**：面向网页服务端的高精度检测模型，自动选择 CUDA / Apple MPS / CPU 推理设备。
- 🧹 **高质量训练数据**：结合标注规则审计、感知哈希去重与 Web 人工复核，并对有害垃圾和其他垃圾进行 4× 过采样。
- 🎯 **稳定事件才记录**：同一类别连续稳定出现多帧后才写入一次识别历史和快照；目标持续停留不会重复写库，离开画面后重新布防，让历史记录清晰可读。
- 🔐 **完整的用户与权限体系**：注册 / 登录、JWT 鉴权、个人识别历史；管理员可管理用户、识别记录与系统日志。
- 🔌 **多种调用方式**：除实时摄像头外，提供静态单图与批量识别 API。

## 🏗️ 系统架构

```mermaid
flowchart LR
    A[浏览器摄像头 / 图片上传] --> B[Vue 3 前端]
    B -->|HTTP 请求 + JWT| C[Flask 后端]
    C --> D[YOLO26m 推理服务]
    D --> E[边界框、类别与置信度]
    E --> B
    E --> F[稳定事件判定]
    F --> G[SQLite 识别历史与快照]
    G --> H[用户历史记录 / 管理员后台]
```

Web 端与边缘端共享四分类标签体系：网页服务端采用 **YOLO26m**，边缘硬件分拣采用 **YOLO26n**，两端使用同一份清洗后的训练数据。

## 🛠️ 技术栈

| 层级 | 技术 |
|---|---|
| 前端 | Vue 3、Vite、Vue Router、Axios、Bootstrap 5 |
| 后端 | Python、Flask、Flask-SQLAlchemy、PyJWT、SQLite |
| 视觉模型 | PyTorch、**Ultralytics YOLO26m**（ultralytics 8.4.264），输入尺寸 640，四分类目标检测 |
| 数据质检 | 静态标注审计、感知哈希（dHash）、Web 人工复核台 |

| ID | 模型标签 | 显示名称 |
|---:|---|---|
| 0 | `youhai` | 有害垃圾 |
| 1 | `khs` | 可回收垃圾 |
| 2 | `chuyu` | 厨余垃圾 |
| 3 | `qita` | 其他垃圾 |

## 🧹 数据集构建

1. **规则审计**：静态审计发现 **1,820** 处标注异常，包括全图大框、极小噪点框、重复框、极端长宽比框和跨类别冲突框；感知哈希（dHash）发现 **37** 张与训练集近重复的验证集图像。自动清洗移除异常标注及泄露、冲突样本。
2. **人工复核**：通过本地 Web 审核台对 **1,142** 张全图大框样本进行全量复核，剔除 **926** 张脏图（脏图率 **81.1%**），保留 **216** 张真实近景特写。
3. **均衡采样**：清洗后得到 **9,837** 张训练图像（56,961 个标注框）和 **2,406** 张验证图像（13,750 个标注框）。训练时，对包含有害垃圾或其他垃圾的图像进行 **4×** 过采样。

## 📊 模型表现

`web_clean50_26m`（YOLO26m）测试设备为 NVIDIA RTX 4060 Laptop（8 GB）。

| Precision | Recall | **mAP@0.5** | mAP@0.5:0.95 | 单帧推理 |
|:---:|:---:|:---:|:---:|:---:|
| 0.8403 | 0.7307 | **0.8175** | 0.5918 | 12.69 ms |

各类别 AP@0.5：

| 有害垃圾 `youhai` | 可回收垃圾 `khs` | 厨余垃圾 `chuyu` | 其他垃圾 `qita` |
|---:|---:|---:|---:|
| 0.9556 | 0.7912 | 0.6793 | 0.8437 |

### 端云模型对比

| 部署位置 | 实验 | 模型 | mAP@0.5 | mAP@0.5:0.95 | Precision | Recall | 单帧推理 |
|---|---|---|---:|---:|---:|---:|---:|
| 边缘硬件端 | `clean50_26n` | YOLO26n | **0.8207** | 0.5884 | 0.8296 | **0.7591** | **6.98 ms** |
| 网页服务端 | `web_clean50_26m` | **YOLO26m** | 0.8175 | **0.5918** | **0.8403** | 0.7307 | 12.69 ms |

YOLO26n 延迟更低，适合边缘硬件端；YOLO26m 在更严格的 mAP@0.5:0.95 与 Precision 上更高，厨余垃圾（0.6793）和可回收垃圾（0.7912）的 AP@0.5 也高于 YOLO26n（分别为 0.6641 与 0.7857），作为网页服务端模型。边缘端数据清洗与训练细节见[生活垃圾智能分类分拣系统](https://github.com/godofbucea-cell/garbage-sorting-system)。

## 🧪 YOLO26m 训练与评估

| 配置 | 参数 |
|---|---|
| 初始权重 | `yolo26m.pt` |
| 训练轮数 / 批次 | 50 epochs / batch 8 |
| 输入尺寸 | 640 |
| 训练策略 | AMP 混合精度、余弦退火学习率，patience 15 |
| 数据采样与增强 | 少数类 4× 过采样；Copy-Paste 0.1、MixUp 0.1，最后 10 轮关闭 Mosaic |
| 运行环境 | Python 3.11、PyTorch 2.6.0、Ultralytics 8.4.264 |

准备包含 `train/images`、`train/labels`、`val/images` 和 `val/labels` 的四分类数据集 `clean_data_v1/`，将以下代码保存为仓库根目录下的 `train_yolo26m.py`，运行 `python train_yolo26m.py`：

```python
import shutil
from pathlib import Path
import yaml
from ultralytics import YOLO

root = Path("clean_data_v1").resolve()
entries = []
for image in sorted((root / "train" / "images").iterdir()):
    if image.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
        continue
    label = root / "train" / "labels" / f"{image.stem}.txt"
    classes = set()
    if label.exists():
        for line in label.read_text(encoding="utf-8", errors="ignore").splitlines():
            parts = line.split()
            if len(parts) == 5:
                classes.add(int(parts[0]))
    entries.extend([str(image)] * (4 if classes & {0, 3} else 1))

train_list = Path("train_oversampled.txt").resolve()
train_list.write_text("\n".join(entries) + "\n", encoding="utf-8")
config = Path("data_yolo26.yaml").resolve()
config.write_text(yaml.safe_dump({
    "path": root.as_posix(),
    "train": train_list.as_posix(),
    "val": "val/images",
    "names": ["youhai", "khs", "chuyu", "qita"],
}), encoding="utf-8")

model = YOLO("yolo26m.pt")
model.train(
    data=str(config), device="0", imgsz=640, epochs=50, batch=8,
    workers=4, amp=True, cos_lr=True, close_mosaic=10, patience=15,
    copy_paste=0.1, mixup=0.1, seed=405,
    project=str(Path("runs").resolve()), name="web_clean50_26m", plots=True,
)

best_path = Path(model.trainer.save_dir) / "weights" / "best.pt"
YOLO(best_path).val(data=str(config), device="0", imgsz=640, batch=1, workers=0, plots=True)

target = Path("model_training/runs/detect/waste4class_26m/weights/best.pt")
target.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(best_path, target)
```

命令行单图推理：

```bash
yolo detect predict model=model_training/runs/detect/waste4class_26m/weights/best.pt source=garbage_classification_frontend/src/assets/dataset-four-class.jpg imgsz=640 conf=0.20 iou=0.60 save=True
```

## 📁 目录结构

```text
.
├── docs/assets/                        # YOLO26m 验证集检测效果
├── garbage_classification/backend/     # Flask 后端：路由、数据模型、JWT、YOLO26m 推理服务
├── garbage_classification_frontend/    # Vue 3 前端：摄像头识别、历史、管理后台
├── model_training/                     # YOLO26m 数据质检、人工复核与训练脚本
├── legacy/                             # 旧版训练脚本、旧权重与旧训练结果（对照组）
├── media/                              # Web 识别界面截图
├── requirements.txt                    # Web 服务依赖
└── README.md
```

训练完成后，YOLO26m 权重保存至 `model_training/runs/detect/waste4class_26m/weights/best.pt`。训练数据集、YOLO26m 训练权重、本地 SQLite 数据库与用户上传文件未包含在仓库中；数据库会在首次启动时自动创建。

## ⚡ 快速开始

环境要求：Python 3.11、Node.js 18+。摄像头功能需在 `localhost` 或 HTTPS 下使用。

**1. 安装依赖**

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install torch==2.6.0 torchvision==0.21.0 ultralytics==8.4.264 pyyaml
```

按照“YOLO26m 训练与评估”一节训练模型，或将已有的 YOLO26m 四分类权重放到 `model_training/runs/detect/waste4class_26m/weights/best.pt`。

**2. 启动后端**

Linux / macOS：

```bash
export YOLO_MODEL_PATH="$PWD/model_training/runs/detect/waste4class_26m/weights/best.pt"

# 可选：首次启动时创建管理员（密码至少 8 位）
export ADMIN_PASSWORD='请设置一个强密码'
# 部署时建议设置随机密钥；未设置时每次启动自动随机生成
export SECRET_KEY=$(python -c "import secrets;print(secrets.token_hex(32))")
export JWT_SECRET=$(python -c "import secrets;print(secrets.token_hex(32))")

python -m garbage_classification.backend.app     # http://localhost:5001
```

Windows PowerShell：

```powershell
$env:YOLO_MODEL_PATH = (Resolve-Path ".\model_training\runs\detect\waste4class_26m\weights\best.pt").Path
python -m garbage_classification.backend.app
```

后端通过 `YOLO_MODEL_PATH` 加载 YOLO26m 权重；检测阈值可由 `YOLO_CONFIDENCE`（默认 0.20）和 `YOLO_IOU`（默认 0.60）调整。

**3. 启动前端**

```bash
cd garbage_classification_frontend
npm install
npm run dev
```

## 🔒 安全说明

- 代码中不含默认管理员密码，管理员通过环境变量 `ADMIN_PASSWORD` 创建。
- `SECRET_KEY` / `JWT_SECRET` 支持通过环境变量配置。

## 📄 许可证

本项目暂未指定开源许可证，保留所有权利。所依赖的 Ultralytics YOLO26 采用 AGPL-3.0 许可证。
