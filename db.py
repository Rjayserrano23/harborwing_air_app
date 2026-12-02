"""
Database connection and friendly MySQL error translation for HarborWing Air.
Uses configurable environment variables loaded from .env (never hardcoded secrets).
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Generator

import mysql.connector
from mysql.connector import Error as MySQLError


def get_db_connection() -> mysql.connector.MySQLConnection:
    """Create a new MySQL connection from environment configuration."""
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "harborwing_air"),
        autocommit=False,
    )


@contextmanager
def db_cursor(dictionary: bool = True) -> Generator[tuple[mysql.connector.MySQLConnection, mysql.connector.cursor.MySQLCursor], None, None]:
    """
    Context manager yielding (connection, cursor) with automatic rollback on error
    and guaranteed connection cleanup.
    """
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=dictionary)
    try:
        yield conn, cursor
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def friendly_mysql_error(err: MySQLError, entity_name: str = "record") -> str:
    """Translate raw MySQL error codes into clear, user-friendly messages."""
    errno = getattr(err, "errno", None)
    msg = str(err)

    if errno == 1451:
        return (
            f"Cannot delete this {entity_name} because it is referenced by existing records "
            "(foreign-key protection). Remove or reassign dependent records first."
        )
    if errno == 1452:
        return (
            f"Invalid reference when saving {entity_name}: one of the selected parent records "
            "(such as airport, passenger, flight schedule, or calendar date) does not exist."
        )
    if errno == 1062:
        return f"Duplicate {entity_name}: a record or link with that unique key already exists."
    if errno == 3819:
        return f"Validation rule failed in the database for {entity_name}: {msg}"
    return f"Database error ({errno}): {msg}"
