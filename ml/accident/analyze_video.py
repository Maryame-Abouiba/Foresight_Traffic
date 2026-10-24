"""Diagnostic automatique d'une video : ACCIDENT DETECTE ou PAS D'ACCIDENT.

Aucune information n'est donnee sur le contenu de la video (ni dans le nom, ni dans le dossier).
Le script combine :
  1. le classifieur d'accidents (accident_cls_*.pt) : probabilite d'accident par image, avec
     confirmation sur plusieurs images (aucune alarme isolee) ;
  2. un comptage de vehicules (yolov8n.pt) : densite du trafic, et l'indice de congestion
     calcule par le CongestionTracker du projet (congestion.py). La densite est affichee
     a titre d'information : elle ne change pas le verdict sur l'accident.

Les seuils sont definis dans ml/accident/settings.py.

Usage (depuis la racine du projet, environnement virtuel active) :
    python ml/accident/analyze_video.py --video videos/video_1.mp4 videos/video_2.mp4
    python ml/accident/analyze_video.py --video videos                 (tous les .mp4 du dossier)
    python ml/accident/analyze_video.py --video videos/video_1.mp4 --save-db --location "Casa Port"

Avec --save-db, un accident detecte est enregistre dans la table `accidents` de PostgreSQL.
Resultats : tableau dans le terminal, plus dans runs/analysis/ : CSV, courbes, image suspecte.
"""
import argparse
import csv
import glob
import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))  # racine du projet : congestion.py, db_utils_postgres.py

import cv2  # noqa: E402

from congestion import CongestionTracker, congestion_level_label  # noqa: E402
from ml.accident.settings import (  # noqa: E402
    ACCIDENT_CONF,
    DENSE_MEDIAN,
    NEAR_MISS_MARGIN,
    VEHICLE_CONF,
)

VEHICLE_CLASSES = [2, 3, 5, 7]  # COCO : voiture, moto, bus, camion


def analyse(path, p_accident, count_vehicles=None, step=5, vstep=15,
            conf=ACCIDENT_CONF, confirm=3, window=5):
    """Analyse une video. p_accident(frame) -> proba (0-1) ; count_vehicles(frame) -> entier."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"Impossible d'ouvrir : {path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0

    tracker = CongestionTracker() if count_vehicles is not None else None
    t_acc, probs, t_veh, counts, index_series = [], [], [], [], []
    recent = deque(maxlen=window)
    first_alarm, best_p, best_frame, best_t = None, -1.0, None, 0.0
    idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        t = idx / fps
        if idx % step == 0:
            p = float(p_accident(frame))
            t_acc.append(t)
            probs.append(p)
            recent.append(p >= conf)
            if first_alarm is None and sum(recent) >= confirm:
                first_alarm = t
            if p > best_p:
                best_p, best_frame, best_t = p, frame.copy(), t
        if tracker is not None and idx % vstep == 0:
            c = int(count_vehicles(frame))
            t_veh.append(t)
            counts.append(c)
            _, _, congestion = tracker.update(t, c)
            index_series.append(congestion)
        idx += 1
    cap.release()

    n = len(probs)
    srt = sorted(counts)
    return {
        "duration_s": round(idx / fps, 1),
        "n_analysed": n,
        "max_p": round(max(probs), 3) if probs else 0.0,
        "pct_above": round(100 * sum(p >= conf for p in probs) / n, 1) if n else 0.0,
        "first_alarm_s": None if first_alarm is None else round(first_alarm, 1),
        "alarm": first_alarm is not None,
        "veh_mean": round(sum(counts) / len(counts), 1) if counts else None,
        "veh_median": srt[len(srt) // 2] if counts else None,
        "veh_max": max(counts) if counts else None,
        "index_mean": round(sum(index_series) / len(index_series), 1) if index_series else None,
        "index_max": max(index_series) if index_series else None,
        "t_acc": t_acc, "probs": probs, "t_veh": t_veh, "counts": counts,
        "peak_frame": best_frame, "peak_t": round(best_t, 1),
    }


def diagnose(res, conf=ACCIDENT_CONF):
    """Renvoie le diagnostic final (texte) : accident ou pas d'accident.

    Un modele qui hesite (proba max proche du seuil sans l'atteindre) ne declenche
    pas d'accident : la video est seulement marquee "a verifier".
    """
    if res["alarm"]:
        return "ACCIDENT DETECTE"
    if res["max_p"] >= conf - NEAR_MISS_MARGIN:
        return "PAS D'ACCIDENT (a verifier : proba max proche du seuil)"
    return "PAS D'ACCIDENT"


def expand(items):
    out = []
    for it in items:
        p = Path(it)
        if p.is_dir():
            out.extend(sorted(p.glob("*.mp4")))
        elif any(c in it for c in "*?["):
            out.extend(Path(m) for m in sorted(glob.glob(it)))
        else:
            out.append(p)
    return out


def save_plot(res, path, out_dir, conf, dense):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    two = bool(res["counts"])
    fig, axes = plt.subplots(2 if two else 1, 1, figsize=(9, 5 if two else 3), sharex=True, squeeze=False)
    a = axes[0][0]
    a.plot(res["t_acc"], res["probs"], linewidth=1.5)
    a.axhline(conf, color="red", linestyle="--", label=f"seuil {conf}")
    if res["first_alarm_s"] is not None:
        a.axvline(res["first_alarm_s"], color="green", linestyle=":", label="premiere alarme")
    a.set_ylim(0, 1.02)
    a.set_ylabel("probabilite d'accident")
    a.set_title(path.name)
    a.legend(loc="upper right")
    if two:
        b = axes[1][0]
        b.plot(res["t_veh"], res["counts"], color="tab:orange", linewidth=1.5)
        b.axhline(dense, color="gray", linestyle="--", label=f"seuil densite {dense}")
        b.set_ylabel("vehicules par image")
        b.legend(loc="upper right")
    axes[-1][0].set_xlabel("temps (s)")
    fig.tight_layout()
    fig.savefig(out_dir / f"{path.stem}_courbes.png", dpi=130)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video", nargs="+", required=True, help="videos, dossiers ou jokers (*.mp4)")
    ap.add_argument("--model", default="models/accident_cls_best.pt", help="classifieur d'accidents")
    ap.add_argument("--vehicle-model", default="yolov8n.pt", help="modele de comptage des vehicules")
    ap.add_argument("--no-vehicles", action="store_true", help="ne pas mesurer la densite")
    ap.add_argument("--conf", type=float, default=ACCIDENT_CONF, help="seuil de probabilite d'accident")
    ap.add_argument("--confirm", type=int, default=3)
    ap.add_argument("--window", type=int, default=5)
    ap.add_argument("--step", type=int, default=5, help="classifier 1 image sur N")
    ap.add_argument("--vstep", type=int, default=15, help="compter les vehicules 1 image sur N")
    ap.add_argument("--dense", type=float, default=DENSE_MEDIAN,
                    help="vehicules par image (mediane) au-dela desquels le trafic est dit dense (information)")
    ap.add_argument("--imgsz", type=int, default=320, help="taille du classifieur (celle de l'entrainement)")
    ap.add_argument("--save-db", action="store_true", help="enregistrer les accidents dans PostgreSQL")
    ap.add_argument("--location", default=None, help="nom du lieu pour la base (defaut : nom du fichier)")
    ap.add_argument("--out", default="runs/analysis")
    args = ap.parse_args()

    videos = expand(args.video)
    if not videos:
        raise SystemExit("Aucune video trouvee.")

    from ultralytics import YOLO
    clf = YOLO(args.model)
    acc_idx = [i for i, n in clf.names.items() if n == "accident"][0]

    def p_accident(frame):
        return clf.predict(frame, imgsz=args.imgsz, verbose=False)[0].probs.data[acc_idx]

    count_fn = None
    if not args.no_vehicles:
        det = YOLO(args.vehicle_model)

        def count_fn(frame):
            return len(det.predict(frame, conf=VEHICLE_CONF, classes=VEHICLE_CLASSES, verbose=False)[0].boxes)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for vp in videos:
        if not vp.exists():
            print(f"[ERREUR] Introuvable : {vp}")
            continue
        print(f"\nAnalyse de {vp.name} ...")
        res = analyse(vp, p_accident, count_fn, args.step, args.vstep, args.conf, args.confirm, args.window)
        verdict = diagnose(res, args.conf)
        save_plot(res, vp, out, args.conf, args.dense)
        snap = out / f"{vp.stem}_image_la_plus_suspecte.jpg"
        if res["peak_frame"] is not None:
            cv2.imwrite(str(snap), res["peak_frame"])

        print(f"=== {vp.name} ({res['duration_s']} s) ===")
        if res["alarm"]:
            print(f"  Accident   : OUI, premiere alarme a {res['first_alarm_s']} s (probabilite max {res['max_p']})")
        else:
            print(f"  Accident   : non (probabilite max {res['max_p']} a {res['peak_t']} s, "
                  f"{res['pct_above']} % des images au-dessus du seuil {args.conf})")
        if res["veh_median"] is not None:
            print(f"  Vehicules  : mediane {res['veh_median']} par image, moyenne {res['veh_mean']}, max {res['veh_max']}")
            if res["veh_median"] >= args.dense:
                print("  Trafic     : dense")
            print(f"  Indice de congestion (calcul de l'application) : moyenne {res['index_mean']}/100 "
                  f"({congestion_level_label(res['index_mean'])}), max {res['index_max']}/100")
        print(f"  DIAGNOSTIC : {verdict}")

        if args.save_db and res["alarm"]:
            try:
                from ml.accident.accident_store import AccidentRecord, connect, save_accident
                conn = connect()
                try:
                    rec = AccidentRecord(location_name=args.location or vp.stem, confidence=res["max_p"],
                                         source_video=vp.name, video_time_sec=res["first_alarm_s"],
                                         media_url=str(snap))
                    print(f"  Base       : accident enregistre (id {save_accident(conn, rec)})")
                finally:
                    conn.close()
            except Exception as e:  # base indisponible : on ne perd pas le diagnostic
                print(f"  [ERREUR BASE] enregistrement impossible : {e}")

        rows.append([vp.name, res["duration_s"], res["max_p"], res["pct_above"],
                     res["first_alarm_s"] if res["alarm"] else "", res["veh_median"], res["veh_mean"],
                     res["index_mean"], res["index_max"], verdict])

    print("\n" + "=" * 86)
    print(f"{'video':28} {'proba max':>9} {'1ere alarme':>12} {'veh.(med.)':>10} {'indice moy.':>11}  diagnostic")
    for r in rows:
        print(f"{r[0][:28]:28} {r[2]:>9} {(str(r[4]) + ' s') if r[4] != '' else '-':>12} "
              f"{str(r[5]) if r[5] is not None else '-':>10} {str(r[7]) if r[7] is not None else '-':>11}  {r[9]}")

    csv_path = out / "diagnostic_videos.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["video", "duree_s", "proba_max", "pct_au_dessus_seuil", "premiere_alarme_s",
                    "vehicules_mediane", "vehicules_moyenne", "indice_congestion_moyen",
                    "indice_congestion_max", "diagnostic"])
        w.writerows(rows)
    print(f"\nTableau : {csv_path}\nCourbes et images suspectes : {out}")


if __name__ == "__main__":
    main()