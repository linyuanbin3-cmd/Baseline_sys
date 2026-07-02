import os
import shutil
import sys
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


def _runtime_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return BASE_DIR


def _default_data_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(os.environ.get("PHOTORESIST_DATA_DIR", _runtime_base_dir()))
    return BASE_DIR


def _bundled_seed_database() -> Path | None:
    candidates = [
        _runtime_base_dir() / "database.db",
    ]
    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        candidates.append(Path(bundle_dir) / "database.db")

    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _default_database_path() -> Path:
    if getattr(sys, "frozen", False):
        data_root = _default_data_root()
        data_root.mkdir(parents=True, exist_ok=True)
        db_path = data_root / "database.db"
        seed_db = _bundled_seed_database()
        if not db_path.exists() and seed_db is not None and seed_db != db_path:
            shutil.copy2(seed_db, db_path)
        return db_path
    return BASE_DIR / "database.db"


def get_data_dir() -> Path:
    if getattr(sys, "frozen", False):
        data_root = _default_data_root()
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
