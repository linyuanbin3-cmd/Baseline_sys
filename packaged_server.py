import logging
import os
import sys
from pathlib import Path

from app import create_app
from config import ProductionConfig
from modules.core.backup import start_periodic_backup


def _data_dir() -> Path:
    root = os.environ.get("PHOTORESIST_DATA_DIR")
    if root:
        path = Path(root)
    else:
        path = Path(os.environ.get("LOCALAPPDATA", Path(sys.executable).resolve().parent))
        path = path / "PhotolithResistManager"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _configure_logging() -> None:
    log_file = _data_dir() / "server.log"
    logging.basicConfig(
        filename=log_file,
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        encoding="utf-8",
    )


def main() -> None:
    _configure_logging()
    app = create_app(config_object=ProductionConfig)
    start_periodic_backup(app.config["SQLALCHEMY_DATABASE_URI"])
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)


if __name__ == "__main__":
    main()
