from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from src.services.types import CaptionResult


@dataclass(slots=True)
class DatabaseWriteResult:
    inserted_id: int | None = None
    error: str | None = None


class MySQLResultStore:
    def __init__(self, config: dict[str, Any] | None = None) -> None:
        config = config or {}
        self.enabled = bool(config.get("enabled", False))
        self.host = str(config.get("host", "127.0.0.1"))
        self.port = int(config.get("port", 3306))
        self.user = str(config.get("user", "root"))
        self.password = str(config.get("password", ""))
        self.database = str(config.get("database", "blip_vision_assistant"))
        self.charset = str(config.get("charset", "utf8mb4"))
        self.connect_timeout = int(config.get("connect_timeout", 5))
        self._initialized = False

    def _connect(self, with_database: bool = True):
        import pymysql

        kwargs: dict[str, Any] = {
            "host": self.host,
            "port": self.port,
            "user": self.user,
            "password": self.password,
            "charset": self.charset,
            "connect_timeout": self.connect_timeout,
            "read_timeout": self.connect_timeout,
            "write_timeout": self.connect_timeout,
            "autocommit": True,
        }
        if with_database:
            kwargs["database"] = self.database
        return pymysql.connect(**kwargs)

    @staticmethod
    def _quote_identifier(value: str) -> str:
        return "`" + value.replace("`", "``") + "`"

    def initialize(self) -> None:
        if not self.enabled or self._initialized:
            return
        database_name = self._quote_identifier(self.database)
        with self._connect(with_database=False) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"CREATE DATABASE IF NOT EXISTS {database_name} "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
        with self._connect(with_database=True) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS caption_results (
                        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                        source VARCHAR(32) NOT NULL,
                        filename VARCHAR(255) NOT NULL,
                        caption_en LONGTEXT NULL,
                        caption_zh LONGTEXT NULL,
                        keywords_json LONGTEXT NULL,
                        keywords_text LONGTEXT NULL,
                        audio_path TEXT NULL,
                        heatmap_path TEXT NULL,
                        model_name VARCHAR(255) NULL,
                        generation_time DOUBLE NULL,
                        sequence_score DOUBLE NULL,
                        error LONGTEXT NULL,
                        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        PRIMARY KEY (id),
                        INDEX idx_caption_results_created_at (created_at),
                        INDEX idx_caption_results_filename (filename),
                        INDEX idx_caption_results_source (source)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                    COLLATE=utf8mb4_unicode_ci
                    """
                )
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS batch_exports (
                        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                        xlsx_path TEXT NOT NULL,
                        zip_path TEXT NULL,
                        total_count INT NOT NULL,
                        success_count INT NOT NULL,
                        failed_count INT NOT NULL,
                        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        PRIMARY KEY (id),
                        INDEX idx_batch_exports_created_at (created_at)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                    COLLATE=utf8mb4_unicode_ci
                    """
                )
        self._initialized = True

    def save_result(
        self,
        result: CaptionResult,
        source: str,
    ) -> DatabaseWriteResult:
        if not self.enabled:
            return DatabaseWriteResult()
        try:
            self.initialize()
            keywords_text = "、".join(result.keywords)
            payload = (
                source,
                result.filename,
                result.caption_en,
                result.caption_zh,
                json.dumps(result.keywords, ensure_ascii=False),
                keywords_text,
                result.audio_path,
                result.heatmap_path,
                result.model_name,
                result.generation_time,
                result.sequence_score,
                result.error,
            )
            with self._connect(with_database=True) as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO caption_results (
                            source,
                            filename,
                            caption_en,
                            caption_zh,
                            keywords_json,
                            keywords_text,
                            audio_path,
                            heatmap_path,
                            model_name,
                            generation_time,
                            sequence_score,
                            error
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        payload,
                    )
                    return DatabaseWriteResult(inserted_id=int(cursor.lastrowid))
        except Exception as exc:
            return DatabaseWriteResult(error=str(exc))

    def save_batch_export(
        self,
        results: Iterable[CaptionResult],
        xlsx_path: str | Path,
        zip_path: str | Path | None,
    ) -> DatabaseWriteResult:
        if not self.enabled:
            return DatabaseWriteResult()
        rows = list(results)
        try:
            self.initialize()
            failed_count = sum(1 for row in rows if row.error)
            payload = (
                str(xlsx_path),
                str(zip_path) if zip_path else None,
                len(rows),
                len(rows) - failed_count,
                failed_count,
            )
            with self._connect(with_database=True) as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO batch_exports (
                            xlsx_path,
                            zip_path,
                            total_count,
                            success_count,
                            failed_count
                        ) VALUES (%s, %s, %s, %s, %s)
                        """,
                        payload,
                    )
                    return DatabaseWriteResult(inserted_id=int(cursor.lastrowid))
        except Exception as exc:
            return DatabaseWriteResult(error=str(exc))
