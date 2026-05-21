#!/usr/bin/env python3
"""
Folder Locker - Lock and protect folders with passwords
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import os
import json
import hashlib
import base64
import ctypes
import sys
import subprocess
import uuid
import datetime
from pathlib import Path
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


APP_NAME = "Folder Locker"
APP_EXE = "FolderLocker.exe"
APP_DIR = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), 'FolderLocker')
DB_FILE = os.path.join(APP_DIR, 'locker_data.enc')
os.makedirs(APP_DIR, exist_ok=True)


# ─── Crypto ──────────────────────────────────────────────────────────────────

def derive_key(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=480000)
    return base64.urlsafe_b64encode(kdf.derive(password.encode()))


def encrypt_data(password: str, salt: bytes, data: dict) -> bytes:
    key = derive_key(password, salt)
    f = Fernet(key)
    return f.encrypt(json.dumps(data).encode())


def decrypt_data(password: str, salt: bytes, enc_data: bytes) -> dict:
    key = derive_key(password, salt)
    f = Fernet(key)
    return json.loads(f.decrypt(enc_data).decode())


def hash_str(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


# ─── Admin Check ─────────────────────────────────────────────────────────────

def is_admin() -> bool:
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except:
        return False


def run_as_admin():
    try:
        script = os.path.abspath(sys.argv[0])
        if script.endswith('.py'):
            ctypes.windll.shell32.ShellExecuteW(
                None, "runas", sys.executable, f'"{script}"', None, 1)
        else:
            ctypes.windll.shell32.ShellExecuteW(
                None, "runas", script, None, None, 1)
        sys.exit(0)
    except:
        pass


# ─── File Ops ────────────────────────────────────────────────────────────────

def set_hidden_attributes(path: str, hide: bool) -> bool:
    try:
        attrs = ctypes.windll.kernel32.GetFileAttributesW(path)
        if attrs == -1:
            return False
        if hide:
            new_attrs = attrs | 0x02 | 0x04
        else:
            new_attrs = attrs & ~(0x02 | 0x04)
        return ctypes.windll.kernel32.SetFileAttributesW(path, new_attrs) != 0
    except:
        return False


def deny_folder_access(path: str) -> bool:
    try:
        username = os.environ['USERNAME']
        r = subprocess.run(
            ['icacls', path, '/deny', f'{username}:(OI)(CI)F'],
            capture_output=True, text=True, check=False)
        return r.returncode == 0
    except:
        return False


def restore_folder_access(path: str) -> bool:
    try:
        username = os.environ['USERNAME']
        subprocess.run(['icacls', path, '/remove:d', username],
                       capture_output=True, check=False)
        r = subprocess.run(
            ['icacls', path, '/grant', f'{username}:(OI)(CI)F'],
            capture_output=True, check=False)
        return r.returncode == 0
    except:
        return False


# ─── Desktop Shortcut ────────────────────────────────────────────────────────

def get_desktop_path() -> str:
    try:
        buf = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf) == 0:
            return buf.value
    except:
        pass
    return os.path.join(os.environ['USERPROFILE'], 'Desktop')


def create_desktop_shortcut() -> bool:
    try:
        desktop = get_desktop_path()
        if getattr(sys, 'frozen', False):
            exe_path = sys.executable
        else:
            exe_path = os.path.abspath(sys.argv[0])
        shortcut = os.path.join(desktop, f'{APP_NAME}.lnk')

        ps = (
            '$ws = New-Object -ComObject WScript.Shell; '
            f'$sc = $ws.CreateShortcut(\"{shortcut}\"); '
            f'$sc.TargetPath = \"{exe_path}\"; '
            f'$sc.WorkingDirectory = \"{os.path.dirname(exe_path)}\"; '
            f'$sc.Description = \"{APP_NAME} - Lock folders with passwords\"; '
            '$sc.Save()'
        )
        r = subprocess.run(['powershell', '-Command', ps],
                          capture_output=True, text=True, check=False)
        if r.returncode != 0:
            return False
        return os.path.exists(shortcut)
    except:
        return False


# ─── DB ──────────────────────────────────────────────────────────────────────

def load_db(master_password: str) -> dict:
    if not os.path.exists(DB_FILE):
        return {"folders": []}
    try:
        with open(DB_FILE, 'rb') as f:
            salt = f.read(16)
            enc_data = f.read()
        return decrypt_data(master_password, salt, enc_data)
    except:
        return None


def save_db(master_password: str, data: dict) -> bool:
    try:
        salt = os.urandom(16)
        enc_data = encrypt_data(master_password, salt, data)
        with open(DB_FILE, 'wb') as f:
            f.write(salt)
            f.write(enc_data)
        return True
    except:
        return False


def db_exists() -> bool:
    return os.path.exists(DB_FILE)


# ─── App ─────────────────────────────────────────────────────────────────────

class PasswordEntry(tk.Frame):
    def __init__(self, parent, label="Password:", show_toggle=True, **kwargs):
        super().__init__(parent, **kwargs)
        self.show_password = tk.BooleanVar(value=False)

        tk.Label(self, text=label).pack(anchor="w")
        pwd_frame = tk.Frame(self)
        pwd_frame.pack(fill="x", pady=(2, 0))
        self.entry = tk.Entry(pwd_frame, show="*", font=("Segoe UI", 11))
        self.entry.pack(side="left", fill="x", expand=True, ipady=3)

        if show_toggle:
            self.toggle_btn = tk.Checkbutton(
                pwd_frame, text="Show", variable=self.show_password,
                command=self._toggle, font=("Segoe UI", 9)
            )
            self.toggle_btn.pack(side="right", padx=(5, 0))

    def _toggle(self):
        self.entry.config(show="" if self.show_password.get() else "*")

    def get(self):
        return self.entry.get()

    def clear(self):
        self.entry.delete(0, tk.END)

    def set_focus(self):
        self.entry.focus_set()


class FolderLockerApp:
    def __init__(self):
        self.master_pw = None
        self.db_data = None

        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.geometry("850x580")
        self.root.minsize(750, 480)
        self.root.resizable(True, True)

        try:
            self.root.iconbitmap(default=os.path.join(APP_DIR, "icon.ico"))
        except:
            pass

        style = ttk.Style()
        style.theme_use("vista" if "vista" in style.theme_names() else "default")

        self._center_window(self.root)

        if not db_exists():
            self._show_setup()
        else:
            self._show_login()

    def _center_window(self, win, w=None, h=None):
        win.update_idletasks()
        w = w or win.winfo_width()
        h = h or win.winfo_height()
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        win.geometry(f"{w}x{h}+{x}+{y}")

    # ─── Setup ───────────────────────────────────────────────────────────────

    def _show_setup(self):
        self._clear_window()

        frame = tk.Frame(self.root, padx=40, pady=40)
        frame.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(frame, text="Folder Locker", font=("Segoe UI", 22, "bold"),
                 fg="#2c3e50").pack()
        tk.Label(frame, text="Create Master Password", font=("Segoe UI", 12),
                 fg="#7f8c8d").pack(pady=(5, 20))

        self.setup_pw1 = PasswordEntry(frame, label="Master Password:")
        self.setup_pw1.pack(fill="x", pady=5)

        self.setup_pw2 = PasswordEntry(frame, label="Confirm Password:")
        self.setup_pw2.pack(fill="x", pady=5)

        info_lbl = tk.Label(frame, text="This password protects the app.\n"
                            "There is NO recovery option if forgotten!",
                            font=("Segoe UI", 9), fg="#e74c3c", justify="center")
        info_lbl.pack(pady=(10, 5))

        tk.Button(frame, text="Create", font=("Segoe UI", 11),
                  bg="#27ae60", fg="white", padx=30, pady=5,
                  command=self._do_setup).pack(pady=(10, 0))

        self.root.bind("<Return>", lambda e: self._do_setup())

    def _do_setup(self):
        pw1 = self.setup_pw1.get()
        pw2 = self.setup_pw2.get()

        if not pw1:
            messagebox.showerror("Error", "Master password cannot be empty.")
            return
        if len(pw1) < 4:
            messagebox.showerror("Error", "Master password must be at least 4 characters.")
            return
        if pw1 != pw2:
            messagebox.showerror("Error", "Passwords do not match.")
            return

        data = {"folders": []}
        if save_db(pw1, data):
            self.master_pw = pw1
            self.db_data = data
            self._show_main()
        else:
            messagebox.showerror("Error", "Failed to create database.")

    # ─── Login ───────────────────────────────────────────────────────────────

    def _show_login(self):
        self._clear_window()

        frame = tk.Frame(self.root, padx=40, pady=40)
        frame.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(frame, text="Folder Locker", font=("Segoe UI", 22, "bold"),
                 fg="#2c3e50").pack()
        tk.Label(frame, text="Enter Master Password", font=("Segoe UI", 12),
                 fg="#7f8c8d").pack(pady=(5, 25))

        self.login_pw = PasswordEntry(frame, label="Master Password:")
        self.login_pw.pack(fill="x", pady=5)
        self.login_pw.set_focus()

        tk.Button(frame, text="Unlock", font=("Segoe UI", 11, "bold"),
                  bg="#2980b9", fg="white", padx=40, pady=5,
                  command=self._do_login).pack(pady=(20, 0))

        self.root.bind("<Return>", lambda e: self._do_login())

    def _do_login(self):
        pw = self.login_pw.get()
        if not pw:
            messagebox.showerror("Error", "Enter your master password.")
            return

        data = load_db(pw)
        if data is None:
            messagebox.showerror("Error", "Wrong master password!")
            return

        self.master_pw = pw
        self.db_data = data
        self._show_main()

    # ─── Main Dashboard ──────────────────────────────────────────────────────

    def _show_main(self):
        self._clear_window()

        top = tk.Frame(self.root, bg="#2c3e50", height=50)
        top.pack(fill="x")
        top.pack_propagate(False)

        tk.Label(top, text="  Folder Locker", font=("Segoe UI", 14, "bold"),
                 fg="white", bg="#2c3e50", anchor="w").pack(side="left", padx=15)

        admin_tag = " [ADMIN]" if is_admin() else ""
        tk.Label(top, text=admin_tag, font=("Segoe UI", 9),
                 fg="#2ecc71" if is_admin() else "#e74c3c",
                 bg="#2c3e50").pack(side="left")

        tk.Button(top, text="Desktop Shortcut", font=("Segoe UI", 9),
                  bg="#8e44ad", fg="white", bd=0, padx=10,
                  command=self._do_create_shortcut).pack(side="right", padx=(0, 5), pady=10)

        tk.Button(top, text="Change Password", font=("Segoe UI", 9),
                  bg="#34495e", fg="white", bd=0, padx=10,
                  command=self._change_master_pw).pack(side="right", padx=(0, 5), pady=10)

        tk.Button(top, text="About", font=("Segoe UI", 9),
                  bg="#34495e", fg="white", bd=0, padx=10,
                  command=self._show_about).pack(side="right", padx=(0, 5), pady=10)

        tk.Button(top, text="Lock New Folder", font=("Segoe UI", 9, "bold"),
                  bg="#27ae60", fg="white", bd=0, padx=15,
                  command=self._lock_folder_dialog).pack(side="right", padx=(0, 5), pady=10)

        main = tk.Frame(self.root)
        main.pack(fill="both", expand=True, padx=10, pady=10)

        cols = ("#", "Folder Name", "Location", "Status", "Date Locked")
        self.tree = ttk.Treeview(main, columns=cols, show="headings",
                                 selectmode="browse")

        self.tree.heading("#", text="#")
        self.tree.heading("Folder Name", text="Folder Name")
        self.tree.heading("Location", text="Location")
        self.tree.heading("Status", text="Status")
        self.tree.heading("Date Locked", text="Date Locked")

        self.tree.column("#", width=40, anchor="center")
        self.tree.column("Folder Name", width=170)
        self.tree.column("Location", width=330)
        self.tree.column("Status", width=110, anchor="center")
        self.tree.column("Date Locked", width=130)

        scrollbar = ttk.Scrollbar(main, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.tree.bind("<Double-1>", lambda e: self._unlock_folder())

        btn_frame = tk.Frame(self.root, bg="#ecf0f1", height=50)
        btn_frame.pack(fill="x")
        btn_frame.pack_propagate(False)

        self.unlock_btn = tk.Button(btn_frame, text="Unlock Selected",
                                    font=("Segoe UI", 10), bg="#e74c3c", fg="white",
                                    padx=15, command=self._unlock_folder)
        self.unlock_btn.pack(side="left", padx=(10, 5), pady=8)

        self.toggle_hide_btn = tk.Button(btn_frame, text="Toggle Hide/Show",
                                         font=("Segoe UI", 10), bg="#f39c12", fg="white",
                                         padx=15, command=self._toggle_hide)
        self.toggle_hide_btn.pack(side="left", padx=5, pady=8)

        self.refresh_btn = tk.Button(btn_frame, text="Refresh",
                                     font=("Segoe UI", 10), bg="#95a5a6", fg="white",
                                     padx=15, command=self._refresh_list)
        self.refresh_btn.pack(side="right", padx=10, pady=8)

        status = tk.Label(self.root, text=f"Total locked folders: {len(self.db_data.get('folders', []))}",
                          font=("Segoe UI", 9), fg="#7f8c8d", anchor="w", padx=10)
        status.pack(fill="x", pady=(0, 2))

        self._refresh_list()
        self.root.after(200, self._prompt_desktop_shortcut)

    def _prompt_desktop_shortcut(self):
        desktop = get_desktop_path()
        shortcut = os.path.join(desktop, f'{APP_NAME}.lnk')
        if not os.path.exists(shortcut):
            if messagebox.askyesno("Desktop Shortcut",
                    "No desktop shortcut found for Folder Locker.\n\n"
                    "Would you like to create one now?"):
                self._do_create_shortcut()

    def _do_create_shortcut(self):
        desktop = get_desktop_path()
        if not os.path.isdir(desktop):
            messagebox.showerror("Error",
                f"Desktop folder not found:\n{desktop}\n\n"
                "Shortcut creation failed.")
            return
        if create_desktop_shortcut():
            shortcut = os.path.join(desktop, f'{APP_NAME}.lnk')
            messagebox.showinfo("Success",
                f"Desktop shortcut created:\n{shortcut}")
        else:
            messagebox.showerror("Error", "Failed to create desktop shortcut.")

    def _refresh_list(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        folders = self.db_data.get("folders", [])
        for i, f in enumerate(folders, 1):
            exists = os.path.exists(f["path"])
            status_parts = []
            if f.get("hidden"):
                status_parts.append("Hidden")
            if f.get("perm_locked"):
                status_parts.append("Locked")
            if not exists:
                status_parts.append("Missing!")

            status = " | ".join(status_parts) if status_parts else ("N/A" if not exists else "Visible")

            vals = (i, f["name"], f["path"], status, f.get("created", ""))
            self.tree.insert("", "end", iid=f["id"], values=vals)

            if not exists:
                self.tree.tag_configure("missing", foreground="red")
                self.tree.item(f["id"], tags=("missing",))

    # ─── Lock Folder Dialog ──────────────────────────────────────────────────

    def _lock_folder_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("Lock a Folder")
        win.geometry("520x480")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()
        self._center_window(win)

        tk.Label(win, text="Lock a Folder", font=("Segoe UI", 16, "bold"),
                 fg="#2c3e50").pack(pady=(20, 5))
        tk.Label(win, text="Select a folder and set a password to lock it.",
                 font=("Segoe UI", 9), fg="#7f8c8d").pack()

        main = tk.Frame(win, padx=30)
        main.pack(fill="both", expand=True, pady=10)

        # Folder selection
        tk.Label(main, text="Folder:", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        folder_frame = tk.Frame(main)
        folder_frame.pack(fill="x", pady=(2, 10))

        self.lock_path_var = tk.StringVar()
        path_entry = tk.Entry(folder_frame, textvariable=self.lock_path_var,
                              font=("Segoe UI", 10), state="readonly")
        path_entry.pack(side="left", fill="x", expand=True, ipady=3)

        tk.Button(folder_frame, text="Browse", font=("Segoe UI", 9),
                  command=lambda: self._browse_folder(self.lock_path_var)) \
            .pack(side="right", padx=(5, 0))

        # Password
        self.lock_pw1 = PasswordEntry(main, label="Folder Password:")
        self.lock_pw1.pack(fill="x", pady=5)

        self.lock_pw2 = PasswordEntry(main, label="Confirm Password:")
        self.lock_pw2.pack(fill="x", pady=5)

        # Options
        options_frame = tk.LabelFrame(main, text=" Lock Options ", font=("Segoe UI", 9, "bold"),
                                      padx=10, pady=5)
        options_frame.pack(fill="x", pady=(10, 0))

        self.lock_hide_var = tk.BooleanVar(value=True)
        tk.Checkbutton(options_frame,
                       text="Hide folder (makes it invisible in File Explorer)",
                       variable=self.lock_hide_var,
                       font=("Segoe UI", 9)).pack(anchor="w", pady=2)

        self.lock_perm_var = tk.BooleanVar(value=True)
        tk.Checkbutton(options_frame,
                       text="Deny access (clicking shows 'Access Denied' in Explorer)",
                       variable=self.lock_perm_var,
                       font=("Segoe UI", 9)).pack(anchor="w", pady=2)

        if not is_admin():
            tk.Label(options_frame,
                     text="Note: 'Deny access' requires Admin privileges.",
                     font=("Segoe UI", 8), fg="#e74c3c").pack(anchor="w", pady=(0, 2))

        # Buttons
        btn_frame = tk.Frame(win)
        btn_frame.pack(fill="x", padx=30, pady=(10, 20))

        tk.Button(btn_frame, text="Cancel", font=("Segoe UI", 10),
                  bg="#95a5a6", fg="white", padx=20,
                  command=win.destroy).pack(side="right", padx=(5, 0))

        tk.Button(btn_frame, text="Lock Folder", font=("Segoe UI", 10, "bold"),
                  bg="#27ae60", fg="white", padx=20,
                  command=lambda: self._do_lock_folder(win)) \
            .pack(side="right", padx=(0, 5))

        win.bind("<Return>", lambda e: self._do_lock_folder(win))

    def _browse_folder(self, var):
        folder = filedialog.askdirectory(title="Select a folder to lock")
        if folder:
            var.set(folder)

    def _do_lock_folder(self, win):
        path = self.lock_path_var.get().strip()
        pw1 = self.lock_pw1.get()
        pw2 = self.lock_pw2.get()
        do_hide = self.lock_hide_var.get()
        do_deny = self.lock_perm_var.get()

        if not path:
            messagebox.showerror("Error", "Please select a folder.")
            return
        if not os.path.exists(path):
            messagebox.showerror("Error", "Selected folder does not exist.")
            return
        if not os.path.isdir(path):
            messagebox.showerror("Error", "Selected path is not a folder.")
            return
        if not pw1:
            messagebox.showerror("Error", "Folder password cannot be empty.")
            return
        if len(pw1) < 3:
            messagebox.showerror("Error", "Password must be at least 3 characters.")
            return
        if pw1 != pw2:
            messagebox.showerror("Error", "Passwords do not match.")
            return

        folders = self.db_data.get("folders", [])
        for f in folders:
            if os.path.normpath(f["path"]) == os.path.normpath(path):
                messagebox.showerror("Error", "This folder is already locked!")
                return

        if do_deny and not is_admin():
            ret = messagebox.askyesno(
                "Admin Required",
                "Denying folder access requires Administrator privileges.\n\n"
                "Restart the app as Admin and try again?")
            if ret:
                run_as_admin()
            return

        folder_id = str(uuid.uuid4())
        folder_name = os.path.basename(path)

        entry = {
            "id": folder_id,
            "path": path,
            "name": folder_name,
            "password_hash": hash_str(pw1),
            "hidden": do_hide,
            "perm_locked": False,
            "created": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        }

        if do_hide:
            if not set_hidden_attributes(path, True):
                messagebox.showwarning("Warning",
                    "Could not hide folder. It may be in use or access denied.")
                entry["hidden"] = False

        if do_deny:
            if deny_folder_access(path):
                entry["perm_locked"] = True
            else:
                messagebox.showwarning("Warning",
                    "Could not deny access to folder. Try running as Admin.")

        folders.append(entry)
        self.db_data["folders"] = folders

        if save_db(self.master_pw, self.db_data):
            win.destroy()
            self._refresh_list()
            parts = []
            if do_hide: parts.append("hidden")
            if do_deny: parts.append("locked")
            status_msg = f"Folder is now {' and '.join(parts)}." if parts else "Folder locked."
            messagebox.showinfo("Success", status_msg)
        else:
            messagebox.showerror("Error", "Failed to save database. Folder may not be locked.")

    # ─── Unlock Folder ───────────────────────────────────────────────────────

    def _unlock_folder(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Info", "Please select a locked folder from the list.")
            return

        folder_id = sel[0]
        folders = self.db_data.get("folders", [])
        folder = None
        for f in folders:
            if f["id"] == folder_id:
                folder = f
                break

        if folder is None:
            messagebox.showerror("Error", "Folder not found in database.")
            return

        if not os.path.exists(folder["path"]):
            msg = (f"The folder '{folder['name']}' is missing.\n\n"
                   f"Path: {folder['path']}\n\n"
                   "It may have been moved or deleted. Remove it from the list?")
            if messagebox.askyesno("Folder Missing", msg):
                folders = [f for f in folders if f["id"] != folder_id]
                self.db_data["folders"] = folders
                save_db(self.master_pw, self.db_data)
                self._refresh_list()
            return

        pw = simpledialog.askstring("Unlock Folder",
            f"Enter password for:\n{folder['name']}",
            show="*", parent=self.root)

        if pw is None:
            return

        if hash_str(pw) != folder["password_hash"]:
            messagebox.showerror("Error", "Wrong password!")
            return

        if folder.get("perm_locked"):
            if not is_admin():
                ret = messagebox.askyesno(
                    "Admin Required",
                    "Restoring folder access requires Administrator privileges.\n\n"
                    "Restart the app as Admin and try again?")
                if ret:
                    run_as_admin()
                return
            if restore_folder_access(folder["path"]):
                folder["perm_locked"] = False
            else:
                messagebox.showwarning("Warning", "Could not restore folder permissions.")

        if folder.get("hidden"):
            set_hidden_attributes(folder["path"], False)

        folders = [f for f in folders if f["id"] != folder_id]
        self.db_data["folders"] = folders

        if save_db(self.master_pw, self.db_data):
            self._refresh_list()
            messagebox.showinfo("Success",
                f"Folder '{folder['name']}' has been unlocked.")
        else:
            messagebox.showerror("Error", "Failed to update database.")

    # ─── Toggle Hide/Show ────────────────────────────────────────────────────

    def _toggle_hide(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Info", "Please select a locked folder from the list.")
            return

        folder_id = sel[0]
        folders = self.db_data.get("folders", [])
        folder = None
        for f in folders:
            if f["id"] == folder_id:
                folder = f
                break

        if folder is None:
            return

        path = folder["path"]
        if not os.path.exists(path):
            messagebox.showerror("Error", "Folder not found on disk.")
            return

        was_perm_locked = folder.get("perm_locked", False)

        if was_perm_locked:
            if not is_admin():
                messagebox.showerror("Error",
                    "Cannot toggle: folder has 'Deny access' enabled.\n"
                    "Restart the app as Admin to modify this folder.")
                return
            if not restore_folder_access(path):
                messagebox.showerror("Error", "Failed to temporarily restore folder access.")
                return

        currently_hidden = folder.get("hidden", False)
        new_state = not currently_hidden

        if set_hidden_attributes(path, new_state):
            folder["hidden"] = new_state

            if was_perm_locked:
                deny_folder_access(path)

            if save_db(self.master_pw, self.db_data):
                self._refresh_list()
                status = "hidden" if new_state else "visible"
                messagebox.showinfo("Success", f"Folder is now {status}.")
            else:
                messagebox.showerror("Error", "Failed to save database.")
        else:
            if was_perm_locked:
                deny_folder_access(path)
            messagebox.showerror("Error", "Failed to change folder attributes.")

    # ─── Change Master Password ──────────────────────────────────────────────

    def _change_master_pw(self):
        win = tk.Toplevel(self.root)
        win.title("Change Master Password")
        win.geometry("400x350")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()
        self._center_window(win)

        tk.Label(win, text="Change Master Password", font=("Segoe UI", 14, "bold"),
                 fg="#2c3e50").pack(pady=(20, 15))

        frame = tk.Frame(win, padx=30)
        frame.pack(fill="both", expand=True)

        old_pw = PasswordEntry(frame, label="Current Password:")
        old_pw.pack(fill="x", pady=5)

        new_pw1 = PasswordEntry(frame, label="New Password:")
        new_pw1.pack(fill="x", pady=5)

        new_pw2 = PasswordEntry(frame, label="Confirm New Password:")
        new_pw2.pack(fill="x", pady=5)

        btn_frame = tk.Frame(win)
        btn_frame.pack(fill="x", padx=30, pady=(10, 20))

        tk.Button(btn_frame, text="Cancel", font=("Segoe UI", 10),
                  bg="#95a5a6", fg="white", padx=20,
                  command=win.destroy).pack(side="right", padx=(5, 0))

        tk.Button(btn_frame, text="Change", font=("Segoe UI", 10, "bold"),
                  bg="#2980b9", fg="white", padx=20,
                  command=lambda: self._do_change_pw(win, old_pw, new_pw1, new_pw2)) \
            .pack(side="right", padx=(0, 5))

    def _do_change_pw(self, win, old_pw, new_pw1, new_pw2):
        old = old_pw.get()
        new1 = new_pw1.get()
        new2 = new_pw2.get()

        if hash_str(old) != hash_str(self.master_pw):
            messagebox.showerror("Error", "Current password is wrong.")
            return
        if not new1:
            messagebox.showerror("Error", "New password cannot be empty.")
            return
        if len(new1) < 4:
            messagebox.showerror("Error", "New password must be at least 4 characters.")
            return
        if new1 != new2:
            messagebox.showerror("Error", "New passwords do not match.")
            return

        if save_db(new1, self.db_data):
            self.master_pw = new1
            win.destroy()
            messagebox.showinfo("Success", "Master password changed successfully.")
        else:
            messagebox.showerror("Error", "Failed to save with new password.")

    # ─── About ───────────────────────────────────────────────────────────────

    def _show_about(self):
        messagebox.showinfo("About Folder Locker",
            "Folder Locker v1.1\n\n"
            "Lock and protect folders with passwords.\n"
            "Locked folders are hidden and access is denied\n"
            "until unlocked from within this app.\n\n"
            "Built with Python & Cryptography\n"
            f"Admin mode: {'Active' if is_admin() else 'Not active'}")

    # ─── Util ────────────────────────────────────────────────────────────────

    def _clear_window(self):
        for w in self.root.winfo_children():
            w.destroy()
        self.root.unbind("<Return>")

    def run(self):
        self.root.mainloop()


# ─── Entry ───────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = FolderLockerApp()
    app.run()
