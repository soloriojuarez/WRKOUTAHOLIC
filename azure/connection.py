"""
connection.py
Opens an Azure SQL connection using the settings in ../.env. No secret is
stored in code or printed.
"""

import os
import time
from pathlib import Path

import pyodbc
from dotenv import load_dotenv

ENV_PATH = Path(__file__).parent.parent / ".env"
REQUIRED = ["AZURE_SQL_SERVER", "AZURE_SQL_DATABASE", "AZURE_SQL_USER", "AZURE_SQL_PASSWORD"]
# A free database pauses when idle, and its first connection can fail while it wakes.
WAKING_UP_ERRORS = ("40613", "HYT00", "08001")


def _escape(value: str) -> str:
    """Wrap a value in braces so characters like ; are safe in the string."""
    return "{" + value.replace("}", "}}") + "}"


def connect(attempts: int = 4, wait_seconds: int = 15):
    load_dotenv(ENV_PATH)
    missing = [key for key in REQUIRED if not os.getenv(key)]
    if missing:
        raise SystemExit(f"Missing in .env: {', '.join(missing)}")

    connection_string = (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER=tcp:{os.environ['AZURE_SQL_SERVER']},1433;"
        f"DATABASE={_escape(os.environ['AZURE_SQL_DATABASE'])};"
        f"UID={_escape(os.environ['AZURE_SQL_USER'])};"
        f"PWD={_escape(os.environ['AZURE_SQL_PASSWORD'])};"
        "Encrypt=yes;TrustServerCertificate=no;"
    )
    for attempt in range(1, attempts + 1):
        try:
            return pyodbc.connect(connection_string, timeout=30)
        except pyodbc.Error as error:
            waking = any(code in str(error) for code in WAKING_UP_ERRORS)
            if not waking or attempt == attempts:
                raise
            print(f"Database not ready (attempt {attempt}/{attempts}); retrying in {wait_seconds}s")
            time.sleep(wait_seconds)
