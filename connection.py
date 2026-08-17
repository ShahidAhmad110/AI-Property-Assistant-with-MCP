import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

database_url = os.getenv("DATABASE_URL")


def get_connection():
    if not database_url:
        raise ValueError("Please set environment variable 'DATABASE_URL'")

    return psycopg.connect(database_url)
