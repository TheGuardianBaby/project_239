import argparse
import platform
import sqlite3
from contextlib import closing
from pathlib import Path


def demo_delete():
    path = Path(__file__).resolve().with_name("test.db")
    query = "SELECT id, text FROM notes ORDER BY id"
    print("учебная база:", path)

    with closing(sqlite3.connect(path)) as connection:
        connection.execute("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, text TEXT)")
        connection.executemany("INSERT OR IGNORE INTO notes VALUES (?, ?)", [
            (1, "тест1"),
            (2, "тест2"),
        ])

        print("до удаления:")
        for number, note in connection.execute(query):
            print(f"{number} | {note}")

        number_to_delete = 1
        result = connection.execute("DELETE FROM notes WHERE id = ?", (number_to_delete,))
        connection.commit()
        print("удалено записей:", result.rowcount)

        print("после удаления:")
        for number, note in connection.execute(query):
            print(number, "-", note)

    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo-delete", action="store_true")
    args = parser.parse_args()

    if args.demo_delete:
        return demo_delete()

    version = platform.mac_ver()[0]
    path = Path.home() / "Library/Application Support/Knowledge/knowledgeC.db"

    print("macOS",version)
    print("база:", path)
    try:
        connection = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        try:
            counts = dict(connection.execute("""
                SELECT ZSTREAMNAME, COUNT(*)
                FROM ZOBJECT
                WHERE ZSTREAMNAME IN ('/app/usage', '/app/inFocus')
                GROUP BY ZSTREAMNAME
            """))
            events = connection.execute("""
                SELECT ZSTREAMNAME, ZVALUESTRING,
                       datetime(ZSTARTDATE + 978307200, 'unixepoch', 'localtime')
                FROM ZOBJECT
                WHERE ZSTREAMNAME IN ('/app/usage', '/app/inFocus')
                ORDER BY ZSTARTDATE DESC
                LIMIT 10
            """).fetchall()
        finally:
            connection.close()
        print(counts, events)
    except sqlite3.Error as error:
        print("не удалось прочитать базу:", error)
        return 1

    print("использование приложений:", counts.get('/app/usage', 0))
    print("приложения в фокусе:", counts.get('/app/inFocus', 0))
    if events:
        print("\nпоследние записи по времени:")
    for stream, app, start in events:
        print(f"{start or 'время неизвестно'} | {stream} | {app or 'приложение неизвестно'}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
