"""Entraîne le modèle de prévision de congestion. Usage : python training\train_congestion.py 1"""
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

H = int(sys.argv[1]) if len(sys.argv) > 1 else 1
SRC = Path("datasets/processed/zone_hourly.csv")
MODELS, REPORTS = Path("models"), Path("reports")
LEVELS = [20.0, 33.3, 50.0]  # TTI 1,25 / 1,5 / 2
LABELS = ["fluide", "modéré", "dense", "saturé"]

CAL = ["t_hour", "t_sin", "t_cos", "t_weekend", "t_dow", "commune_id"]
FULL = ["lag0", "lag1", "lag2", "lag3", "roll3"] + CAL


def build(z: pd.DataFrame, h: int):
    z = z.sort_values(["commune", "ts"]).copy()
    cats = z["commune"].astype("category")
    z["commune_id"] = cats.cat.codes
    mapping = {name: int(i) for i, name in enumerate(cats.cat.categories)}

    g = z.groupby("commune")["ci"]
    z["lag0"] = z["ci"]
    for k in (1, 2, 3):
        z[f"lag{k}"] = g.shift(k)
    z["roll3"] = g.transform(lambda s: s.rolling(3, min_periods=1).mean())
    z["target"] = g.shift(-h)

    z["t_ts"] = z["ts"] + h  # instant prévu
    z["t_hour"] = z["t_ts"] % 24
    z["t_dow"] = (z["t_ts"] // 24) % 7
    z["t_weekend"] = (z["t_dow"] >= 5).astype(int)
    z["t_sin"] = np.sin(2 * np.pi * z["t_hour"] / 24)
    z["t_cos"] = np.cos(2 * np.pi * z["t_hour"] / 24)
    z["t_day"] = z["t_ts"] // 24
    return z.dropna(subset=["target"]), mapping


def level(x):
    return np.digitize(x, LEVELS)


def metrics(y, p):
    return {
        "mae": float(mean_absolute_error(y, p)),
        "rmse": float(mean_squared_error(y, p) ** 0.5),
        "acc_niveau": float((level(y) == level(p)).mean()),
    }


def make_model():
    return HistGradientBoostingRegressor(
        max_depth=4, learning_rate=0.05, max_iter=300,
        l2_regularization=1.0, random_state=42,
    )


def main():
    data, mapping = build(pd.read_csv(SRC), H)
    rows = []

    # Validation : on retire un jour entier à chaque tour (7 tours)
    for day in sorted(data["t_day"].unique()):
        tr, te = data[data["t_day"] != day], data[data["t_day"] == day]

        prof = (tr.groupby(["commune", "t_weekend", "t_hour"], as_index=False)["target"]
                  .mean().rename(columns={"target": "hist"}))
        te = te.merge(prof, on=["commune", "t_weekend", "t_hour"], how="left")

        res = {"jour": int(day)}
        res["persistance"] = metrics(te["target"], te["lag0"])
        res["moyenne_historique"] = metrics(te["target"], te["hist"].fillna(te["lag0"]))
        for name, feats in (("calendrier", CAL), ("complet", FULL)):
            m = make_model().fit(tr[feats], tr["target"])
            res[name] = metrics(te["target"], m.predict(te[feats]))
        rows.append(res)

    names = ["persistance", "moyenne_historique", "calendrier", "complet"]
    summary = {n: {k: round(float(np.mean([r[n][k] for r in rows])), 4)
                   for k in ("mae", "rmse", "acc_niveau")} for n in names}
    print(json.dumps(summary, indent=2, ensure_ascii=False))

    MODELS.mkdir(exist_ok=True); REPORTS.mkdir(exist_ok=True)
    (REPORTS / f"cv_h{H}.json").write_text(
        json.dumps({"resume": summary, "par_jour": rows}, indent=2, ensure_ascii=False),
        encoding="utf-8")

    # Modèles finaux entraînés sur toute la semaine
    for name, feats in (("calendar", CAL), ("full", FULL)):
        m = make_model().fit(data[feats], data["target"])
        joblib.dump(m, MODELS / f"congestion_{name}_h{H}.joblib")

    meta = {"horizon_h": H, "communes": mapping, "features_full": FULL,
            "features_calendar": CAL, "levels": LEVELS, "labels": LABELS,
            "index": "ci = 100 * (1 - 1/TTI), TTI = temps / quantile 5% du temps",
            "source": "Mendeley Casablanca (Waze), 1 semaine, pas horaire",
            "cv": summary}
    (MODELS / f"congestion_meta_h{H}.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()