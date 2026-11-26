import argparse
import platform
import sqlite3
from contextlib import closing
from pathlib import Path


knowledge_path = Path.home() / "Library/Application Support/Knowledge/knowledgeC.db"
notes_path = Path(__file__).resolve().with_name("test.db")
notes_query = "SELECT id, text FROM notes ORDER BY id"
app_streams = "ZSTREAMNAME IN ('/app/usage', '/app/inFocus')"


def prepare_notes(connection):
    connection.execute("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, text TEXT)")
    connection.executemany("INSERT OR IGNORE INTO notes VALUES (?, ?)", [
        (1, "тест1"),
        (2, "тест2"),
    ])


def delete_note(connection, number):
    result = connection.execute("DELETE FROM notes WHERE id = ?", (number,))
    connection.commit()
    return result.rowcount


def demo_delete():
    print("учебная база:", notes_path)

    with closing(sqlite3.connect(notes_path)) as connection:
        prepare_notes(connection)

        print("до удаления:")
        for number, note in connection.execute(notes_query):
            print(f"{number} | {note}")

        print("удалено записей:", delete_note(connection, 1))

        print("после удаления:")
        for number, note in connection.execute(notes_query):
            print(number, "-", note)

    return 0


def open_knowledge():
    return sqlite3.connect(knowledge_path.as_uri() + "?mode=ro", uri=True)


def read_apps():
    with closing(open_knowledge()) as connection:
        rows = connection.execute(f"""
            SELECT DISTINCT ZVALUESTRING
            FROM ZOBJECT
            WHERE {app_streams}
              AND ZVALUESTRING IS NOT NULL AND ZVALUESTRING <> ''
            ORDER BY ZVALUESTRING COLLATE NOCASE, ZVALUESTRING
        """)
        return [app for (app,) in rows]


def read_events(app=None):
    condition = app_streams + " AND (:app IS NULL OR ZVALUESTRING = :app)"
    params = {"app": app}
    with closing(open_knowledge()) as connection:
        counts = dict(connection.execute(f"""
            SELECT ZSTREAMNAME, COUNT(*)
            FROM ZOBJECT
            WHERE {condition}
            GROUP BY ZSTREAMNAME
        """, params))
        events = connection.execute(f"""
            SELECT ZSTREAMNAME, ZVALUESTRING,
                   datetime(ZSTARTDATE + 978307200, 'unixepoch', 'localtime')
            FROM ZOBJECT
            WHERE {condition}
            ORDER BY ZSTARTDATE DESC
            LIMIT 10
        """, params).fetchall()
    return counts, events


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo-delete", action="store_true")
    if parser.parse_args().demo_delete:
        return demo_delete()

    print("macOS", platform.mac_ver()[0])
    print("база:", knowledge_path)
    try:
        counts, events = read_events()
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
