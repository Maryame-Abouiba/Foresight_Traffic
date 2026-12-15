# Accident classifier results

Model: YOLOv8s-cls fine-tuned on the Kaggle dataset (see DATASET.md).
Evaluation script: training/precision_recall.py
Test set: Kaggle ckay16 test split (47 accident images, 53 non-accident images).
Command: python training/precision_recall.py --model models/accident_cls_best.pt --test-dir datasets/raw/accident_cctv/data/test

| Threshold | TP | FP | FN | TN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| 0.50 | 45 | 3 | 2 | 50 | 0.938 | 0.957 | 0.947 |
| 0.70 | 44 | 0 | 3 | 53 | 1.000 | 0.936 | 0.967 |
| 0.90 | 43 | 0 | 4 | 53 | 1.000 | 0.915 | 0.956 |
| 0.95 | 41 | 0 | 6 | 53 | 1.000 | 0.872 | 0.932 |
| 0.98 | 39 | 0 | 8 | 53 | 1.000 | 0.830 | 0.907 |

## Reading
A higher threshold removes false alarms but misses more accidents. The best F1 score (0.967) is obtained at 0.70, with no false alarm on the test set. The alarm threshold used by the application is set in ml/accident/settings.py.

Per-image predictions are available in reports/predictions.csv.
