"""Diagnostic des données préparées. Usage : python training\check_data.py"""
import pandas as pd

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

d = pd.read_csv("datasets/processed/trajectories_long.csv")
print("Temps de trajet (min) par jour :")
print(d.groupby("day_idx")["travel_min"].describe().round(2).to_string())
print("\nPart des temps < 1 min :", round((d["travel_min"] < 1).mean() * 100, 2), "%")
print("\nIndice ci par jour :")
print(d.groupby("day_idx")["ci"].describe().round(1).to_string())

t = d[d["traj_id"] == d["traj_id"].iloc[0]].sort_values("ts")
print("\nPremière trajectoire, 48 premières heures :")
print(t[["ts", "travel_min", "free_min", "tti"]].head(48).round(2).to_string(index=False))

xls = pd.ExcelFile("datasets/raw/casablanca_traffic.xlsx")
print("\nEn-têtes des feuilles de jours :")
for s in xls.sheet_names:
    if any(day.lower() in s.lower() for day in DAYS):
        raw = pd.read_excel(xls, sheet_name=s, header=None)
        is_head = raw.apply(lambda r: r.astype(str).str.strip().str.upper().eq("COMMUNE").any(), axis=1)
        h = int(is_head.idxmax())
        print(s, raw.shape, "ligne d'en-tête :", h)
        print("  ", [str(x) for x in raw.iloc[h].tolist()][:40])