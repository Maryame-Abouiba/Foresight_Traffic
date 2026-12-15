"""Calcule la précision et le rappel du classifieur d'accidents.

Usage :
  python training\precision_recall.py --model models\accident_cls_best.pt --test-dir DOSSIER_TEST

DOSSIER_TEST contient deux sous-dossiers : Accident (ou accident) et
Non Accident (ou normal). Utiliser uniquement des images jamais vues à l'entraînement.
"""
import argparse
import csv
from pathlib import Path

from ultralytics import YOLO

IMG = {".jpg", ".jpeg", ".png"}
THRESHOLDS = [0.5, 0.7, 0.9, 0.95, 0.98]
NEG_NAMES = {"normal", "non accident", "no accident", "nonaccident"}


def find_dir(root: Path, positive: bool) -> Path:
    for d in root.iterdir():
        if d.is_dir():
            name = d.name.strip().lower().replace("_", " ").replace("-", " ")
            if positive and name == "accident":
                return d
            if not positive and name in NEG_NAMES:
                return d
    found = [d.name for d in root.iterdir() if d.is_dir()]
    raise SystemExit(f"Sous-dossier introuvable dans {root}. Dossiers trouvés : {found}")


def score_folder(model, folder: Path, acc_id: int):
    files = [p for p in sorted(folder.iterdir()) if p.suffix.lower() in IMG]
    out = []
    for i in range(0, len(files), 64):
        batch = files[i:i + 64]
        results = model.predict([str(f) for f in batch], verbose=False)
        for f, r in zip(batch, results):
            out.append((f.name, float(r.probs.data[acc_id])))
    return out


def ratio(num: int, den: int):
    return num / den if den else None


def fmt(x):
    return "n/a" if x is None else f"{x:.3f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--test-dir", required=True)
    args = ap.parse_args()

    model = YOLO(args.model)
    acc_id = next(k for k, v in model.names.items() if v.strip().lower() == "accident")

    root = Path(args.test_dir)
    pos = score_folder(model, find_dir(root, True), acc_id)    # vrais accidents
    neg = score_folder(model, find_dir(root, False), acc_id)   # scènes normales
    print(f"Images de test : {len(pos)} accidents, {len(neg)} normales\n")

    print("seuil |  VP |  FP |  FN |  VN | précision | rappel |   F1")
    print("-" * 62)
    for t in THRESHOLDS:
        vp = sum(p >= t for _, p in pos)
        fn = len(pos) - vp
        fp = sum(p >= t for _, p in neg)
        vn = len(neg) - fp
        prec, rec = ratio(vp, vp + fp), ratio(vp, vp + fn)
        f1 = None if prec is None or rec is None or prec + rec == 0 else 2 * prec * rec / (prec + rec)
        print(f"{t:5.2f} | {vp:3d} | {fp:3d} | {fn:3d} | {vn:3d} | {fmt(prec):>9} | {fmt(rec):>6} | {fmt(f1):>5}")

    Path("reports").mkdir(exist_ok=True)
    with open("reports/predictions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["image", "vraie_classe", "proba_accident"])
        w.writerows([(n, "accident", round(p, 4)) for n, p in pos])
        w.writerows([(n, "normal", round(p, 4)) for n, p in neg])
    print("\nDétail image par image : reports/predictions.csv")


if __name__ == "__main__":
    main()