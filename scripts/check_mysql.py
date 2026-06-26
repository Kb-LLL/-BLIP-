from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.common import load_yaml
from src.services.database import MySQLResultStore


def main() -> None:
    config = load_yaml("configs/app.yaml").get("database", {})
    store = MySQLResultStore(config)
    if not store.enabled:
        print("MySQL persistence is disabled in configs/app.yaml.")
        return
    store.initialize()
    with store._connect(with_database=True) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM caption_results")
            result_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM batch_exports")
            export_count = cursor.fetchone()[0]
    print(
        "MySQL OK: "
        f"{store.host}:{store.port}/{store.database}, "
        f"caption_results={result_count}, batch_exports={export_count}"
    )


if __name__ == "__main__":
    main()
