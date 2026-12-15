import json
import math
from datetime import datetime, timedelta
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

MODELS = Path(__file__).resolve().parents[2] / "models"
LEVELS = [20.0, 33.3, 50.0]  # TTI 1,25 / 1,5 / 2
LABELS = ["fluide", "modéré", "dense", "saturé"]


def level_of(index: float) -> str:
    return LABELS[int(np.digitize(index, LEVELS))]


class CongestionForecastService:
    def __init__(self, horizon_h: int = 1):
        self.h = horizon_h
        self.meta = self.full = self.cal = None
        try:
            self.meta = json.loads(
                (MODELS / f"congestion_meta_h{horizon_h}.json").read_text(encoding="utf-8"))
            self.full = joblib.load(MODELS / f"congestion_full_h{horizon_h}.joblib")
            self.cal = joblib.load(MODELS / f"congestion_calendar_h{horizon_h}.joblib")
        except Exception:
            self.meta = None  # modèle indisponible : repli sur l'indice actuel

    def predict(self, commune: str, now: datetime, recent_ci: list[float] | None = None) -> dict | None:
        """recent_ci : derniers indices horaires de la commune, du plus ancien au plus récent."""
        fallback = (
            {"index": float(recent_ci[-1]), "level": level_of(recent_ci[-1]), "source": "fallback_current"}
            if recent_ci else None
        )
        if self.meta is None or commune not in self.meta["communes"]:
            return fallback

        t = now + timedelta(hours=self.h)
        feats = {
            "t_hour": t.hour, "t_dow": t.weekday(), "t_weekend": int(t.weekday() >= 5),
            "t_sin": math.sin(2 * math.pi * t.hour / 24),
            "t_cos": math.cos(2 * math.pi * t.hour / 24),
            "commune_id": self.meta["communes"][commune],
        }
        try:
            if recent_ci:
                r = list(recent_ci)[::-1]  # r[0] = valeur la plus récente
                get = lambda k: r[k] if k < len(r) else np.nan
                feats.update({"lag0": get(0), "lag1": get(1), "lag2": get(2), "lag3": get(3),
                              "roll3": float(np.mean(r[:3]))})
                cols, model, src = self.meta["features_full"], self.full, "full"
            else:
                cols, model, src = self.meta["features_calendar"], self.cal, "calendar"
            value = float(model.predict(pd.DataFrame([{c: feats[c] for c in cols}], columns=cols))[0])
        except Exception:
            return fallback
        value = max(0.0, min(99.9, value))
        return {"index": round(value, 1), "level": level_of(value), "source": src}