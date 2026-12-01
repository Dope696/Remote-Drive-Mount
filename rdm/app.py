"""Tkinter GUI for Remote Drive Mounter."""

import logging
import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Dict, List, Optional

from .config import ConfigManager
from .models import PROTOCOL_FTP, PROTOCOL_SFTP, Profile
from .mount import (
    MountInfo,
    available_drive_letters,
    check_winfsp,
    find_rclone,
    generate_config,
    get_winfsp_installer_path,
    install_winfsp,
    start_mount_and_check,
    test_connection,
)

logger = logging.getLogger(__name__)

_PROTOCOL_DEFAULT_PORTS = {PROTOCOL_SFTP: "22", PROTOCOL_FTP: "21"}


class ProfileDialog(tk.Toplevel):
    """Modal dialog for creating or editing a connection profile."""

    def __init__(self, parent, profile: Optional[Profile] = None, rclone_path: Optional[str] = None):
        super().__init__(parent)
        self.parent_widget = parent
        self.result: Optional[Profile] = None
        self.rclone_path = rclone_path
        self.profile = profile if profile else Profile()

        self.title("Connection Profile")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self._build_ui()
        self._load_values()
        self.protocol_var.trace_add("write", self._on_protocol_change)
        self._on_protocol_change()

        self._center_on_parent()
        self.wait_window()

    def _build_ui(self):
        main = ttk.Frame(self, padding=16)
        main.grid(row=0, column=0, sticky="nsew")

        row = 0

        ttk.Label(main, text="Profile Name:").grid(row=row, column=0, sticky="e", pady=4)
        self.name_var = tk.StringVar()
        ttk.Entry(main, textvariable=self.name_var, width=32).grid(row=row, column=1, pady=4, padx=4)
        row += 1

        ttk.Label(main, text="Protocol:").grid(row=row, column=0, sticky="e", pady=4)
        self.protocol_var = tk.StringVar()
        ttk.Combobox(
            main,
            textvariable=self.protocol_var,
            values=[PROTOCOL_SFTP, PROTOCOL_FTP],
            state="readonly",
            width=29,
        ).grid(row=row, column=1, pady=4, padx=4)
        row += 1

        ttk.Label(main, text="Host:").grid(row=row, column=0, sticky="e", pady=4)
        self.host_var = tk.StringVar()
        ttk.Entry(main, textvariable=self.host_var, width=32).grid(row=row, column=1, pady=4, padx=4)
        row += 1

        ttk.Label(main, text="Port:").grid(row=row, column=0, sticky="e", pady=4)
        self.port_var = tk.StringVar()
        ttk.Entry(main, textvariable=self.port_var, width=32).grid(row=row, column=1, pady=4, padx=4)
        row += 1

        ttk.Label(main, text="Username:").grid(row=row, column=0, sticky="e", pady=4)
        self.user_var = tk.StringVar()
        ttk.Entry(main, textvariable=self.user_var, width=32).grid(row=row, column=1, pady=4, padx=4)
        row += 1

        ttk.Label(main, text="Password:").grid(row=row, column=0, sticky="e", pady=4)
        self.pass_var = tk.StringVar()
        ttk.Entry(main, textvariable=self.pass_var, width=32, show="*").grid(
            row=row, column=1, pady=4, padx=4
        )
        row += 1

        self.key_frame = ttk.Frame(main)
        ttk.Label(self.key_frame, text="SSH Key File:").grid(row=0, column=0, sticky="e", pady=4)
        self.key_var = tk.StringVar()
        ttk.Entry(self.key_frame, textvariable=self.key_var, width=24).grid(
            row=0, column=1, pady=4, padx=4
        )
        ttk.Button(self.key_frame, text="Browse...", command=self._browse_key).grid(
            row=0, column=2, pady=4
        )
        self.key_frame.grid(row=row, column=0, columnspan=2, sticky="w")
        row += 1

        ttk.Label(main, text="Remote Path:").grid(row=row, column=0, sticky="e", pady=4)
        self.remote_path_var = tk.StringVar()
        ttk.Entry(main, textvariable=self.remote_path_var, width=32).grid(
            row=row, column=1, pady=4, padx=4
        )
        row += 1

        ttk.Label(main, text="Drive Letter:").grid(row=row, column=0, sticky="e", pady=4)
        self.drive_var = tk.StringVar()
        letters = available_drive_letters()
        if not letters:
            letters = list("ZYXWVUTSRQPONMLKJIHGFEDCBA")
        ttk.Combobox(
            main, textvariable=self.drive_var, values=letters, state="readonly", width=29
        ).grid(row=row, column=1, pady=4, padx=4)
        row += 1

        btn_frame = ttk.Frame(main)
        btn_frame.grid(row=row, column=0, columnspan=2, pady=(12, 0))
        self.test_btn = ttk.Button(btn_frame, text="Test Connection", command=self._on_test)
        self.test_btn.grid(row=0, column=0, padx=4)
        ttk.Button(btn_frame, text="OK", command=self._on_ok).grid(row=0, column=1, padx=4)
        ttk.Button(btn_frame, text="Cancel", command=self._on_cancel).grid(row=0, column=2, padx=4)

        self.bind("<Return>", lambda e: self._on_ok())
        self.bind("<Escape>", lambda e: self._on_cancel())

    def _load_values(self):
        self.name_var.set(self.profile.name)
        self.protocol_var.set(self.profile.protocol)
        self.host_var.set(self.profile.host)
        self.port_var.set(str(self.profile.port) if self.profile.port else "")
        self.user_var.set(self.profile.username)
        self.pass_var.set(self.profile.password)
        self.key_var.set(self.profile.key_file)
        self.remote_path_var.set(self.profile.remote_path)
        self.drive_var.set(self.profile.drive_letter or "Z")

    def _on_protocol_change(self, *args):
        proto = self.protocol_var.get()
        if proto == PROTOCOL_SFTP:
            self.key_frame.grid()
        else:
            self.key_frame.grid_remove()

        current_port = self.port_var.get().strip()
        new_default = _PROTOCOL_DEFAULT_PORTS.get(proto, "")
        if not current_port or current_port in ("22", "21"):
            self.port_var.set(new_default)

    def _browse_key(self):
        path = filedialog.askopenfilename(title="Select SSH Key File")
        if path:
            self.key_var.set(path)

    def _on_test(self):
        if not self.rclone_path:
            messagebox.showerror("Error", "rclone not found.", parent=self)
            return
        profile = self._build_profile()
        if profile is None:
            return

        self.test_btn.config(state="disabled", text="Testing...")

        def run_test():
            config_path, section = generate_config(profile, self.rclone_path)
            try:
                success, message = test_connection(
                    self.rclone_path, config_path, section, profile.remote_path
                )
            finally:
                try:
                    os.unlink(config_path)
                except OSError:
                    pass
            self.after(0, self._on_test_done, success, message)

        threading.Thread(target=run_test, daemon=True).start()

    def _on_test_done(self, success, message):
        self.test_btn.config(state="normal", text="Test Connection")
        if success:
            messagebox.showinfo("Success", message, parent=self)
        else:
            messagebox.showerror("Connection Failed", message, parent=self)

    def _build_profile(self) -> Optional[Profile]:
        name = self.name_var.get().strip()
        if not name:
            messagebox.showerror("Validation", "Profile name is required.", parent=self)
            return None

        host = self.host_var.get().strip()
        if not host:
            messagebox.showerror("Validation", "Host is required.", parent=self)
            return None

        port_str = self.port_var.get().strip()
        port = 0
        if port_str:
            try:
                port = int(port_str)
            except ValueError:
                messagebox.showerror("Validation", "Port must be a number.", parent=self)
                return None

        return Profile(
            name=name,
            protocol=self.protocol_var.get(),
            host=host,
            port=port,
            username=self.user_var.get().strip(),
            password=self.pass_var.get(),
            key_file=self.key_var.get().strip(),
            remote_path=self.remote_path_var.get().strip(),
            drive_letter=self.drive_var.get().strip() or "Z",
        )

    def _on_ok(self):
        profile = self._build_profile()
        if profile:
            self.result = profile
            self.destroy()

    def _on_cancel(self):
        self.result = None
        self.destroy()

    def _center_on_parent(self):
        self.update_idletasks()
        w = self.winfo_width()
        h = self.winfo_height()
        px = self.parent_widget.winfo_rootx()
        py = self.parent_widget.winfo_rooty()
        pw = self.parent_widget.winfo_width()
        ph = self.parent_widget.winfo_height()
        x = px + (pw - w) // 2
        y = py + (ph - h) // 2
        self.geometry(f"+{x}+{y}")


class Application:
    """Main application window."""

    def __init__(self):
        self.config_mgr = ConfigManager()
        self.profiles: List[Profile] = self.config_mgr.load_profiles()
        self.mounts: Dict[str, MountInfo] = {}
        self.rclone_path = find_rclone()

    def run(self):
        self.root = tk.Tk()
        self.root.title("Remote Drive Mounter")
        self.root.geometry("620x420")
        self.root.minsize(520, 320)

        self._build_menubar()
        self._build_toolbar()
        self._build_treeview()
        self._build_statusbar()

        self._refresh_list()
        self._check_dependencies()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._schedule_status_check()

        self.root.mainloop()

    def _build_menubar(self):
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="New Profile", command=self._on_new, accelerator="Ctrl+N")
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._on_close)
        menubar.add_cascade(label="File", menu=file_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Check Dependencies", command=self._check_dependencies)
        help_menu.add_separator()
        help_menu.add_command(label="About", command=self._on_about)
        menubar.add_cascade(label="Help", menu=help_menu)

        self.root.config(menu=menubar)
        self.root.bind("<Control-n>", lambda e: self._on_new())

    def _build_toolbar(self):
        toolbar = ttk.Frame(self.root, padding=(4, 4, 4, 0))
        toolbar.grid(row=0, column=0, sticky="ew", padx=4)

        ttk.Button(toolbar, text="+  New", command=self._on_new).grid(row=0, column=0, padx=2)
        ttk.Button(toolbar, text="Edit", command=self._on_edit).grid(row=0, column=1, padx=2)
        ttk.Button(toolbar, text="Delete", command=self._on_delete).grid(row=0, column=2, padx=2)
        ttk.Separator(toolbar, orient="vertical").grid(row=0, column=3, padx=8, sticky="ns")
        ttk.Button(toolbar, text="Mount", command=self._on_mount).grid(row=0, column=4, padx=2)
        ttk.Button(toolbar, text="Unmount", command=self._on_unmount).grid(row=0, column=5, padx=2)
        ttk.Separator(toolbar, orient="vertical").grid(row=0, column=6, padx=8, sticky="ns")
        ttk.Button(toolbar, text="Open Drive", command=self._on_open_drive).grid(
            row=0, column=7, padx=2
        )

    def _build_treeview(self):
        container = ttk.Frame(self.root)
        container.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        self.root.grid_rowconfigure(1, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

        columns = ("name", "protocol", "host", "drive", "status")
        self.tree = ttk.Treeview(
            container, columns=columns, show="headings", selectmode="browse"
        )

        self.tree.heading("name", text="Name")
        self.tree.heading("protocol", text="Protocol")
        self.tree.heading("host", text="Host")
        self.tree.heading("drive", text="Drive")
        self.tree.heading("status", text="Status")

        self.tree.column("name", width=130)
        self.tree.column("protocol", width=70)
        self.tree.column("host", width=190)
        self.tree.column("drive", width=60)
        self.tree.column("status", width=80)

        vsb = ttk.Scrollbar(container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)

        self.tree.bind("<Double-1>", lambda e: self._on_mount())

    def _build_statusbar(self):
        self.status_var = tk.StringVar(value="Ready")
        bar = ttk.Frame(self.root, relief="sunken", padding=2)
        bar.grid(row=2, column=0, sticky="ew")
        ttk.Label(bar, textvariable=self.status_var).grid(row=0, column=0, sticky="w")

    def _check_dependencies(self):
        messages = []
        if not self.rclone_path:
            messages.append("rclone not found - install from https://rclone.org/install/")

        if not check_winfsp():
            installer = get_winfsp_installer_path()
            if installer:
                if messagebox.askyesno(
                    "WinFsp Required",
                    "WinFsp is not installed but a bundled installer is available.\n\n"
                    "Install WinFsp now? (requires admin privileges)",
                    parent=self.root,
                ):
                    success, msg = install_winfsp(installer)
                    if success:
                        self.status_var.set(msg)
                        messagebox.showinfo(
                            "WinFsp",
                            msg + "\n\nPlease restart Remote Drive Mounter after installation completes.",
                            parent=self.root,
                        )
                    else:
                        messagebox.showerror("Install Failed", msg, parent=self.root)
            else:
                messages.append("WinFsp not found - install from https://winfsp.dev/install/")

        if messages:
            msg = "\n\n".join(messages) + "\n\nMounting will not work without these."
            messagebox.showwarning("Missing Dependencies", msg, parent=self.root)
            self.status_var.set("Missing dependencies - see Help")
        else:
            self.status_var.set(f"rclone: {self.rclone_path}")

    def _refresh_list(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        for p in self.profiles:
            is_mounted = p.name in self.mounts and self.mounts[p.name].is_alive()
            status = "Mounted" if is_mounted else "--"
            drive = f"{p.drive_letter}:"
            self.tree.insert(
                "",
                "end",
                iid=p.name,
                values=(p.name, p.protocol.upper(), p.host, drive, status),
            )

    def _get_selected_profile(self) -> Optional[Profile]:
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Info", "Please select a profile.", parent=self.root)
            return None
        name = selection[0]
        for p in self.profiles:
            if p.name == name:
                return p
        return None

    def _on_new(self):
        dialog = ProfileDialog(self.root, profile=None, rclone_path=self.rclone_path)
        if dialog.result:
            if any(p.name == dialog.result.name for p in self.profiles):
                messagebox.showerror(
                    "Error",
                    f"A profile named '{dialog.result.name}' already exists.",
                    parent=self.root,
                )
                return
            self.profiles.append(dialog.result)
            self.config_mgr.save_profiles(self.profiles)
            self._refresh_list()

    def _on_edit(self):
        profile = self._get_selected_profile()
        if not profile:
            return

        if profile.name in self.mounts and self.mounts[profile.name].is_alive():
            messagebox.showwarning(
                "Warning", "Please unmount this profile before editing.", parent=self.root
            )
            return

        dialog = ProfileDialog(self.root, profile=profile, rclone_path=self.rclone_path)
        if dialog.result:
            for i, p in enumerate(self.profiles):
                if p.name == profile.name:
                    self.profiles[i] = dialog.result
                    break
            self.config_mgr.save_profiles(self.profiles)
            self._refresh_list()

    def _on_delete(self):
        profile = self._get_selected_profile()
        if not profile:
            return

        if profile.name in self.mounts and self.mounts[profile.name].is_alive():
            messagebox.showwarning(
                "Warning", "Please unmount this profile before deleting.", parent=self.root
            )
            return

        if messagebox.askyesno(
            "Confirm", f"Delete profile '{profile.name}'?", parent=self.root
        ):
            self.profiles = [p for p in self.profiles if p.name != profile.name]
            self.config_mgr.save_profiles(self.profiles)
            self._refresh_list()

    def _on_mount(self):
        profile = self._get_selected_profile()
        if not profile:
            return

        if profile.name in self.mounts and self.mounts[profile.name].is_alive():
            messagebox.showinfo(
                "Info", f"'{profile.name}' is already mounted.", parent=self.root
            )
            return

        if not self.rclone_path:
            messagebox.showerror(
                "Error", "rclone not found. Please install rclone.", parent=self.root
            )
            return

        self.status_var.set(f"Mounting {profile.name}...")

        def do_mount():
            try:
                config_path, section = generate_config(profile, self.rclone_path)
                mount_info, error = start_mount_and_check(
                    self.rclone_path, config_path, section, profile
                )
                if mount_info:
                    self.mounts[profile.name] = mount_info
                    self.root.after(0, self._on_mount_success, profile.name)
                else:
                    self.root.after(0, self._on_mount_failed, profile.name, error)
            except Exception as e:
                self.root.after(0, self._on_mount_failed, profile.name, str(e))

        threading.Thread(target=do_mount, daemon=True).start()

    def _on_mount_success(self, name):
        self.status_var.set(f"Mounted {name} successfully")
        self._refresh_list()

    def _on_mount_failed(self, name, error):
        self.status_var.set(f"Failed to mount {name}")
        messagebox.showerror(
            "Mount Failed", f"Failed to mount '{name}':\n\n{error}", parent=self.root
        )
        self._refresh_list()

    def _on_unmount(self):
        profile = self._get_selected_profile()
        if not profile:
            return

        if profile.name not in self.mounts or not self.mounts[profile.name].is_alive():
            messagebox.showinfo(
                "Info", f"'{profile.name}' is not mounted.", parent=self.root
            )
            return

        self.status_var.set(f"Unmounting {profile.name}...")

        def do_unmount():
            mount_info = self.mounts.pop(profile.name, None)
            if mount_info:
                mount_info.terminate()
            self.root.after(0, self._on_unmount_done, profile.name)

        threading.Thread(target=do_unmount, daemon=True).start()

    def _on_unmount_done(self, name):
        self.status_var.set(f"Unmounted {name}")
        self._refresh_list()

    def _on_open_drive(self):
        profile = self._get_selected_profile()
        if not profile:
            return

        if profile.name not in self.mounts or not self.mounts[profile.name].is_alive():
            messagebox.showinfo("Info", "Drive is not mounted.", parent=self.root)
            return

        drive = f"{profile.drive_letter}:\\"
        try:
            os.startfile(drive)
        except OSError as e:
            messagebox.showerror(
                "Error", f"Could not open drive:\n{e}", parent=self.root
            )

    def _schedule_status_check(self):
        self._check_mounts()
        self.root.after(5000, self._schedule_status_check)

    def _check_mounts(self):
        changed = False
        for name, mount_info in list(self.mounts.items()):
            if not mount_info.is_alive():
                mount_info.terminate()
                self.mounts.pop(name, None)
                changed = True
                logger.info("Mount '%s' disconnected unexpectedly", name)
                self.status_var.set(f"{name} disconnected")

        if changed:
            self._refresh_list()

    def _on_about(self):
        messagebox.showinfo(
            "About",
            "Remote Drive Mounter v1.0.0\n\n"
            "Mount SFTP/FTP connections as Windows drives.\n\n"
            "Powered by rclone (https://rclone.org)\n"
            "and WinFsp (https://winfsp.dev)",
            parent=self.root,
        )

    def _on_close(self):
        active = [n for n, m in self.mounts.items() if m.is_alive()]
        if active:
            if messagebox.askyesno(
                "Confirm Exit",
                f"{len(active)} mount(s) are active.\nUnmount all and exit?",
                parent=self.root,
            ):
                for mount_info in list(self.mounts.values()):
                    mount_info.terminate()
                self.mounts.clear()
            else:
                return

        self.root.destroy()
