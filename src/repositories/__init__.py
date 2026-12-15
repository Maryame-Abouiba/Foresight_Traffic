"""Foresight Traffic — src/repositories package."""
import os

import psycopg2
from dotenv import load_dotenv

load_dotenv()


def get_conn():
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL non défini (voir .env.example)")
    return psycopg2.connect(url)