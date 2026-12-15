"""Teste la connexion PostgreSQL en affichant l'erreur complète (sans le mot de passe)."""
import os

import psycopg2
from dotenv import load_dotenv

load_dotenv()
cfg = dict(
    host=os.environ.get("PGHOST", "localhost"),
    port=os.environ.get("PGPORT", "5432"),
    dbname=os.environ.get("PGDATABASE"),
    user=os.environ.get("PGUSER"),
    password=os.environ.get("PGPASSWORD"),
)
print({k: v for k, v in cfg.items() if k != "password"})


def attempt(label):
    try:
        conn = psycopg2.connect(**cfg, connect_timeout=5)
        print(label, ": connexion OK")
        conn.close()
        return True
    except Exception as e:
        print(label, ":", type(e).__name__, repr(e))
        return False


if not attempt("encodage par défaut"):
    os.environ["PGCLIENTENCODING"] = "WIN1252"  # messages d'erreur d'un serveur Windows en français
    attempt("avec WIN1252")