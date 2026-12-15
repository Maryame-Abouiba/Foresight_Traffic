"""Point d'accès unique à PostgreSQL : réutilise db_postgres.get_connection."""
try:
    from dotenv import load_dotenv

    load_dotenv()  # doit s'exécuter avant l'import de db_postgres
except ImportError:
    pass

from src.repositories.db_postgres import get_connection


def get_conn():
    return get_connection()