"""Prépare les données Mendeley (Casablanca) : tables 5 à 11 vers séries horaires par commune."""
from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path("datasets/raw/casablanca_traffic.xlsx")  # adapter le nom du fichier
OUT = Path("datasets/processed")
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
HOURS = [f"h{k}" for k in range(24)]
COLS = ["commune", "zip", "o_idx", "o_coord", "o_lat", "o_lon",
        "d_idx", "d_coord", "d_lat", "d_lon", "distance_km"] + HOURS


def read_day(xls: pd.ExcelFile, day: str, day_idx: int) -> pd.DataFrame:
    sheet = next(s for s in xls.sheet_names if day.lower() in s.lower())
    raw = pd.read_excel(xls, sheet_name=sheet, header=None)

    # Repère la ligne d'en-tête (celle qui contient "COMMUNE") et la colonne de départ
    is_head = raw.apply(
        lambda r: r.astype(str).str.strip().str.upper().eq("COMMUNE").any(), axis=1
    )
    h = int(is_head.idxmax())
    c = int(np.argmax(raw.iloc[h].astype(str).str.strip().str.upper().eq("COMMUNE").to_numpy()))

    body = raw.iloc[h + 1:, c:c + len(COLS)].copy()
    body.columns = COLS
    body[["commune", "zip"]] = body[["commune", "zip"]].ffill()  # cellules fusionnées
    body = body.dropna(subset=["o_idx", "d_idx"])

    num = ["o_idx", "d_idx", "distance_km", "o_lat", "o_lon", "d_lat", "d_lon"] + HOURS
    for col in num:
        body[col] = pd.to_numeric(body[col], errors="coerce")

    body["traj_id"] = (body["commune"].astype(str) + "_"
                       + body["o_idx"].astype(int).astype(str) + "_"
                       + body["d_idx"].astype(int).astype(str))

    long = body.melt(
        id_vars=["traj_id", "commune", "distance_km", "o_lat", "o_lon"],
        value_vars=HOURS, var_name="hour", value_name="travel_min",
    )
    long["hour"] = long["hour"].str[1:].astype(int)
    long["day_idx"] = day_idx  # 0 = lundi
    return long


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    xls = pd.ExcelFile(RAW)
    df = pd.concat([read_day(xls, d, i) for i, d in enumerate(DAYS)], ignore_index=True)
    df["ts"] = df["day_idx"] * 24 + df["hour"]  # 0 à 167

    print("Valeurs manquantes (%) :\n", (df.isna().mean() * 100).round(2))
    df = df.dropna(subset=["travel_min"])
    df = df[df["travel_min"] > 0]

    # Correction d'une anomalie du fichier source (mardi à dimanche) :
    # les valeurs à 3 décimales (ex. 10.283) apparaissent sans point décimal (10283).
    bad = df["travel_min"] > 300
    print(f"Valeurs corrigées (division par 1000) : {int(bad.sum())} ({bad.mean() * 100:.1f} %)")
    df.loc[bad, "travel_min"] = df.loc[bad, "travel_min"] / 1000

    print("Temps de trajet corrigés (min) par jour :")
    print(df.groupby("day_idx")["travel_min"].describe().round(2).to_string())
    speed = df["distance_km"] / (df["travel_min"] / 60)
    print("Vitesse moyenne implicite (km/h) :")
    print(speed.describe().round(1).to_string())

    # Temps à vide = 5e percentile du temps de trajet de la trajectoire sur la semaine
    df["free_min"] = df.groupby("traj_id")["travel_min"].transform(lambda s: s.quantile(0.05))
    df["tti"] = (df["travel_min"] / df["free_min"]).clip(lower=1.0)  # Travel Time Index
    df["ci"] = 100 * (1 - 1 / df["tti"])  # indice de congestion borné dans [0, 100[

    zone = (df.groupby(["commune", "day_idx", "hour", "ts"], as_index=False)
              .agg(tti=("tti", "median"), ci=("ci", "median"), n_traj=("traj_id", "nunique")))

    df.to_csv(OUT / "trajectories_long.csv", index=False)
    zone.to_csv(OUT / "zone_hourly.csv", index=False)
    print(zone.groupby("commune").size().describe())  # attendu : 168 lignes par commune
    print("Trajectoires :", df["traj_id"].nunique(), "| Communes :", df["commune"].nunique())


if __name__ == "__main__":
    main()