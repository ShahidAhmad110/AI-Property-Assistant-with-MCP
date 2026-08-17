from datetime import date, datetime, time
from decimal import Decimal

from connection import get_connection


def _json_safe(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.isoformat(sep=" ", timespec="seconds")
    if isinstance(value, (date, time)):
        return value.isoformat()
    return value


def fetch_all(query: str, params: list | tuple | None = None) -> list[dict]:
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(query, params or [])
            columns = [column.name for column in cursor.description]
            return [
                {column: _json_safe(value) for column, value in zip(columns, row)}
                for row in cursor.fetchall()
            ]


def fetch_one(query: str, params: list | tuple | None = None) -> dict | None:
    rows = fetch_all(query, params)
    return rows[0] if rows else None


def execute(query: str, params: list | tuple | None = None) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(query, params or [])
            if cursor.description is None:
                conn.commit()
                return None
            columns = [column.name for column in cursor.description]
            row = cursor.fetchone()
            conn.commit()
            if row is None:
                return None
            return {column: _json_safe(value) for column, value in zip(columns, row)}
