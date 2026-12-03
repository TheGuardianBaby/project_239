import argparse
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

test_db = Path(__file__).resolve().with_name("test.db")
knowledge_db = Path.home() / "Library" / "Application Support" / "Knowledge" / "knowledgeC.db"
event_names = {"/app/usage": "использование", "/app/inFocus": "в фокусе"}
app_names = {"com.apple.Safari": "Safari", "com.apple.finder": "Finder"}
all_apps = "все приложения"


def import_events(source=knowledge_db, destination=test_db):
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as knowledge:
        rows = knowledge.execute("""
            SELECT ZSTARTDATE, ZVALUESTRING, ZSTREAMNAME
            FROM ZOBJECT
            WHERE ZSTREAMNAME IN (?, ?)
        """, tuple(event_names))

        with closing(sqlite3.connect(destination)) as database, database:
            database.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    start_date REAL,
                    bundle_id TEXT,
                    stream TEXT NOT NULL
                )
            """)
            database.execute("DELETE FROM events")
            result = database.executemany("INSERT INTO events VALUES (?, ?, ?)", rows)
            return result.rowcount


def load_events(path=test_db):
    if not path.is_file():
        return []

    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as database:
        if not database.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'events'").fetchone():
            return []
        return [
            (start or "время неизвестно", app_names.get(app, app) or "приложение неизвестно", event_names[stream])
            for start, app, stream in database.execute("""
                SELECT datetime(start_date + 978307200, 'unixepoch', 'localtime'), bundle_id, stream
                FROM events
                ORDER BY start_date DESC
            """)
        ]


def main():
    from tkinter import Tk, Listbox, messagebox, ttk

    root = Tk()
    root.title("цифровые следы")
    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)

    events = []
    choice = ttk.Combobox(frame, values=[all_apps], state="readonly")
    choice.set(all_apps)
    choice.pack(fill="x")

    controls = ttk.Frame(frame)
    controls.pack(fill="x", pady=(8, 0))
    status = ttk.Label(controls)
    status.pack(side="left", padx=(0, 8))

    table_frame = ttk.Frame(frame)
    table_frame.pack(fill="both", expand=True, pady=8)
    columns = ("время", "приложение", "событие")
    table = ttk.Treeview(table_frame, columns=columns, show="headings", height=10)
    for name in columns:
        table.heading(name, text=name)
    table.column("время", width=165)
    table.column("приложение", width=260)
    table.column("событие", width=125)
    scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    table.pack(side="left", fill="both", expand=True)

    def refresh(event=None):
        table.delete(*table.get_children())
        selected = choice.get()
        for time, app, kind in events:
            if selected == all_apps or selected == app:
                table.insert("", "end", values=(time, app, kind))

    def reload_events():
        nonlocal events
        events = load_events()
        apps = [all_apps] + sorted({app for _, app, _ in events})
        choice.configure(values=apps)
        if choice.get() not in apps:
            choice.set(all_apps)
        status.configure(text=f"Событий в базе: {len(events)}" if events else "Событий пока нет")
        refresh()

    def import_into_table(source):
        try:
            import_events(source)
            reload_events()
        except sqlite3.Error as error:
            messagebox.showerror(
                "Ошибка импорта", f"Не удалось загрузить события.\n\n{error}", parent=root
            )

    ttk.Button(controls, text="Импорт из Knowledge", command=lambda: import_into_table(knowledge_db)).pack(side="left")

    ttk.Label(frame, text="учебные заметки").pack(anchor="w")
    notes = Listbox(frame, height=3, exportselection=False)
    notes.insert("end", "1. тест1", "2. тест2")
    notes.pack(fill="x")

    def delete_note():
        selected = notes.curselection()
        if selected:
            notes.delete(selected[0])

    ttk.Button(frame, text="удалить", command=delete_note).pack(anchor="e")
    choice.bind("<<ComboboxSelected>>", refresh)
    try:
        reload_events()
    except sqlite3.Error as error:
        status.configure(text="Не удалось открыть тестовую базу")
        messagebox.showerror("Ошибка чтения", str(error), parent=root)
    root.mainloop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--import-knowledge", nargs="?", const=knowledge_db, type=Path, metavar="FILE")
    args = parser.parse_args()
    if args.import_knowledge is None:
        main()
    else:
        try:
            count = import_events(args.import_knowledge)
        except sqlite3.Error as error:
            sys.exit(f"Не удалось импортировать события: {error}")
        print(f"Импортировано событий: {count}")
