"""Tests : diagnostic video (avec le vrai congestion.py du projet) et enregistrement PostgreSQL.
Lancer depuis la racine du projet :  python -m pytest tests/test_accident_integration.py -v
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import pytest  # noqa: E402

from congestion import congestion_level_label  # noqa: E402
from ml.accident import analyze_video as A  # noqa: E402
from ml.accident import accident_store as S  # noqa: E402


def make_video(path, mode, n=300, fps=25):
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (160, 120))
    for i in range(n):
        v = 30
        if mode == "accident" and i >= 150:
            v = 200            # accident visible a partir de 6 s
        if mode == "congestion":
            v = 120            # trafic dense
        w.write(np.full((120, 160, 3), v, np.uint8))
    w.release()


P_ACC = lambda f: 0.995 if f.mean() > 150 else 0.12
COUNT = lambda f: 14 if 100 < f.mean() < 150 else (1 if f.mean() < 50 else 3)


@pytest.fixture()
def vids(tmp_path):
    for name, mode in (("video_a", "accident"), ("video_b", "congestion"), ("video_c", "rien")):
        make_video(tmp_path / f"{name}.mp4", mode)
    return tmp_path


def test_three_unlabeled_videos(vids):
    d = {n: A.analyse(vids / f"{n}.mp4", P_ACC, COUNT) for n in ("video_a", "video_b", "video_c")}

    # video_a : accident visible à partir de 6 s -> alarme
    assert A.diagnose(d["video_a"]) == "ACCIDENT DETECTE"
    assert 6.0 <= d["video_a"]["first_alarm_s"] <= 7.0

    # video_b : trafic dense sans accident -> pas d'alarme, mais indice de congestion élevé
    assert d["video_b"]["alarm"] is False
    assert A.diagnose(d["video_b"]) == "PAS D'ACCIDENT"
    assert d["video_b"]["index_mean"] >= 60  # niveau "High" ou plus (seuil de congestion_level_label)

    # video_c : scène calme -> rien à signaler
    assert d["video_c"]["alarm"] is False
    assert A.diagnose(d["video_c"]) == "PAS D'ACCIDENT"
    assert d["video_c"]["index_mean"] < 30  # niveau "Low"


def test_project_congestion_index_is_used(vids):
    r = A.analyse(vids / "video_b.mp4", P_ACC, COUNT)
    assert 0 < r["index_mean"] <= 100 and r["index_max"] <= 100
    assert congestion_level_label(r["index_mean"]) in {"Low", "Moderate", "High", "Severe"}


def test_without_vehicle_counting(vids):
    r = A.analyse(vids / "video_c.mp4", P_ACC, None)
    assert r["index_mean"] is None
    assert A.diagnose(r).startswith("PAS D'ACCIDENT")


def test_expand_folder(vids):
    assert [p.name for p in A.expand([str(vids)])] == ["video_a.mp4", "video_b.mp4", "video_c.mp4"]


# ---------------------------------------------------------------- base PostgreSQL (connexion factice)
class FakeCursor:
    def __init__(self, conn):
        self.conn = conn

    def execute(self, sql, params=None):
        self.conn.log.append((sql, params))

    def fetchone(self):
        return self.conn.row

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeConn:
    def __init__(self, row=(7,)):
        self.log, self.commits, self.row = [], 0, row

    def cursor(self, *a, **k):
        return FakeCursor(self)

    def commit(self):
        self.commits += 1


def test_save_accident_placeholders_match_params():
    conn = FakeConn()
    rec = S.AccidentRecord(location_name="Casa Port", confidence=0.97, source_video="v.mp4",
                           video_time_sec=18.4, media_url="runs/analysis/v.jpg")
    assert S.save_accident(conn, rec) == 7
    ddl_sql, _ = conn.log[0]
    assert "CREATE TABLE IF NOT EXISTS accidents" in ddl_sql
    insert_sql, params = conn.log[1]
    assert insert_sql.count("%s") == len(params) == 9
    assert "RETURNING id" in insert_sql
    assert params[0] is None and params[1] == "Casa Port" and params[5] == 0.97
    assert conn.commits == 2


def test_count_recent_query():
    conn = FakeConn(row=(3,))
    assert S.count_recent(conn, "Casa Port", minutes=45) == 3
    sql, params = conn.log[0]
    assert sql.count("%s") == len(params) == 2 and params == [45, "Casa Port"]

def test_probability_below_threshold_is_not_an_alarm(vids):
    below = lambda f: 0.96 if f.mean() > 150 else 0.12
    r = A.analyse(vids / "video_a.mp4", below, COUNT)
    assert A.diagnose(r).startswith("PAS D'ACCIDENT")
