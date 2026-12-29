<div align="center">

# 🗑️ 垃圾分类智能识别平台
### Garbage Classification Web Platform · 浏览器摄像头实时识别 · YOLOv8

![Vue 3](https://img.shields.io/badge/Frontend-Vue%203%20%2B%20Vite-42b883)
![Flask](https://img.shields.io/badge/Backend-Flask-000000)
![YOLOv8](https://img.shields.io/badge/Detector-YOLOv8n-00a3e0)
![JWT](https://img.shields.io/badge/Auth-JWT-orange)
![SQLite](https://img.shields.io/badge/Database-SQLite-003b57)

**打开浏览器，对准摄像头，垃圾类别即刻呈现。**

</div>

---

## ✨ 项目简介

这是一个面向真实使用场景的 **垃圾分类 Web 识别平台**（毕业实习项目）。用户无需安装任何客户端，在浏览器中授权摄像头后即可进行实时识别；系统以 **YOLOv8n** 目标检测模型为核心，将画面中的垃圾定位并归入 **有害垃圾、可回收垃圾、厨余垃圾、其他垃圾** 四大类，同时自动沉淀识别历史，方便回溯与管理。

平台采用前后端分离架构，集成了用户体系、管理员后台与识别记录管理，打通了从模型训练、推理服务到 Web 交互的完整链路。

> **English:** A browser-based waste classification platform. The Vue 3 frontend streams camera frames to a Flask backend, where an Ultralytics **YOLOv8n** detector localizes and classifies waste into four categories (hazardous, recyclable, kitchen, other). Includes JWT authentication, recognition history, an admin dashboard, training scripts, training curves and trained weights.

## 🖼️ 项目展示与效果截图

### Web 识别检测界面

![垃圾分类 Web 识别检测界面](media/demo_screenshot.jpg)

### YOLO26m 验证集检测效果

![YOLO26m 验证集检测效果](docs/assets/yolo26m_val_pred.jpg)

### 四分类数据集示例

![有害垃圾、可回收垃圾、厨余垃圾与其他垃圾数据集示例](garbage_classification_frontend/src/assets/dataset-four-class.jpg)

## 🚀 核心亮点

- 🎥 **摄像头优先的实时识别**：浏览器采集画面并逐帧提交，后端返回检测框、类别与置信度，前端实时叠加渲染。
- 🧠 **YOLOv8n 四分类检测**：轻量级模型，自动选择 CUDA / Apple MPS / CPU 推理设备。
- 🎯 **稳定事件才记录**：同一类别连续稳定出现多帧后才写入一次识别历史和快照；目标持续停留不会重复写库，离开画面后重新布防，让历史记录清晰可读。
- 🔐 **完整的用户与权限体系**：注册 / 登录、JWT 鉴权、个人识别历史；管理员可管理用户、识别记录与系统日志。
- 🔌 **多种调用方式**：除实时摄像头外，保留静态单图与批量识别 API。
- 🧪 **训练链路齐全**：数据集融合、标注校验、标注预览、训练与评估脚本，以及完整的训练曲线和权重。

## 🛠️ 技术栈

| 层级 | 技术 |
|---|---|
| 前端 | Vue 3、Vite、Vue Router、Axios、Bootstrap 5 |
| 后端 | Python、Flask、Flask-SQLAlchemy、PyJWT、SQLite |
| 视觉模型 | Ultralytics YOLOv8n（ultralytics 8.3.0），输入尺寸 640，四分类目标检测 |

| ID | 模型标签 | 显示名称 |
|---:|---|---|
| 0 | `youhai` | 有害垃圾 |
| 1 | `khs` | 可回收垃圾 |
| 2 | `chuyu` | 厨余垃圾 |
| 3 | `qita` | 其他垃圾 |

## 📊 模型表现

以下指标来自仓库内 `model_training/runs/detect/waste4class/results.csv` 记录的一次 YOLOv8n 训练（40 epochs，batch 8，imgsz 640），取验证集上 mAP@0.5 最佳的第 39 轮：

| Precision | Recall | **mAP@0.5** | mAP@0.5:0.95 |
|:---:|:---:|:---:|:---:|
| 0.780 | 0.665 | **0.760** | 0.528 |

![训练曲线](model_training/runs/detect/waste4class/results.png)

| 验证集预测效果 | 归一化混淆矩阵 |
|:---:|:---:|
| ![验证集预测](model_training/runs/detect/waste4class/val_batch0_pred.jpg) | ![混淆矩阵](model_training/runs/detect/waste4class/confusion_matrix_normalized.png) |


## 🧠 网页服务端模型升级：YOLO26m

网页服务端检测模型由基线 **YOLOv8n** 升级为 **YOLO26m**（实验名 `web_clean50_26m`）。训练数据与边缘硬件端 YOLO26n 相同：经两层脏数据审计和全量人工复核后的清洗集，**9,837** 张训练图像、**2,406** 张验证图像，少数类 **4×** 过采样。

### `web_clean50_26m` 实测指标

测试设备为 NVIDIA RTX 4060 Laptop。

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
| 边缘硬件端 | `clean50_26n` | YOLO26n | 0.8207 | 0.5884 | 0.8296 | 0.7591 | **6.98 ms** |
| 网页服务端 | `web_clean50_26m` | **YOLO26m** | 0.8175 | **0.5918** | **0.8403** | 0.7307 | 12.69 ms |

YOLO26n 延迟更低，适合边缘硬件端；YOLO26m 在更严格的 mAP@0.5:0.95 与 Precision 上更高，厨余垃圾（0.6793）和可回收垃圾（0.7912）的 AP@0.5 也高于 YOLO26n（分别为 0.6641 与 0.7857），作为网页服务端模型。边缘端数据清洗与训练细节见 [生活垃圾智能分类分拣系统](https://github.com/godofbucea-cell/garbage-sorting-system)。

## 📁 目录结构

```text
.
├── docs/assets/              # 项目展示与效果截图
├── garbage_classification/backend/     # Flask 后端：路由、数据模型、JWT、YOLOv8 推理服务
├── garbage_classification_frontend/    # Vue 3 前端：摄像头识别、历史、管理后台
├── model_training/                     # 数据融合、标注校验、训练脚本
│   ├── pretrained/yolov8n.pt           # 训练初始权重
│   └── runs/detect/waste4class/        # 训练曲线、results.csv、best.pt / last.pt
├── media/                              # 截图
├── requirements.txt
└── README_original.md                  # 原项目说明
```

> 训练数据集、本地 SQLite 数据库与用户上传文件未包含在仓库中；数据库会在首次启动时自动创建。

## ⚡ 快速开始

环境要求：Python 3.11（PyTorch 2.5.1 不支持 Python 3.13）、Node.js 18+。摄像头功能需在 `localhost` 或 HTTPS 下使用。

**1. 启动后端**

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 可选：首次启动时创建管理员（密码至少 8 位）
export ADMIN_PASSWORD='请设置一个强密码'
# 部署时建议设置随机密钥；未设置时每次启动自动随机生成
export SECRET_KEY=$(python -c "import secrets;print(secrets.token_hex(32))")
export JWT_SECRET=$(python -c "import secrets;print(secrets.token_hex(32))")

python -m garbage_classification.backend.app     # http://localhost:5001
```

**2. 启动前端**

```bash
cd garbage_classification_frontend
npm install
npm run dev
```

默认模型路径为 `model_training/runs/detect/waste4class/weights/best.pt`，可通过环境变量 `YOLO_MODEL_PATH` 覆盖。

**3. 重新训练（可选）**

```bash
python model_training/train.py --epochs 40 --batch 8
```

更多训练细节见 [model_training/README.md](model_training/README.md)。

## 🔒 安全说明

- 代码中不含默认管理员密码，管理员通过环境变量 `ADMIN_PASSWORD` 创建。
- `SECRET_KEY` / `JWT_SECRET` 支持通过环境变量配置。

## 📄 许可证

本项目暂未指定开源许可证，保留所有权利。所依赖的 Ultralytics YOLO 采用 AGPL-3.0 许可证。
