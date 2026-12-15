# Accident dataset

## Purpose
Binary image classification (accident / normal) used to train the accident classifier of Foresight Traffic. A detected accident is treated as a congestion factor in route optimization.

## Source
- Kaggle: "Accident Detection From CCTV Footage" (author ckay16)
- URL: https://www.kaggle.com/datasets/ckay16/accident-detection-from-cctv-footage
- Archive used: archive (5).zip
- License: see the dataset page on Kaggle

## Classes
| Class | Description |
|---|---|
| Accident | CCTV frame showing a road accident |
| Non Accident | CCTV frame with normal traffic |

## Structure
    dataset/
      train/  Accident/  Non Accident/
      val/    Accident/  Non Accident/
      test/   Accident/  Non Accident/

## Split sizes
| Split | accident | Non Accident | Total |
|---|---|---|---|
| train | 369 | 422 | 791 |
| val | 46 | 52 | 98 |
| test | 47 | 53 | 100 |

## Rules followed
- The classifier is trained on the Kaggle dataset only. No frame extracted from the project videos is used for training, so that the model generalizes to new videos.
- Dataset images are not stored in this repository (size). They must be downloaded from Kaggle.
- The test split is used only for final evaluation.

## Reproduction
1. Download the archive from the Kaggle page above.
2. Extract it to a local folder (for example datasets/raw/accident_cctv/data/).
3. Train on Google Colab with a YOLOv8s-cls model on the train and val splits.
4. Evaluate with training/precision_recall.py (see RESULTS.md).

## Integrity check
Exact duplicates between train and test (SHA-256 hash comparison): to be verified.
