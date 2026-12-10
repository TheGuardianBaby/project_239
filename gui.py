import argparse
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

test_db = Path(__file__).resolve().with_name("test.db")
privacy_db = test_db.with_name("privacy.db")
knowledge_db = Path.home() / "Library" / "Application Support" / "Knowledge" / "knowledgeC.db"
event_names = {"/app/usage": "использование", "/app/inFocus": "в фокусе"}
app_names = {"com.apple.Safari": "Safari", "com.apple.finder": "Finder"}
all_apps = "все приложения"
sensitive_reason = "Приложение отмечено как чувствительное"


class EventImportError(Exception):
    pass


def app_label(bundle_id):
    return app_names.get(bundle_id, bundle_id) or "приложение неизвестно"


def load_sensitive_apps(path=privacy_db):
    if not path.is_file():
        return set()
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as database:
        return {bundle_id for (bundle_id,) in database.execute("SELECT bundle_id FROM sensitive_apps")}


def save_sensitive_apps(bundle_ids, path=privacy_db):
    with closing(sqlite3.connect(path)) as database, database:
        database.execute("CREATE TABLE IF NOT EXISTS sensitive_apps (bundle_id TEXT PRIMARY KEY NOT NULL)")
        database.execute("DELETE FROM sensitive_apps")
        database.executemany("INSERT INTO sensitive_apps VALUES (?)", ((bundle_id,) for bundle_id in bundle_ids))


def import_events(source=knowledge_db, destination=test_db):
    try:
        with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as knowledge:
            rows = knowledge.execute("""
                SELECT ZSTARTDATE, ZVALUESTRING, ZSTREAMNAME
                FROM ZOBJECT
                WHERE ZSTREAMNAME IN (?, ?)
            """, tuple(event_names)).fetchall()
    except (OSError, sqlite3.Error) as error:
        message = f"Не удалось прочитать источник {source.name}."
        code = getattr(error, "sqlite_errorcode", None)
        if source == knowledge_db and (
            isinstance(error, PermissionError)
            or code in (sqlite3.SQLITE_CANTOPEN, sqlite3.SQLITE_PERM, sqlite3.SQLITE_AUTH)
        ):
            message += (
                "\n\nПроверь, что у приложения «Цифровые следы» включён "
                "«Полный доступ к диску» в разделе «Конфиденциальность и безопасность». "
                "Затем закрой и снова открой приложение."
            )
        raise EventImportError(f"{message}\n\n{error}") from error

    try:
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
    except sqlite3.Error as error:
        raise EventImportError(f"Не удалось записать события в {destination.name}.\n\n{error}") from error


def load_events(path=test_db):
    if not path.is_file():
        return []

    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as database:
        if not database.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'events'").fetchone():
            return []
        return [
            (start or "время неизвестно", bundle_id or "", event_names[stream])
            for start, bundle_id, stream in database.execute("""
                SELECT datetime(start_date + 978307200, 'unixepoch', 'localtime'), bundle_id, stream
                FROM events
                ORDER BY start_date DESC
            """)
        ]


def visible_events(events, selected_app, sensitive_apps, only_sensitive):
    for time, bundle_id, kind in events:
        is_sensitive = bundle_id in sensitive_apps
        if selected_app is not None and selected_app != bundle_id:
            continue
        if only_sensitive and not is_sensitive:
            continue
        reason = sensitive_reason if is_sensitive else ""
        yield time, app_label(bundle_id), kind, reason


def main():
    from tkinter import BooleanVar, Listbox, Tk, Toplevel, messagebox, ttk

    root = Tk()
    root.title("цифровые следы")
    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)

    events = []
    sensitive_apps = set()
    app_options = [None]
    filters = ttk.Frame(frame)
    filters.pack(fill="x")
    choice = ttk.Combobox(filters, values=[all_apps], state="readonly")
    choice.current(0)
    choice.pack(side="left", fill="x", expand=True)
    sensitive_only = BooleanVar(value=False)

    controls = ttk.Frame(frame)
    controls.pack(fill="x", pady=(8, 0))
    status = ttk.Label(controls)
    status.pack(side="left", padx=(0, 8))

    table_frame = ttk.Frame(frame)
    table_frame.pack(fill="both", expand=True, pady=8)
    columns = ("время", "приложение", "событие", "причина")
    table = ttk.Treeview(table_frame, columns=columns, show="headings", height=10)
    for name in columns:
        table.heading(name, text=name)
    table.column("время", width=165)
    table.column("приложение", width=260)
    table.column("событие", width=125)
    table.column("причина", width=335)
    scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    table.pack(side="left", fill="both", expand=True)

    def refresh(event=None):
        table.delete(*table.get_children())
        selected_index = choice.current()
        selected_app = app_options[selected_index] if selected_index > 0 else None
        only_sensitive = sensitive_only.get()
        rows = list(visible_events(events, selected_app, sensitive_apps, only_sensitive))
        for row in rows:
            table.insert("", "end", values=row)
        if not events:
            status.configure(text="Событий пока нет")
        elif only_sensitive or selected_index > 0:
            status.configure(text=f"Показано событий: {len(rows)} из {len(events)}")
        else:
            status.configure(text=f"Событий в базе: {len(events)}")

    def reload_events():
        nonlocal events, app_options
        selected_index = choice.current()
        selected = app_options[selected_index] if selected_index >= 0 else None
        events = load_events()
        app_options = [None] + sorted({bundle_id for _, bundle_id, _ in events}, key=app_label)
        choice.configure(values=[all_apps] + [app_label(bundle_id) for bundle_id in app_options[1:]])
        choice.current(app_options.index(selected) if selected in app_options else 0)
        refresh()

    def edit_sensitive_apps():
        available = {bundle_id for _, bundle_id, _ in events if bundle_id} | sensitive_apps
        if not available:
            messagebox.showinfo("Чувствительные приложения", "сначала нужно ирмпортировать события", parent=root)
            return
        bundle_ids = sorted(available, key=lambda bundle_id: (app_label(bundle_id).casefold(), bundle_id))
        dialog = Toplevel(root)
        dialog.title("Чувствительные приложения")
        dialog.transient(root)
        content = ttk.Frame(dialog, padding=12)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text="нажми на приложение, чтобы выбрать его или снять выделение").pack(anchor="w")
        list_frame = ttk.Frame(content)
        list_frame.pack(fill="both", expand=True, pady=8)
        app_list = Listbox(list_frame, selectmode="multiple", exportselection=False, width=58)
        app_scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=app_list.yview)
        app_list.configure(yscrollcommand=app_scrollbar.set)
        app_scrollbar.pack(side="right", fill="y")
        app_list.pack(side="left", fill="both", expand=True)
        for index, bundle_id in enumerate(bundle_ids):
            app_list.insert("end", app_label(bundle_id))
            if bundle_id in sensitive_apps:
                app_list.selection_set(index)

        def save_selection():
            nonlocal sensitive_apps
            selected = {bundle_ids[index] for index in app_list.curselection()}
            try:
                save_sensitive_apps(selected)
            except sqlite3.Error as error:
                messagebox.showerror("Ошибка сохранения", str(error), parent=dialog)
                return
            sensitive_apps = selected
            dialog.destroy()
            refresh()

        ttk.Button(content, text="Сохранить", command=save_selection).pack(side="right")
        ttk.Button(content, text="Отмена", command=dialog.destroy).pack(side="right", padx=(0, 8))
        dialog.wait_visibility()
        dialog.grab_set()
        app_list.focus_set()

    def import_into_table(source):
        try:
            import_events(source)
        except EventImportError as error:
            messagebox.showerror("Ошибка импорта", str(error), parent=root)
            return
        try:
            reload_events()
        except sqlite3.Error as error:
            messagebox.showerror(
                "Ошибка чтения", f"События импортированы, но таблицу не удалось обновить.\n\n{error}", parent=root
            )

    ttk.Checkbutton(filters, text="Только чувствительные", variable=sensitive_only, command=refresh).pack(side="left", padx=8)
    ttk.Button(filters, text="Настроить список", command=edit_sensitive_apps).pack(side="left")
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
        sensitive_apps = load_sensitive_apps()
    except sqlite3.Error as error:
        messagebox.showerror("Ошибка чтения", str(error), parent=root)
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
        except EventImportError as error:
            sys.exit(str(error))
        print(f"Импортировано событий: {count}")
