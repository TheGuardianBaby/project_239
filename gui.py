import tkinter as tk
from tkinter import ttk

events = [
    ("10:20", "Safari", "в фокусе"),
    ("10:18", "Finder", "использование"),
    ("10:15", "Safari", "использование"),
]
all_apps = "все приложения"


def main():
    root = tk.Tk()
    root.title("цифровые следы")
    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)

    apps = [all_apps] + sorted({app for time, app, kind in events})
    choice = ttk.Combobox(frame, values=apps, state="readonly")
    choice.current(0)
    choice.pack(fill="x")

    columns = ("время", "приложение", "событие")
    table = ttk.Treeview(frame, columns=columns, show="headings", height=4)
    for name in columns:
        table.heading(name, text=name)
        table.column(name, width=125)
    table.pack(fill="both", expand=True, pady=8)

    def refresh(event=None):
        table.delete(*table.get_children())
        selected = choice.get()
        for time, app, kind in events:
            if selected == all_apps or selected == app:
                table.insert("", "end", values=(time, app, kind))

    ttk.Label(frame, text="учебные заметки").pack(anchor="w")
    notes = tk.Listbox(frame, height=3, exportselection=False)
    notes.insert("end", "1. тест1", "2. тест2")
    notes.pack(fill="x")

    def delete_note():
        selected = notes.curselection()
        if selected:
            notes.delete(selected[0])

    ttk.Button(frame, text="удалить", command=delete_note).pack(anchor="e")
    choice.bind("<<ComboboxSelected>>", refresh)
    refresh()
    root.mainloop()


if __name__ == "__main__":
    main()
