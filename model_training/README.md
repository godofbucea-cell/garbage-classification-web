# YOLO26m 数据质检与模型训练

本目录保存网页服务端 YOLO26m 的数据质检与训练脚本。旧版训练脚本、旧权重与旧训练结果保存在 [legacy/model_training/](../legacy/model_training/) 中，作为对照组。

| 文件 | 用途 |
|---|---|
| audit_dataset.py | 标注静态规则审计与感知哈希（dHash）近重复、跨集泄露检查 |
| clean_dataset.py | 按审计结果生成清洗后的数据集副本，不改动原始数据 |
| review_server.py | 本地 Web 人工复核台，逐张确认全图大框样本（保留、只删大框或删除整图） |
| train_v2.py | YOLO26m 训练与评估：少数类 4× 过采样、AMP 混合精度、余弦退火学习率，并输出诊断图与 metrics.json |

类别顺序固定为：

| ID | 模型标签 | 网页显示 |
|---:|---|---|
| 0 | youhai | 有害垃圾 |
| 1 | khs | 可回收垃圾 |
| 2 | chuyu | 厨余垃圾 |
| 3 | qita | 其他垃圾 |

## 训练

准备包含 train/images、train/labels、val/images 和 val/labels 的清洗后四分类数据集，从仓库根目录执行：

```
python model_training/audit_dataset.py --data-root runs/fulltrain_data --out runs/audit_v1 --stage static
python model_training/clean_dataset.py
python model_training/review_server.py
python model_training/train_v2.py --data-root runs/clean_data_v1 --model yolo26m.pt --epochs 50 --batch 8 --name web_clean50_26m
```

train_v2.py 默认使用 yolo26m.pt、50 轮、batch 8，输出目录为 model_training/runs/web_clean50_26m/，最佳权重位于其中的 fit/weights/best.pt。

## 接入后端

后端默认加载：

```
model_training/runs/detect/waste4class_26m/weights/best.pt
```

将训练得到的最佳权重复制到该路径，或通过环境变量 YOLO_MODEL_PATH 指向实际权重文件。训练数据集与 YOLO26m 权重未包含在仓库中。