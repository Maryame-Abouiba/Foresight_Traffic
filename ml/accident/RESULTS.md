# Accident classifier results

Model: YOLOv8s-cls fine-tuned on the Kaggle dataset (see DATASET.md).
Evaluation script: training/precision_recall.py
Test set: Kaggle ckay16 test split (47 accident images, 53 normal images).

| Threshold | Precision | Recall | TP | FP | FN |
|---|---|---|---|---|---|
| 0.98 | 1.000 | 0.830 | 39 | 0 | 8 |
| 0.70 | 1.000 | 0.936 | TODO | 0 | TODO |
| 0.50 | 0.938 | 0.957 | TODO | TODO | TODO |

A higher threshold removes false alarms but misses more accidents. The final alarm threshold is set in ml/accident/settings.py.
