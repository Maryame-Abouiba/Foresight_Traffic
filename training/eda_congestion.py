import pandas as pd
import matplotlib.pyplot as plt

z = pd.read_csv("datasets/processed/zone_hourly.csv")
z["type_jour"] = z["day_idx"].map(lambda d: "Week-end" if d >= 5 else "Semaine")

prof = z.groupby(["type_jour", "hour"])["ci"].mean().unstack(0)
ax = prof.plot(marker="o", figsize=(8, 4))
ax.set(xlabel="Heure", ylabel="Indice de congestion moyen (0-100)", title="Profil horaire moyen")
plt.tight_layout(); plt.savefig("reports/profil_horaire.png", dpi=150)

top = z.groupby("commune")["ci"].mean().sort_values(ascending=False).head(10)
print(top.round(1))