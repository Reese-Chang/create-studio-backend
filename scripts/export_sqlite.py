"""將舊 Django SQLite 資料匯出為 D1 SQL；不匯出登入憑證。"""
import argparse
import datetime
import os
from pathlib import Path
import sqlite3
import uuid

TABLES = ["banner_slides", "about_items", "service_items", "work_items", "review_items", "faq_items"]


def quote(value):
    """轉為 SQLite 常值，保護單引號與空值。"""
    if value is None:
        return "NULL"
    if isinstance(value, (int, float)):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def timestamp(value):
    """將 Django 日期正規化成 UTC ISO 格式，讓 Session 與排序比較一致。"""
    if not value:
        return value
    parsed = datetime.datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.timezone.utc)
    return parsed.astimezone(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def insert(table, row):
    """產生單筆 INSERT SQL；欄位來源只使用固定表格的 SQLite schema。"""
    columns = ", ".join('"' + key + '"' for key in row)
    return f'INSERT INTO "{table}" ({columns}) VALUES ({", ".join(quote(value) for value in row.values())});'


def export(source, output):
    """唯讀開啟舊資料庫，保留內容 ID 與帳號密碼雜湊，產生僅擁有者可讀的檔案。"""
    connection = sqlite3.connect(f"file:{source.resolve()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    statements = []
    try:
        for table in TABLES:
            for item in connection.execute(f'SELECT * FROM "{table}" ORDER BY created_at, id'):
                row = dict(item)
                row["id"] = str(uuid.UUID(row["id"]))
                for field in ("created_at", "updated_at"):
                    row[field] = timestamp(row[field])
                statements.append(insert(table, row))
        for item in connection.execute("SELECT id, username, email, password, is_active, last_login FROM auth_user"):
            row = dict(item)
            if not row["password"].startswith("pbkdf2_sha256$"):
                raise ValueError(f'帳號 {row["username"]} 的密碼格式不支援，請先用 Django 重設密碼後再匯出')
            row["last_login"] = timestamp(row["last_login"])
            statements.append(insert("admin_users", row))
        hero = connection.execute("SELECT brand_name, subtitle, updated_at FROM hero_settings WHERE id = 1").fetchone()
        if hero:
            statements.append("UPDATE hero_settings SET " + ", ".join(
                f'{key} = {quote(timestamp(value) if key == "updated_at" else value)}' for key, value in dict(hero).items()
            ) + " WHERE id = 1;")
        output.parent.mkdir(parents=True, exist_ok=True)
        # 不覆蓋既有匯出檔；檔案含密碼雜湊，不應提交至 Git。
        descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w") as stream:
            stream.write("\n".join(statements) + "\n")
        print(f"已匯出 {len(statements)} 筆操作至 {output}（未匯出 Session，需重新登入）")
    finally:
        connection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("db.sqlite3"))
    parser.add_argument("--output", type=Path, default=Path("data-export/legacy.sql"))
    arguments = parser.parse_args()
    export(arguments.source, arguments.output)
