# YOLOv8 四分类模型训练资产

此目录从原 `源代码` 项目迁移而来，不包含 PyQt 界面。网页后端默认加载：

`runs/detect/waste4class/weights/best.pt`

类别顺序固定为：

| ID | 模型标签 | 网页显示 |
|---:|---|---|
| 0 | `youhai` | 有害垃圾 |
| 1 | `khs` | 可回收垃圾 |
| 2 | `chuyu` | 厨余垃圾 |
| 3 | `qita` | 其他垃圾 |

## 已迁移内容

- `merged_dataset/`：13,217 张图片及一一对应的 YOLO 标签。
- `raw_datasets/`、`yolo垃圾分类数据集/`、`部分数据集/`：可用于重新融合的原始与本地数据。
- `merge_dataset.py`：支持联网融合，也支持 `--offline` 使用本地缓存。
- `validate_annotations.py`：校验图片与标签配对、类别和坐标范围。
- `preview_annotations.py`：抽样渲染检测框，供人工检查标注。
- `train.py`：以迁移的 `pretrained/yolov8n.pt` 为初始权重训练。
- `runs/detect/waste4class/`：原训练指标、图表、最佳和最后一轮权重。

## 常用命令

从项目根目录执行：

```powershell
python .\model_training\validate_annotations.py
python .\model_training\preview_annotations.py --split val --count 20
python .\model_training\merge_dataset.py --repair-only
python .\model_training\merge_dataset.py --offline
python .\model_training\train.py --epochs 40 --batch 8
```

`merge_dataset.py` 会重建 `merged_dataset/`，只有在需要重新融合数据时才运行。

## 数据风险

现有训练框数量分布不均衡。有害垃圾和其他垃圾样本显著少于可回收垃圾、厨余垃圾。继续训练前应优先补充少数类并复核其标注，否则总体 mAP 可能掩盖少数类召回不足。
