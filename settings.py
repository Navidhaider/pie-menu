"""A small window for adding and removing things in the pie menu."""
import json
import os
import shutil
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "menu.json"


def load():
    if not CONFIG.exists():
        shutil.copy(HERE / "menu.example.json", CONFIG)
    with open(CONFIG, encoding="utf-8-sig") as handle:
        return json.load(handle)


def save(config):
    temp = CONFIG.with_suffix(".tmp")
    temp.write_text(json.dumps(config, indent=2), encoding="utf-8")
    os.replace(temp, CONFIG)


def add_item(config, group_name, label, target):
    """Put an item in a group, making the group if needed."""
    group = next((g for g in config["groups"] if g["label"] == group_name), None)
    if group is None:
        group = {"label": group_name, "items": []}
        config["groups"].append(group)
    group["items"].append({"label": label, "open": target})


def remove(config, group_index, item_index=None):
    """Remove one item, or a whole group when item_index is None."""
    if item_index is None:
        del config["groups"][group_index]
    else:
        del config["groups"][group_index]["items"][item_index]


class Settings:
    def __init__(self, window):
        self.window = window
        window.title("Pie menu settings")
        window.geometry("520x440")
        window.minsize(460, 360)
        tk.Label(window, text="Each group is one slice of the wheel. Select a group, then add to it.",
                 anchor="w").pack(fill="x", padx=12, pady=(12, 6))
        self.tree = ttk.Treeview(window, columns=("opens",), selectmode="browse")
        self.tree.heading("#0", text="Name")
        self.tree.heading("opens", text="Opens")
        self.tree.column("#0", width=190, stretch=False)
        self.tree.pack(fill="both", expand=True, padx=12)
        for row in ((("Add folder", self.add_folder), ("Add file or program", self.add_file),
                     ("Add website", self.add_website)),
                    (("New group", self.new_group), ("Rename", self.rename), ("Remove", self.delete))):
            bar = tk.Frame(window)
            bar.pack(fill="x", padx=12, pady=(8, 0))
            for text, command in row:
                ttk.Button(bar, text=text, command=command).pack(side="left", expand=True, fill="x", padx=3)
        tk.Label(window, text="Changes are saved at once and show the next time you open the wheel.",
                 anchor="w").pack(fill="x", padx=12, pady=8)
        self.refresh()

    def refresh(self, select=None):
        try:
            self.config = load()
        except Exception as error:
            messagebox.showerror("Pie menu", f"menu.json has a mistake:\n{error}", parent=self.window)
            self.window.destroy()
            return
        self.tree.delete(*self.tree.get_children())
        for g, group in enumerate(self.config["groups"]):
            self.tree.insert("", "end", iid=str(g), text=group["label"], open=True)
            for i, entry in enumerate(group["items"]):
                opens = entry.get("open") or f"({entry.get('action', '')})"
                self.tree.insert(str(g), "end", iid=f"{g}:{i}", text=entry["label"], values=(opens,))
        if select is not None and self.tree.exists(select):
            self.tree.selection_set(select)
            self.tree.see(select)

    def selected(self):
        """(group index, item index). Either can be None."""
        picked = self.tree.selection()
        if not picked:
            return None, None
        group, _, item = picked[0].partition(":")
        return int(group), int(item) if item else None

    def ask(self, question, start=""):
        answer = simpledialog.askstring("Pie menu", question, initialvalue=start, parent=self.window)
        return answer.strip() if answer else ""

    def target_group(self):
        group = self.selected()[0]
        if group is not None:
            return self.config["groups"][group]["label"]
        return self.ask("Which group? Type a name, such as Work.", "My folders")

    def add(self, target, suggestion):
        group = self.target_group()
        label = group and self.ask("Name to show on the wheel:", suggestion)
        if not label:
            return
        add_item(self.config, group, label, target)
        save(self.config)
        index = next(g for g, entry in enumerate(self.config["groups"]) if entry["label"] == group)
        self.refresh(str(index))

    def add_folder(self):
        path = filedialog.askdirectory(title="Choose a folder", parent=self.window)
        if path:
            path = os.path.normpath(path)
            self.add(path, Path(path).name or path)

    def add_file(self):
        path = filedialog.askopenfilename(title="Choose a file or program", parent=self.window)
        if path:
            self.add(os.path.normpath(path), Path(path).stem)

    def add_website(self):
        address = self.ask("Website address:", "https://")
        if address in ("", "https://"):
            return
        if "://" not in address:
            address = "https://" + address
        self.add(address, address.split("://")[1].split("/")[0].removeprefix("www."))

    def new_group(self):
        name = self.ask("Name of the new group:")
        if name:
            self.config["groups"].append({"label": name, "items": []})
            save(self.config)
            self.refresh(str(len(self.config["groups"]) - 1))

    def rename(self):
        group, item = self.selected()
        if group is None:
            return
        entry = self.config["groups"][group]
        if item is not None:
            entry = entry["items"][item]
        name = self.ask("New name:", entry["label"])
        if name:
            entry["label"] = name
            save(self.config)
            self.refresh(self.tree.selection()[0])

    def delete(self):
        group, item = self.selected()
        if group is None:
            return
        entry = self.config["groups"][group]
        name = entry["label"] if item is None else entry["items"][item]["label"]
        what = f"the group {name} and everything in it" if item is None else name
        if not messagebox.askyesno("Pie menu", f"Remove {what} from the wheel?\nNo files are deleted.",
                                   parent=self.window):
            return
        if item is None and len(self.config["groups"]) == 1:
            messagebox.showinfo("Pie menu", "The wheel needs at least one group.", parent=self.window)
            return
        remove(self.config, group, item)
        save(self.config)
        self.refresh()


def open_settings(root):
    window = tk.Toplevel(root)
    Settings(window)
    window.lift()
    window.focus_force()


if __name__ == "__main__":
    main_window = tk.Tk()
    Settings(main_window)
    main_window.mainloop()
