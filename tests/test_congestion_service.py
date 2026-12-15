from datetime import datetime

from src.services.congestion_forecast_service import CongestionForecastService


def test_fallback_without_model(tmp_path, monkeypatch):
    monkeypatch.setattr("src.services.congestion_forecast_service.MODELS", tmp_path)
    svc = CongestionForecastService(1)
    out = svc.predict("X", datetime(2026, 11, 4, 8), recent_ci=[30.0, 35.0])
    assert out["source"] == "fallback_current" and out["index"] == 35.0


def test_prediction_in_range():
    svc = CongestionForecastService(1)
    if svc.meta is None:
        return
    commune = next(iter(svc.meta["communes"]))
    out = svc.predict(commune, datetime(2026, 11, 4, 8), recent_ci=[30, 35, 40, 45])
    assert 0 <= out["index"] < 100