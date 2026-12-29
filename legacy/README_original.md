# 垃圾分类摄像头识别平台

本项目保留原有 Vue 3 前端、Flask 后端、SQLite 数据库、用户认证、管理员后台和识别历史，并将原 `源代码` 项目的 YOLOv8 四分类训练体系迁入网页项目。原 PyQt 界面不再参与运行，用户通过浏览器摄像头完成实时识别与记录。

## 当前识别链路

1. 用户登录后进入 `/user/detect`。
2. 浏览器取得摄像头权限，以 JPEG 帧调用 `/api/detect/realtime`。
3. Flask 使用迁移后的 YOLOv8n `best.pt` 检测目标。
4. 前端在视频画面上绘制检测框、类别和置信度。
5. 同一类别连续稳定出现 3 帧后，后端写入一次识别历史和快照。
6. 同一物体持续停留时不会重复写库；目标离开画面后才会重新布防。

静态单图和批量识别 API 仍保留，便于兼容已有调用，但网页主界面已改为摄像头优先。

## 技术栈

- 前端：Vue 3、Vite、Vue Router、Bootstrap 5
- 后端：Flask、Flask-SQLAlchemy、JWT、SQLite
- 模型：Ultralytics YOLOv8n，四分类目标检测
- 推理设备：自动选择 CUDA、Apple MPS 或 CPU

模型类别顺序固定为：

| ID | 模型标签 | 网页显示 |
|---:|---|---|
| 0 | `youhai` | 有害垃圾 |
| 1 | `khs` | 可回收垃圾 |
| 2 | `chuyu` | 厨余垃圾 |
| 3 | `qita` | 其他垃圾 |

## 项目结构

```text
garbage-classification-main/
├── garbage_classification/
│   └── backend/
│       ├── app.py
│       ├── config.py
│       ├── models/              # 原数据库模型
│       ├── routes/              # 认证、识别、历史、管理 API
│       └── services/
│           └── yolo_service.py  # 迁移后的 YOLOv8 推理服务
├── garbage_classification_frontend/
│   └── src/
│       ├── components/CameraDetect.vue
│       └── pages/DetectPage.vue
├── model_training/
│   ├── merge_dataset.py
│   ├── train.py
│   ├── validate_annotations.py
│   ├── preview_annotations.py
│   ├── merged_dataset/          # 13,217 张图片和对应标签
│   ├── raw_datasets/
│   ├── yolo垃圾分类数据集/
│   ├── 部分数据集/
│   ├── pretrained/yolov8n.pt
│   └── runs/detect/waste4class/
│       └── weights/best.pt      # 网页后端默认加载
├── tests/
├── uploads/                     # 用户上传图及摄像头事件快照
└── requirements.txt
```

## 环境要求

- 推荐 Python 3.11
- Node.js 18 或更高版本
- npm 8 或更高版本
- 摄像头页面在 `localhost` 或 HTTPS 下运行

PyTorch 2.5.1 不支持项目当前机器的 Python 3.13，因此不要直接使用该机器的 base Python。应创建 Python 3.11 环境。

## 安装与启动

### 后端

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m garbage_classification.backend.app
```

后端默认监听 `http://localhost:5001`。首次启动会在 `garbage_classification/backend/instance/` 创建 SQLite 数据库。

### 前端

```powershell
cd .\garbage_classification_frontend
npm install
npm run dev
```

浏览器打开 Vite 输出的地址并登录。摄像头权限由浏览器管理。

前端默认请求 `http://localhost:5001`。如果前后端部署在不同主机，可在启动或构建前设置：

```powershell
$env:VITE_API_BASE_URL = 'https://api.example.com'
```

## 模型配置

默认模型：

```text
model_training/runs/detect/waste4class/weights/best.pt
```

部署时可以用环境变量覆盖：

```powershell
$env:YOLO_MODEL_PATH = 'D:\models\best.pt'
$env:YOLO_CONFIDENCE = '0.20'
$env:YOLO_IOU = '0.60'
$env:REALTIME_CONFIRM_FRAMES = '3'
$env:REALTIME_RECORD_COOLDOWN = '2.5'
```

模型加载时会验证类别集合。如果权重不是 `youhai/khs/chuyu/qita` 四分类，后端会明确报错，避免类别错位后仍写入数据库。

## 数据融合、标注和训练

详见 [model_training/README.md](model_training/README.md)。常用命令：

```powershell
python .\model_training\validate_annotations.py
python .\model_training\preview_annotations.py --split val --count 20
python .\model_training\merge_dataset.py --offline
python .\model_training\train.py --epochs 40 --batch 8
```

`merge_dataset.py --offline` 会使用已迁移的 COCO 缓存、本地四分类数据和部分数据集重新生成训练集。该操作会重建 `model_training/merged_dataset/`，不要把它当作普通启动步骤。

## 数据库记录

现有表结构保持不变：

- `user`：用户与管理员账户
- `image`：上传图片或已确认摄像头快照、检测结果图及 JSON
- `detection_history`：用户识别历史、置信度和结果 JSON
- `system_log`：登录、识别、删除等操作日志

图片路径以项目根目录为基准保存为相对路径，例如 `uploads/realtime/xxx.jpg`，因此移动完整项目目录后，新记录仍能正常访问。

摄像头识别只在稳定事件发生时保存数据，避免逐帧写库。删除历史记录仍沿用原接口；快照通过带 JWT 权限校验的历史图片接口访问。

## 已知数据风险

迁移数据共 13,217 张图片。框数量明显不均衡：有害垃圾和其他垃圾远少于可回收垃圾、厨余垃圾。训练结果的总体 mAP 不能替代逐类别召回率检查。后续迭代应优先补充少数类、复核混淆矩阵并用真实摄像头场景做独立测试集。

## 安全提示

- 部署前必须设置随机的 `SECRET_KEY` 和 `JWT_SECRET`。
- 默认管理员仅用于本地演示，首次登录后应修改密码。
- 生产环境应使用 HTTPS，否则非本机浏览器通常会拒绝摄像头权限。
