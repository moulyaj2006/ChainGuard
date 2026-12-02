"""
ChainGuard Configuration Module
Handles environment variables and database settings for MySQL and SQLite.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Base directory of the project
BASE_DIR = Path(__file__).resolve().parent

# Load .env file from the project directory
load_dotenv(BASE_DIR / ".env")


class Config:
    """Application configuration holder."""
    # Database mode: 'mysql' or 'sqlite'
    DB_TYPE = os.getenv("DB_TYPE", "sqlite").strip().lower()

    # MySQL connection parameters
    DB_HOST = os.getenv("DB_HOST", "localhost").strip()
    DB_PORT = int(os.getenv("DB_PORT", 3306))
    DB_USER = os.getenv("DB_USER", "root").strip()
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "chainguard_db").strip()

    # SQLite file path
    SQLITE_PATH = str(BASE_DIR / os.getenv("SQLITE_PATH", "chainguard.db"))

    # Web Server Settings
    SECRET_KEY = os.getenv("SECRET_KEY", "chainguard-dev-secret-key-998877")
    PORT = int(os.getenv("PORT", 5001))
    DEBUG = os.getenv("FLASK_ENV", "development").lower() == "development"
