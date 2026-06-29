import os
import shutil
import sys
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


def _runtime_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return BASE_DIR


def _default_database_path() -> Path:
    if getattr(sys, "frozen", False):
        data_root = Path(
            os.environ.get(
                "PHOTORESIST_DATA_DIR",
                Path(os.environ.get("LOCALAPPDATA", _runtime_base_dir()))
                / "PhotolithResistManager",
            )
        )
        data_root.mkdir(parents=True, exist_ok=True)
        db_path = data_root / "database.db"
        seed_db = _runtime_base_dir() / "database.db"
        if not db_path.exists() and seed_db.exists():
            shutil.copy2(seed_db, db_path)
        return db_path
    return BASE_DIR / "database.db"


def get_data_dir() -> Path:
    if getattr(sys, "frozen", False):
        data_root = Path(
            os.environ.get(
                "PHOTORESIST_DATA_DIR",
                Path(os.environ.get("LOCALAPPDATA", _runtime_base_dir()))
                / "PhotolithResistManager",
            )
        )
        data_root.mkdir(parents=True, exist_ok=True)
        return data_root
    return BASE_DIR


class BaseConfig:
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{_default_database_path()}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-secret")


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class ProductionConfig(BaseConfig):
    DEBUG = False
