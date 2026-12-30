import os
import sys
import queue
from pathlib import Path
import time
import ctypes
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from typing import Optional, List, Dict, Any

from core.config import load_config, save_config
from core.redeemer import RedeemBot
from core.vision import VisionScanner
from core.controller import InputController
from core.api_client import fetch_codes
from core.app_update import VERSION, latest_release, stage_release, launch_installer
from core.history import (
    load_history,
    mark_as_redeemed,
    unmark_as_redeemed,
    mark_multiple_as_redeemed,
    unmark_multiple_as_redeemed,
    is_redeemed,
    get_redeemed_codes,
    clear_history
)
from ui.preview_window import PreviewWindow


class MainWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Game Auto Code Redeemer - Quét Màn Hình & Tự Động Nhập Giftcode")
        self.geometry("980x840")
        self.minsize(880, 720)
        self.configure(bg="#18181b")

        self.config_data = load_config()
        self.scanner = VisionScanner()
        self.controller = InputController()
        self.bot = RedeemBot(
            config=self.config_data,
            on_log=self.append_log,
            on_progress=self.update_progress,
            on_complete=self.on_batch_complete
        )

        icon_path = os.path.join(self.scanner.assets_dir, "icon.ico")
        if os.path.exists(icon_path):
            try:
                self.iconbitmap(icon_path)
            except Exception:
                pass

        self.api_data: Dict[str, Any] = {"active": [], "expired": [], "updatedAt": ""}
        self.code_row_items: Dict[str, str] = {}
        self._hotkey_listener = None

        self._setup_styles()
        self._create_layout()
        self._start_global_hotkeys()

        self.after(300, self.action_fetch_api_codes)
        self.update_busy = False
        self.update_installing = False
        if getattr(sys, "frozen", False):
            self.after(1600, lambda: self.check_app_update(False))

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _setup_styles(self):
        self.style = ttk.Style(self)
        self.style.theme_use("clam")

        self.style.configure(".", background="#18181b", foreground="#f4f4f5")
        self.style.configure("TNotebook", background="#18181b", borderwidth=0)
        self.style.configure(
            "TNotebook.Tab",
            background="#27272a",
            foreground="#a1a1aa",
            padding=[16, 8],
            font=("Segoe UI", 10, "bold")
        )
        self.style.map(
            "TNotebook.Tab",
            background=[("selected", "#3b82f6")],
            foreground=[("selected", "#ffffff")]
        )

        self.style.configure(
            "Horizontal.TProgressbar",
            background="#10b981",
            troughcolor="#27272a",
            thickness=14
        )

        self.style.configure(
            "Treeview",
            background="#18181b",
            foreground="#e4e4e7",
            fieldbackground="#18181b",
            rowheight=26,
            font=("Segoe UI", 9)
        )
        self.style.configure(
            "Treeview.Heading",
            background="#27272a",
            foreground="#38bdf8",
            font=("Segoe UI", 9, "bold"),
            relief="flat"
        )
        self.style.map(
            "Treeview",
            background=[("selected", "#2563eb")],
            foreground=[("selected", "#ffffff")]
        )

    def _create_layout(self):
        header = tk.Frame(self, bg="#27272a", padx=16, pady=10)
        header.pack(fill="x", side="top")

        title_lbl = tk.Label(
            header,
            text="🎮 AUTO CODE REDEEMER",
            font=("Segoe UI", 14, "bold"),
            fg="#60a5fa",
            bg="#27272a"
        )
        title_lbl.pack(side="left")

        sub_lbl = tk.Label(
            header,
            text="—  Quét màn hình & Tự động nhập Giftcode (DirectInput)",
            font=("Segoe UI", 10),
            fg="#94a3b8",
            bg="#27272a"
        )
        sub_lbl.pack(side="left", padx=8)

        is_admin = ctypes.windll.shell32.IsUserAnAdmin() != 0
        admin_text = "🛡️ ADMIN: BẬT" if is_admin else "⚠️ CHƯA CÓ QUYỀN ADMIN"
        admin_color = "#10b981" if is_admin else "#f59e0b"

        self.lbl_admin = tk.Label(
            header,
            text=admin_text,
            font=("Segoe UI", 9, "bold"),
            fg=admin_color,
            bg="#27272a",
            padx=6
        )
        self.lbl_admin.pack(side="right", padx=6)

        self.status_badge = tk.Label(
            header,
            text="● SẴN SÀNG",
            font=("Segoe UI", 10, "bold"),
            fg="#10b981",
            bg="#18181b",
            padx=10,
            pady=3,
            relief="flat"
        )
        self.status_badge.pack(side="right")

        banner = tk.Frame(self, bg="#0f172a", padx=14, pady=5)
        banner.pack(fill="x", side="top")

        hotkey_text = (
            "Phím tắt toàn cục:  [F8] Nhập các code đã chọn  |  "
            "[F9] Nhập 1 code  |  [F7] Quét thử màn hình  |  [F10] Dừng khẩn cấp"
        )
        banner_lbl = tk.Label(
            banner,
            text=hotkey_text,
            font=("Segoe UI", 9, "bold"),
            fg="#38bdf8",
            bg="#0f172a"
        )
        banner_lbl.pack(side="left")
        self.update_button = ttk.Button(banner, text=f"v{VERSION} · Kiểm tra cập nhật",
                                        command=lambda: self.check_app_update(True))
        self.update_button.pack(side="right")

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=14, pady=(8, 2))

        self.tab_api = tk.Frame(self.notebook, bg="#18181b")
        self.tab_manual = tk.Frame(self.notebook, bg="#18181b")
        self.tab_settings = tk.Frame(self.notebook, bg="#18181b")

        self.notebook.add(self.tab_api, text="  🌐 Lấy Code Từ Server (WWM API)  ")
        self.notebook.add(self.tab_manual, text="  ⚡ Nhập Code Thủ Công  ")
        self.notebook.add(self.tab_settings, text="  ⚙️ Cài Đặt & Tọa Độ  ")

        self._build_api_tab()
        self._build_manual_tab()
        self._build_settings_tab()

        self._build_log_area()

    def _build_api_tab(self):
        container = tk.Frame(self.tab_api, bg="#18181b", padx=10, pady=8)
        container.pack(fill="both", expand=True)

        top_bar = tk.Frame(container, bg="#27272a", padx=10, pady=8)
        top_bar.pack(fill="x", pady=(0, 6))

        self.btn_fetch = tk.Button(
            top_bar,
            text="🔄 Tải Lại Code Từ Server",
            font=("Segoe UI", 9, "bold"),
            bg="#3b82f6",
            fg="#ffffff",
            relief="flat",
            padx=12,
            pady=4,
            cursor="hand2",
            command=self.action_fetch_api_codes
        )
        self.btn_fetch.pack(side="left", padx=(0, 10))

        self.lbl_api_info = tk.Label(
            top_bar,
            text="Đang kết nối API...",
            font=("Segoe UI", 9),
            fg="#cbd5e1",
            bg="#27272a"
        )
        self.lbl_api_info.pack(side="left")

        search_frame = tk.Frame(top_bar, bg="#27272a")
        search_frame.pack(side="right")

        tk.Label(
            search_frame,
            text="🔍 Tìm kiếm:",
            font=("Segoe UI", 9),
            fg="#94a3b8",
            bg="#27272a"
        ).pack(side="left", padx=4)

        self.entry_search = tk.Entry(
            search_frame,
            font=("Consolas", 10),
            bg="#18181b",
            fg="#ffffff",
            insertbackground="#ffffff",
            width=16,
            relief="solid",
            bd=1
        )
        self.entry_search.pack(side="left")
        self.entry_search.bind("<KeyRelease>", lambda e: self._filter_tree())

        sel_bar = tk.Frame(container, bg="#18181b", pady=4)
        sel_bar.pack(fill="x")

        btn_sel_all = tk.Button(
            sel_bar,
            text="☑ Chọn Tất Cả",
            font=("Segoe UI", 8, "bold"),
            bg="#3f3f46",
            fg="#ffffff",
            relief="flat",
            padx=8,
            pady=2,
            command=self._select_all_codes
        )
        btn_sel_all.pack(side="left", padx=2)

        btn_desel_all = tk.Button(
            sel_bar,
            text="☐ Bỏ Chọn Hết",
            font=("Segoe UI", 8),
            bg="#3f3f46",
            fg="#ffffff",
            relief="flat",
            padx=8,
            pady=2,
            command=self._deselect_all_codes
        )
        btn_desel_all.pack(side="left", padx=2)

        btn_sel_10 = tk.Button(
            sel_bar,
            text="🎯 Chọn Top 10 Mới",
            font=("Segoe UI", 8),
            bg="#3f3f46",
            fg="#ffffff",
            relief="flat",
            padx=8,
            pady=2,
            command=lambda: self._select_top_n(10)
        )
        btn_sel_10.pack(side="left", padx=2)

        btn_sel_20 = tk.Button(
            sel_bar,
            text="🎯 Chọn Top 20 Mới",
            font=("Segoe UI", 8),
            bg="#3f3f46",
            fg="#ffffff",
            relief="flat",
            padx=8,
            pady=2,
            command=lambda: self._select_top_n(20)
        )
        btn_sel_20.pack(side="left", padx=2)

        btn_sel_unredeemed = tk.Button(
            sel_bar,
            text="🎯 Chỉ Chọn Code Chưa Nhập",
            font=("Segoe UI", 8, "bold"),
            bg="#059669",
            fg="#ffffff",
            relief="flat",
            padx=8,
            pady=2,
            command=self._select_unredeemed_codes
        )
        btn_sel_unredeemed.pack(side="left", padx=2)

        self.var_hide_redeemed = tk.BooleanVar(value=False)
        chk_hide_redeemed = tk.Checkbutton(
            sel_bar,
            text="Ẩn code đã nhập",
            variable=self.var_hide_redeemed,
            font=("Segoe UI", 8),
            fg="#34d399",
            bg="#18181b",
            selectcolor="#27272a",
            activebackground="#18181b",
            activeforeground="#34d399",
            command=self._filter_tree
        )
        chk_hide_redeemed.pack(side="left", padx=6)

        self.var_show_expired = tk.BooleanVar(value=False)
        chk_expired = tk.Checkbutton(
            sel_bar,
            text="Hiện cả code đã hết hạn (Expired)",
            variable=self.var_show_expired,
            font=("Segoe UI", 8),
            fg="#a1a1aa",
            bg="#18181b",
            selectcolor="#27272a",
            activebackground="#18181b",
            activeforeground="#a1a1aa",
            command=self._filter_tree
        )
        chk_expired.pack(side="left", padx=10)

        self.lbl_selected_summary = tk.Label(
            sel_bar,
            text="Đã chọn: 0 code",
            font=("Segoe UI", 9, "bold"),
            fg="#34d399",
            bg="#18181b"
        )
        self.lbl_selected_summary.pack(side="right")

        mark_bar = tk.Frame(container, bg="#18181b", pady=3)
        mark_bar.pack(fill="x")

        btn_mark = tk.Button(
            mark_bar,
            text="🟢 Đánh Dấu ĐÃ NHẬP",
            font=("Segoe UI", 8, "bold"),
            bg="#065f46",
            fg="#a7f3d0",
            relief="flat",
            padx=10,
            pady=3,
            cursor="hand2",
            command=self._action_mark_selected
        )
        btn_mark.pack(side="left", padx=2)

        btn_unmark = tk.Button(
            mark_bar,
            text="⚪ Đổi Thành CHƯA NHẬP",
            font=("Segoe UI", 8),
            bg="#3f3f46",
            fg="#e4e4e7",
            relief="flat",
            padx=10,
            pady=3,
            cursor="hand2",
            command=self._action_unmark_selected
        )
        btn_unmark.pack(side="left", padx=2)

        lbl_hint = tk.Label(
            mark_bar,
            text="💡 Mẹo: Bôi đen 1 hoặc nhiều code rồi bấm nút, hoặc click chuột phải / nhấn phím M",
            font=("Segoe UI", 8),
            fg="#94a3b8",
            bg="#18181b"
        )
        lbl_hint.pack(side="left", padx=8)

        tree_frame = tk.Frame(container, bg="#18181b")
        tree_frame.pack(fill="both", expand=True, pady=4)

        tree_scroll_y = tk.Scrollbar(tree_frame, orient="vertical")
        tree_scroll_y.pack(side="right", fill="y")

        columns = ("check", "stt", "code", "date", "status", "redeem_status")
        self.tree = ttk.Treeview(
            tree_frame,
            columns=columns,
            show="headings",
            yscrollcommand=tree_scroll_y.set,
            selectmode="extended"
        )
        tree_scroll_y.config(command=self.tree.yview)

        self.tree.heading("check", text="[✓]", command=self._toggle_select_all)
        self.tree.heading("stt", text="#")
        self.tree.heading("code", text="Mã Giftcode")
        self.tree.heading("date", text="Ngày Cập Nhật")
        self.tree.heading("status", text="Trạng Thái Code")
        self.tree.heading("redeem_status", text="Tiến Trình Nhập")

        self.tree.column("check", width=45, anchor="center")
        self.tree.column("stt", width=45, anchor="center")
        self.tree.column("code", width=180, anchor="w")
        self.tree.column("date", width=160, anchor="center")
        self.tree.column("status", width=120, anchor="center")
        self.tree.column("redeem_status", width=170, anchor="center")

        self.tree.pack(fill="both", expand=True)

        self.tree.bind("<Button-1>", self._on_tree_click)
        self.tree.bind("<space>", self._on_tree_space)
        self.tree.bind("<Double-Button-1>", self._on_tree_double_click)
        self.tree.bind("<Button-3>", self._show_tree_context_menu)
        self.tree.bind("<Key-m>", self._on_tree_key_m)
        self.tree.bind("<Key-M>", self._on_tree_key_m)

        self._build_tree_context_menu()

        action_row = tk.Frame(container, bg="#18181b", pady=6)
        action_row.pack(fill="x")

        self.btn_run_selected = tk.Button(
            action_row,
            text="🚀 NHẬP CÁC CODE ĐÃ CHỌN (F8)",
            font=("Segoe UI", 11, "bold"),
            bg="#10b981",
            fg="#ffffff",
            relief="flat",
            padx=20,
            pady=8,
            cursor="hand2",
            command=self.action_run_selected_codes
        )
        self.btn_run_selected.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.btn_stop_api = tk.Button(
            action_row,
            text="⏹ DỪNG LẠI (F10)",
            font=("Segoe UI", 11, "bold"),
            bg="#ef4444",
            fg="#ffffff",
            relief="flat",
            padx=14,
            pady=8,
            cursor="hand2",
            command=self.action_stop
        )
        self.btn_stop_api.pack(side="left", padx=4)

        self.btn_test_api = tk.Button(
            action_row,
            text="🔍 QUÉT THỬ MÀN HÌNH (F7)",
            font=("Segoe UI", 11, "bold"),
            bg="#3b82f6",
            fg="#ffffff",
            relief="flat",
            padx=14,
            pady=8,
            cursor="hand2",
            command=self.action_test_scan
        )
        self.btn_test_api.pack(side="right", padx=(6, 0))

    def _build_manual_tab(self):
        container = tk.Frame(self.tab_manual, bg="#18181b", padx=10, pady=8)
        container.pack(fill="both", expand=True)

        single_frame = tk.LabelFrame(
            container,
            text=" ⚡ Nhập Nhanh 1 Code Bằng Tay ",
            font=("Segoe UI", 10, "bold"),
            fg="#f59e0b",
            bg="#27272a",
            padx=12,
            pady=10
        )
        single_frame.pack(fill="x", pady=(0, 8))

        tk.Label(
            single_frame,
            text="Mã Code:",
            font=("Segoe UI", 10),
            fg="#e4e4e7",
            bg="#27272a"
        ).pack(side="left", padx=(0, 8))

        self.entry_single_code = tk.Entry(
            single_frame,
            font=("Consolas", 12, "bold"),
            bg="#18181b",
            fg="#ffffff",
            insertbackground="#ffffff",
            relief="solid",
            bd=1
        )
        self.entry_single_code.pack(side="left", fill="x", expand=True, padx=6)
        self.entry_single_code.bind("<Return>", lambda e: self.action_run_single())

        btn_run_single = tk.Button(
            single_frame,
            text="🚀 Nhập Code Này (F9)",
            font=("Segoe UI", 9, "bold"),
            bg="#f59e0b",
            fg="#000000",
            relief="flat",
            padx=14,
            pady=4,
            cursor="hand2",
            command=self.action_run_single
        )
        btn_run_single.pack(side="right", padx=6)

        batch_frame = tk.LabelFrame(
            container,
            text=" 📋 Nhập Danh Sách Code Riêng (Tự Do) ",
            font=("Segoe UI", 10, "bold"),
            fg="#60a5fa",
            bg="#27272a",
            padx=12,
            pady=8
        )
        batch_frame.pack(fill="both", expand=True)

        tool_bar = tk.Frame(batch_frame, bg="#27272a")
        tool_bar.pack(fill="x", pady=(0, 6))

        self.lbl_code_count = tk.Label(
            tool_bar,
            text="Số lượng: 0 code",
            font=("Segoe UI", 9),
            fg="#94a3b8",
            bg="#27272a"
        )
        self.lbl_code_count.pack(side="left")

        btn_paste = tk.Button(
            tool_bar,
            text="📋 Dán từ Clipboard",
            font=("Segoe UI", 8),
            bg="#3f3f46",
            fg="#ffffff",
            relief="flat",
            padx=8,
            pady=2,
            command=self._paste_clipboard
        )
        btn_paste.pack(side="right", padx=4)

        btn_open_file = tk.Button(
            tool_bar,
            text="📂 Mở tệp .txt",
            font=("Segoe UI", 8),
            bg="#3f3f46",
            fg="#ffffff",
            relief="flat",
            padx=8,
            pady=2,
            command=self._import_txt_file
        )
        btn_open_file.pack(side="right", padx=4)

        btn_clear = tk.Button(
            tool_bar,
            text="🧹 Xóa trắng",
            font=("Segoe UI", 8),
            bg="#3f3f46",
            fg="#ffffff",
            relief="flat",
            padx=8,
            pady=2,
            command=self._clear_batch_text
        )
        btn_clear.pack(side="right", padx=4)

        text_container = tk.Frame(batch_frame, bg="#18181b")
        text_container.pack(fill="both", expand=True)

        scrollbar = tk.Scrollbar(text_container)
        scrollbar.pack(side="right", fill="y")

        self.txt_batch = tk.Text(
            text_container,
            font=("Consolas", 10),
            bg="#18181b",
            fg="#e4e4e7",
            insertbackground="#ffffff",
            relief="solid",
            bd=1,
            yscrollcommand=scrollbar.set,
            height=6
        )
        self.txt_batch.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.txt_batch.yview)
        self.txt_batch.bind("<KeyRelease>", lambda e: self._update_code_count())

        action_row = tk.Frame(batch_frame, bg="#27272a", pady=6)
        action_row.pack(fill="x")

        self.btn_start = tk.Button(
            action_row,
            text="▶ BẮT ĐẦU CHẠY DANH SÁCH (F8)",
            font=("Segoe UI", 11, "bold"),
            bg="#10b981",
            fg="#ffffff",
            relief="flat",
            padx=18,
            pady=7,
            cursor="hand2",
            command=self.action_run_batch
        )
        self.btn_start.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.btn_stop = tk.Button(
            action_row,
            text="⏹ DỪNG LẠI (F10)",
            font=("Segoe UI", 11, "bold"),
            bg="#ef4444",
            fg="#ffffff",
            relief="flat",
            padx=14,
            pady=7,
            cursor="hand2",
            command=self.action_stop
        )
        self.btn_stop.pack(side="left", padx=4)

    def _build_settings_tab(self):
        container = tk.Frame(self.tab_settings, bg="#18181b", padx=12, pady=10)
        container.pack(fill="both", expand=True)

        mode_group = tk.LabelFrame(
            container,
            text=" 🎯 Chế Độ Nhận Diện Vị Trí ",
            font=("Segoe UI", 10, "bold"),
            fg="#38bdf8",
            bg="#27272a",
            padx=12,
            pady=8
        )
        mode_group.pack(fill="x", pady=6)

        self.var_manual_mode = tk.BooleanVar(value=self.config_data.get("manual_mode", False))

        rb_auto = tk.Radiobutton(
            mode_group,
            text="Tự động quét màn hình & tìm vị trí bằng OpenCV Multi-Scale (Khuyên dùng)",
            variable=self.var_manual_mode,
            value=False,
            font=("Segoe UI", 9, "bold"),
            fg="#34d399",
            bg="#27272a",
            selectcolor="#18181b",
            activebackground="#27272a",
            activeforeground="#34d399"
        )
        rb_auto.pack(anchor="w", pady=2)

        rb_manual = tk.Radiobutton(
            mode_group,
            text="Dùng tọa độ chuột cố định (Khi game đổi giao diện hoặc không nhận diện được ảnh)",
            variable=self.var_manual_mode,
            value=True,
            font=("Segoe UI", 9),
            fg="#fbbf24",
            bg="#27272a",
            selectcolor="#18181b",
            activebackground="#27272a",
            activeforeground="#fbbf24"
        )
        rb_manual.pack(anchor="w", pady=2)

        self.coord_frame = tk.Frame(mode_group, bg="#27272a", pady=6)
        self.coord_frame.pack(fill="x", padx=16)

        self.entries_coord = {}
        coords = self.config_data.get("manual_coords", {})

        row_defs = [
            ("Nút mở Popup (Exchange Code):", "menu_exchange_btn", coords.get("menu_exchange_btn", [0, 0])),
            ("Ô nhập mã (Input Box):", "dialog_input_box", coords.get("dialog_input_box", [0, 0])),
            ("Nút xác nhận (Confirm):", "dialog_confirm_btn", coords.get("dialog_confirm_btn", [0, 0]))
        ]

        for r_idx, (label_txt, key_name, val) in enumerate(row_defs):
            tk.Label(self.coord_frame, text=label_txt, font=("Segoe UI", 9), fg="#e4e4e7", bg="#27272a").grid(
                row=r_idx, column=0, sticky="w", pady=3
            )
            e_x = tk.Entry(self.coord_frame, width=6, font=("Consolas", 9), bg="#18181b", fg="#ffffff", justify="center")
            e_x.insert(0, str(val[0]))
            e_x.grid(row=r_idx, column=1, padx=4)

            tk.Label(self.coord_frame, text="x", fg="#a1a1aa", bg="#27272a").grid(row=r_idx, column=2)

            e_y = tk.Entry(self.coord_frame, width=6, font=("Consolas", 9), bg="#18181b", fg="#ffffff", justify="center")
            e_y.insert(0, str(val[1]))
            e_y.grid(row=r_idx, column=3, padx=4)

            btn_pick = tk.Button(
                self.coord_frame,
                text="🎯 Lấy tọa độ chuột (Sau 3s)",
                font=("Segoe UI", 8),
                bg="#3f3f46",
                fg="#ffffff",
                relief="flat",
                command=lambda k=key_name: self._pick_mouse_coord(k)
            )
            btn_pick.grid(row=r_idx, column=4, padx=8)

            self.entries_coord[key_name] = (e_x, e_y)

        timing_group = tk.LabelFrame(
            container,
            text=" ⏱️ Tốc Độ & Thời Gian Chờ ",
            font=("Segoe UI", 10, "bold"),
            fg="#38bdf8",
            bg="#27272a",
            padx=12,
            pady=8
        )
        timing_group.pack(fill="x", pady=6)

        grid_params = [
            ("Thời gian đếm ngược trước khi chạy (giây):", "countdown_sec", str(self.config_data.get("countdown_sec", 2))),
            ("Tốc độ gõ phím mô phỏng (mili-giây / phím):", "typing_delay_ms", str(self.config_data.get("typing_delay_ms", 35))),
            ("Chờ mở popup (giây):", "wait_after_open_sec", str(self.config_data.get("wait_after_open_sec", 0.8))),
            ("Chờ game xử lý xác nhận (giây):", "wait_after_confirm_sec", str(self.config_data.get("wait_after_confirm_sec", 2.0))),
            ("Ngưỡng nhận diện ảnh (0.50 - 0.95):", "confidence_threshold", str(self.config_data.get("confidence_threshold", 0.68)))
        ]

        self.setting_entries = {}
        for idx, (label_txt, key_name, default_v) in enumerate(grid_params):
            tk.Label(timing_group, text=label_txt, font=("Segoe UI", 9), fg="#e4e4e7", bg="#27272a").grid(
                row=idx, column=0, sticky="w", pady=3
            )
            ent = tk.Entry(timing_group, width=10, font=("Consolas", 9), bg="#18181b", fg="#ffffff", justify="center")
            ent.insert(0, default_v)
            ent.grid(row=idx, column=1, sticky="w", padx=10, pady=3)
            self.setting_entries[key_name] = ent

        opt_group = tk.LabelFrame(
            container,
            text=" 🔧 Tùy Chọn Thao Tác ",
            font=("Segoe UI", 10, "bold"),
            fg="#38bdf8",
            bg="#27272a",
            padx=12,
            pady=8
        )
        opt_group.pack(fill="x", pady=6)

        self.var_submit = tk.StringVar(value=self.config_data.get("submit_method", "both"))
        tk.Label(opt_group, text="Cách nhấn xác nhận:", font=("Segoe UI", 9), fg="#e4e4e7", bg="#27272a").pack(side="left")

        for txt, val in [("Cả nhấn Space & Click chuột (Khuyên dùng)", "both"), ("Chỉ nhấn Space", "space"), ("Chỉ Click chuột", "click")]:
            tk.Radiobutton(
                opt_group,
                text=txt,
                variable=self.var_submit,
                value=val,
                font=("Segoe UI", 8),
                fg="#d4d4d8",
                bg="#27272a",
                selectcolor="#18181b"
            ).pack(side="left", padx=8)

        history_group = tk.LabelFrame(
            container,
            text=" 📁 Quản Lý Lịch Sử Code Đã Nhập ",
            font=("Segoe UI", 10, "bold"),
            fg="#10b981",
            bg="#27272a",
            padx=12,
            pady=8
        )
        history_group.pack(fill="x", pady=6)

        self.var_skip_redeemed = tk.BooleanVar(value=self.config_data.get("skip_already_redeemed", True))
        chk_skip_red = tk.Checkbutton(
            history_group,
            text="Tự động bỏ qua các mã đã có trong lịch sử (Tránh nhập trùng mã)",
            variable=self.var_skip_redeemed,
            font=("Segoe UI", 9, "bold"),
            fg="#34d399",
            bg="#27272a",
            selectcolor="#18181b",
            activebackground="#27272a",
            activeforeground="#34d399"
        )
        chk_skip_red.pack(anchor="w", pady=2)

        h_btn_row = tk.Frame(history_group, bg="#27272a")
        h_btn_row.pack(fill="x", pady=4)

        self.lbl_history_stat = tk.Label(
            h_btn_row,
            text=f"Lịch sử hiện tại: {len(load_history())} code đã lưu",
            font=("Segoe UI", 9),
            fg="#cbd5e1",
            bg="#27272a"
        )
        self.lbl_history_stat.pack(side="left", padx=(0, 10))

        btn_view_history = tk.Button(
            h_btn_row,
            text="📋 Xem Danh Sách Đã Nhập",
            font=("Segoe UI", 8),
            bg="#3f3f46",
            fg="#ffffff",
            relief="flat",
            padx=8,
            pady=2,
            command=self._view_redeemed_history
        )
        btn_view_history.pack(side="left", padx=4)

        btn_clear_history = tk.Button(
            h_btn_row,
            text="🧹 Xóa Lịch Sử (Reset lại từ đầu)",
            font=("Segoe UI", 8, "bold"),
            bg="#b91c1c",
            fg="#ffffff",
            relief="flat",
            padx=8,
            pady=2,
            command=self._clear_redeemed_history
        )
        btn_clear_history.pack(side="left", padx=4)

        btn_save_cfg = tk.Button(
            container,
            text="💾 LƯU CẤU HÌNH",
            font=("Segoe UI", 10, "bold"),
            bg="#3b82f6",
            fg="#ffffff",
            relief="flat",
            padx=16,
            pady=6,
            cursor="hand2",
            command=self._save_settings
        )
        btn_save_cfg.pack(side="top", pady=10)

    def _build_log_area(self):
        log_frame = tk.Frame(self, bg="#18181b", padx=14, pady=4)
        log_frame.pack(fill="both", expand=True, side="bottom")

        p_row = tk.Frame(log_frame, bg="#18181b")
        p_row.pack(fill="x", pady=(0, 4))

        self.lbl_progress = tk.Label(
            p_row,
            text="Tiến độ: 0/0 (0%)",
            font=("Segoe UI", 9, "bold"),
            fg="#a1a1aa",
            bg="#18181b"
        )
        self.lbl_progress.pack(side="left")

        btn_copy_log = tk.Button(
            p_row,
            text="📋 Sao chép Log",
            font=("Segoe UI", 8),
            bg="#27272a",
            fg="#d4d4d8",
            relief="flat",
            command=self._copy_log
        )
        btn_copy_log.pack(side="right", padx=4)

        btn_clear_log = tk.Button(
            p_row,
            text="🧹 Xóa Log",
            font=("Segoe UI", 8),
            bg="#27272a",
            fg="#d4d4d8",
            relief="flat",
            command=self._clear_log
        )
        btn_clear_log.pack(side="right", padx=4)

        self.progress_bar = ttk.Progressbar(
            log_frame,
            style="Horizontal.TProgressbar",
            mode="determinate",
            maximum=100,
            value=0
        )
        self.progress_bar.pack(fill="x", pady=(0, 4))

        log_box_frame = tk.Frame(log_frame, bg="#09090b")
        log_box_frame.pack(fill="both", expand=True)

        scrollbar = tk.Scrollbar(log_box_frame)
        scrollbar.pack(side="right", fill="y")

        self.txt_log = tk.Text(
            log_box_frame,
            font=("Consolas", 9),
            bg="#09090b",
            fg="#e4e4e7",
            relief="flat",
            height=6,
            yscrollcommand=scrollbar.set
        )
        self.txt_log.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.txt_log.yview)

        self.txt_log.tag_config("info", foreground="#60a5fa")
        self.txt_log.tag_config("success", foreground="#34d399")
        self.txt_log.tag_config("warning", foreground="#fbbf24")
        self.txt_log.tag_config("error", foreground="#f87171")
        self.txt_log.tag_config("time", foreground="#71717a")

        self.append_log("Khởi động ứng dụng thành công. Hệ thống quét màn hình đã sẵn sàng!", "success")
        if not ctypes.windll.shell32.IsUserAnAdmin():
            self.append_log("⚠️ CẢNH BÁO: Tool chưa được chạy với quyền Administrator!", "warning")
            self.append_log("Game Where Winds Meet sẽ chặn tín hiệu chuột/phím nếu tool không có quyền Admin.", "warning")
            self.append_log("👉 Hãy chuột phải vào run.bat và chọn 'Run as administrator' để khắc phục.", "info")

    def action_fetch_api_codes(self):
        self.btn_fetch.config(state="disabled", text="⏳ Đang tải...")
        self.lbl_api_info.config(text="Đang kết nối lấy dữ liệu từ wwmcodes...", fg="#fbbf24")
        self.append_log("Đang gửi yêu cầu lấy danh sách code từ server...", "info")

        def _fetch_worker():
            res = fetch_codes()

            def _update():
                self.btn_fetch.config(state="normal", text="🔄 Tải Lại Code Từ Server")
                if res["success"]:
                    self.api_data = res
                    active_count = len(res["active"])
                    updated_at = res["updatedAt"]
                    date_display = updated_at[:16].replace("T", " ") if updated_at else "Mới đây"
                    self.lbl_api_info.config(
                        text=f"Cập nhật: {date_display} | {active_count} code khả dụng",
                        fg="#34d399"
                    )
                    self.append_log(f"Lấy thành công {active_count} code từ server!", "success")
                    self._populate_tree()
                else:
                    self.lbl_api_info.config(text=f"Lỗi: {res['error']}", fg="#f87171")
                    self.append_log(f"Không thể lấy code từ API: {res['error']}", "error")

            self.after(0, _update)

        threading.Thread(target=_fetch_worker, daemon=True).start()

    def _populate_tree(self):
        self.tree.delete(*self.tree.get_children())
        self.code_row_items.clear()

        query = self.entry_search.get().strip().upper()
        show_expired = self.var_show_expired.get()
        hide_redeemed = self.var_hide_redeemed.get()

        history = load_history()

        active_list = self.api_data.get("active", [])
        expired_list = self.api_data.get("expired", []) if show_expired else []

        stt = 1
        for item in active_list:
            code = item.get("code", "")
            code_upper = code.strip().upper()
            if query and query not in code_upper:
                continue

            is_used = code_upper in history
            if is_used and hide_redeemed:
                continue

            date_raw = item.get("addedAt", "") or item.get("verifiedAt", "")
            date_fmt = date_raw[:16].replace("T", " ") if date_raw else "N/A"

            if is_used:
                redeemed_time = history[code_upper].get("timestamp", "")
                time_short = redeemed_time[:16] if redeemed_time else "Đã nhập"
                check_val = "☐"
                redeem_status = f"🟢 Đã nhập ({time_short})"
            else:
                check_val = "☑"
                redeem_status = "⚪ Chưa nhập"

            item_id = self.tree.insert(
                "",
                "end",
                values=(check_val, stt, code, date_fmt, "🟢 Còn hạn", redeem_status)
            )
            self.code_row_items[code] = item_id
            stt += 1

        for item in expired_list:
            code = item.get("code", "")
            code_upper = code.strip().upper()
            if query and query not in code_upper:
                continue

            is_used = code_upper in history
            if is_used and hide_redeemed:
                continue

            date_raw = item.get("addedAt", "") or item.get("verifiedAt", "")
            date_fmt = date_raw[:16].replace("T", " ") if date_raw else "N/A"

            if is_used:
                redeemed_time = history[code_upper].get("timestamp", "")
                time_short = redeemed_time[:16] if redeemed_time else "Đã nhập"
                redeem_status = f"🟢 Đã nhập ({time_short})"
            else:
                redeem_status = "⚪ Chưa nhập"

            item_id = self.tree.insert(
                "",
                "end",
                values=("☐", stt, code, date_fmt, "🔴 Hết hạn", redeem_status)
            )
            self.code_row_items[code] = item_id
            stt += 1

        self._update_selected_summary()

    def _select_unredeemed_codes(self):
        history = load_history()
        for item in self.tree.get_children():
            vals = list(self.tree.item(item, "values"))
            code_upper = str(vals[2]).strip().upper()
            is_used = code_upper in history
            vals[0] = "☐" if is_used else "☑"
            self.tree.item(item, values=vals)
        self._update_selected_summary()

    def _filter_tree(self):
        self._populate_tree()

    def _on_tree_click(self, event):
        item = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)
        if item:
            if col == "#1":
                vals = list(self.tree.item(item, "values"))
                vals[0] = "☐" if vals[0] == "☑" else "☑"
                self.tree.item(item, values=vals)
                self._update_selected_summary()

    def _build_tree_context_menu(self):
        self.context_menu = tk.Menu(
            self,
            tearoff=0,
            bg="#27272a",
            fg="#ffffff",
            activebackground="#3b82f6",
            activeforeground="#ffffff",
            font=("Segoe UI", 9)
        )
        self.context_menu.add_command(label="🟢 Đánh dấu là ĐÃ NHẬP (Lưu lịch sử)", command=self._action_mark_selected)
        self.context_menu.add_command(label="⚪ Đổi thành CHƯA NHẬP (Xóa khỏi lịch sử)", command=self._action_unmark_selected)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="☑ Tích chọn [✓]", command=self._action_check_highlighted)
        self.context_menu.add_command(label="☐ Bỏ tích [ ]", command=self._action_uncheck_highlighted)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="🚀 Nhập ngay code này vào game", command=self._action_run_highlighted)
        self.context_menu.add_command(label="📋 Sao chép mã code", command=self._action_copy_highlighted)

    def _show_tree_context_menu(self, event):
        clicked_item = self.tree.identify_row(event.y)
        if clicked_item:
            if clicked_item not in self.tree.selection():
                self.tree.selection_set(clicked_item)
            self.context_menu.post(event.x_root, event.y_root)

    def _get_target_codes_for_action(self) -> List[str]:
        selected = self.tree.selection()
        codes = []
        if selected:
            for item in selected:
                vals = self.tree.item(item, "values")
                if len(vals) > 2:
                    codes.append(str(vals[2]).strip().upper())
        else:
            for item in self.tree.get_children():
                vals = self.tree.item(item, "values")
                if vals[0] == "☑" and len(vals) > 2:
                    codes.append(str(vals[2]).strip().upper())
        return codes

    def _action_mark_selected(self):
        codes = self._get_target_codes_for_action()
        if not codes:
            messagebox.showinfo("Thông báo", "Vui lòng bôi đen hoặc tích chọn ít nhất 1 mã code trên bảng!")
            return
        count = mark_multiple_as_redeemed(codes, status="manual")
        self._populate_tree()
        if hasattr(self, "lbl_history_stat"):
            self.lbl_history_stat.config(text=f"Lịch sử hiện tại: {len(load_history())} code đã lưu")
        self.append_log(f"Đã đánh dấu {count} mã là ĐÃ NHẬP vào lịch sử.", "success")

    def _action_unmark_selected(self):
        codes = self._get_target_codes_for_action()
        if not codes:
            messagebox.showinfo("Thông báo", "Vui lòng bôi đen hoặc tích chọn ít nhất 1 mã code trên bảng!")
            return
        count = unmark_multiple_as_redeemed(codes)
        self._populate_tree()
        if hasattr(self, "lbl_history_stat"):
            self.lbl_history_stat.config(text=f"Lịch sử hiện tại: {len(load_history())} code đã lưu")
        self.append_log(f"Đã chuyển {count} mã về trạng thái CHƯA NHẬP (xóa khỏi lịch sử).", "info")

    def _action_check_highlighted(self):
        for item in self.tree.selection():
            vals = list(self.tree.item(item, "values"))
            vals[0] = "☑"
            self.tree.item(item, values=vals)
        self._update_selected_summary()

    def _action_uncheck_highlighted(self):
        for item in self.tree.selection():
            vals = list(self.tree.item(item, "values"))
            vals[0] = "☐"
            self.tree.item(item, values=vals)
        self._update_selected_summary()

    def _action_run_highlighted(self):
        selected = self.tree.selection()
        if selected:
            vals = self.tree.item(selected[0], "values")
            code = vals[2]
            self.action_run_single_explicit(code)

    def _action_copy_highlighted(self):
        selected = self.tree.selection()
        if selected:
            codes = [str(self.tree.item(item, "values")[2]) for item in selected]
            try:
                self.clipboard_clear()
                self.clipboard_append("\n".join(codes))
                self.append_log(f"Đã sao chép {len(codes)} mã vào Clipboard.", "info")
            except Exception:
                pass

    def _on_tree_key_m(self, event):
        selected = self.tree.selection()
        if not selected:
            return
        history = load_history()
        for item in selected:
            vals = self.tree.item(item, "values")
            code = str(vals[2]).strip().upper()
            if code in history:
                unmark_as_redeemed(code)
            else:
                mark_as_redeemed(code, "manual")
        self._populate_tree()
        if hasattr(self, "lbl_history_stat"):
            self.lbl_history_stat.config(text=f"Lịch sử hiện tại: {len(load_history())} code đã lưu")

    def _on_tree_space(self, event):
        selected = self.tree.selection()
        for item in selected:
            vals = list(self.tree.item(item, "values"))
            vals[0] = "☐" if vals[0] == "☑" else "☑"
            self.tree.item(item, values=vals)
        self._update_selected_summary()

    def _on_tree_double_click(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            vals = self.tree.item(item, "values")
            code = vals[2]
            if self.bot.is_running():
                messagebox.showwarning("Chú ý", "Bot đang thực thi tác vụ khác!")
                return
            if messagebox.askyesno("Nhập code", f"Bạn có muốn nhập ngay code này:\n\n{code}?"):
                self.action_run_single_explicit(code)

    def _toggle_select_all(self):
        all_checked = True
        for item in self.tree.get_children():
            if self.tree.item(item, "values")[0] != "☑":
                all_checked = False
                break
        new_val = "☐" if all_checked else "☑"
        for item in self.tree.get_children():
            vals = list(self.tree.item(item, "values"))
            vals[0] = new_val
            self.tree.item(item, values=vals)
        self._update_selected_summary()

    def _select_all_codes(self):
        for item in self.tree.get_children():
            vals = list(self.tree.item(item, "values"))
            vals[0] = "☑"
            self.tree.item(item, values=vals)
        self._update_selected_summary()

    def _deselect_all_codes(self):
        for item in self.tree.get_children():
            vals = list(self.tree.item(item, "values"))
            vals[0] = "☐"
            self.tree.item(item, values=vals)
        self._update_selected_summary()

    def _select_top_n(self, n: int):
        self._deselect_all_codes()
        children = self.tree.get_children()
        for idx, item in enumerate(children[:n]):
            vals = list(self.tree.item(item, "values"))
            vals[0] = "☑"
            self.tree.item(item, values=vals)
        self._update_selected_summary()

    def _update_selected_summary(self):
        count = 0
        total = 0
        for item in self.tree.get_children():
            total += 1
            if self.tree.item(item, "values")[0] == "☑":
                count += 1
        self.lbl_selected_summary.config(text=f"Đã chọn: {count} / {total} code")

    def _get_selected_codes(self) -> List[str]:
        selected_codes = []
        for item in self.tree.get_children():
            vals = self.tree.item(item, "values")
            if vals[0] == "☑":
                selected_codes.append(vals[2])
        return selected_codes

    def append_log(self, message: str, tag: str = "info"):
        def _do_append():
            now_str = time.strftime("[%H:%M:%S] ")
            self.txt_log.insert("end", now_str, "time")
            self.txt_log.insert("end", f"{message}\n", tag)
            self.txt_log.see("end")
        self.after(0, _do_append)

    def update_progress(self, current: int, total: int, code: str, status: str):
        def _do_update():
            percent = int((current / max(1, total)) * 100)
            self.progress_bar["value"] = percent
            self.lbl_progress.config(text=f"Tiến độ: {current}/{total} ({percent}%)  —  Code: {code} [{status}]")

            item_id = self.code_row_items.get(code)
            if item_id and self.tree.exists(item_id):
                vals = list(self.tree.item(item_id, "values"))
                status_icon = "🟡 Đang nhập..."
                if status == "Thành công":
                    status_icon = "🟢 Hoàn tất"
                elif status == "Thất bại":
                    status_icon = "🔴 Lỗi"
                vals[5] = status_icon
                self.tree.item(item_id, values=vals)
                self.tree.see(item_id)
                self.tree.selection_set(item_id)

        self.after(0, _do_update)

    def on_batch_complete(self, stats: Dict[str, int]):
        def _do_finish():
            self.status_badge.config(text="● HOÀN TẤT", fg="#10b981")
            self.btn_run_selected.config(state="normal")
            self.btn_start.config(state="normal")
            messagebox.showinfo(
                "Kết quả nhập code",
                f"Đã hoàn thành nhập code!\n\n"
                f"• Tổng số: {stats['total']}\n"
                f"• Thành công: {stats['success']}\n"
                f"• Thất bại / Bỏ qua: {stats['failed']}"
            )
        self.after(0, _do_finish)

    def action_run_selected_codes(self):
        codes = self._get_selected_codes()
        if not codes:
            messagebox.showwarning("Chú ý", "Vui lòng chọn ít nhất 1 code (đánh dấu ☑) để nhập!")
            return
        if self.bot.is_running():
            messagebox.showwarning("Chú ý", "Bot đang thực thi tác vụ khác!")
            return

        self._save_settings(show_msg=False)
        self.bot.config = self.config_data
        self.status_badge.config(text="● ĐANG CHẠY", fg="#f59e0b")
        self.btn_run_selected.config(state="disabled")
        self.append_log(f"Chuẩn bị nhập {len(codes)} code đã chọn từ danh sách...", "info")
        self.bot.run_batch(codes)

    def action_run_single(self):
        code = self.entry_single_code.get().strip()
        if not code:
            messagebox.showwarning("Chú ý", "Vui lòng nhập mã code vào ô!")
            return
        self.action_run_single_explicit(code)

    def action_run_single_explicit(self, code: str):
        if self.bot.is_running():
            messagebox.showwarning("Chú ý", "Bot đang thực thi tác vụ khác!")
            return

        self._save_settings(show_msg=False)
        self.bot.config = self.config_data
        self.status_badge.config(text="● ĐANG CHẠY", fg="#f59e0b")
        self.bot.run_single(code)

    def action_run_batch(self):
        lines = self.txt_batch.get("1.0", "end").splitlines()
        codes = [line.strip() for line in lines if line.strip()]
        if not codes:
            messagebox.showwarning("Chú ý", "Vui lòng nhập hoặc dán danh sách code vào ô trước khi chạy!")
            return
        if self.bot.is_running():
            messagebox.showwarning("Chú ý", "Bot đang chạy!")
            return

        self._save_settings(show_msg=False)
        self.bot.config = self.config_data
        self.status_badge.config(text="● ĐANG CHẠY", fg="#f59e0b")
        self.btn_start.config(state="disabled")
        self.bot.run_batch(codes)

    def action_stop(self):
        if self.bot.is_running():
            self.bot.stop()
            self.status_badge.config(text="● ĐÃ DỪNG", fg="#ef4444")
            self.btn_run_selected.config(state="normal")
            self.btn_start.config(state="normal")

    def action_test_scan(self):
        self.append_log("Đang tiến hành quét màn hình hiện tại...", "info")
        threshold = float(self.config_data.get("confidence_threshold", 0.68))

        def _scan_thread():
            scan = self.scanner.scan_full_state(threshold=threshold)
            self.after(0, lambda: self._show_scan_preview(scan))

        threading.Thread(target=_scan_thread, daemon=True).start()

    def _show_scan_preview(self, scan: Dict[str, Any]):
        state = scan.get("state", "unknown")
        detections = scan.get("detections", [])
        if state == "unknown" and not detections:
            self.append_log("Quét xong: Không phát hiện nút Exchange Code hoặc Popup trên màn hình.", "warning")
        else:
            self.append_log(f"Quét xong: Nhận diện trạng thái '{state.upper()}' với {len(detections)} phần tử.", "success")

        PreviewWindow(self, scan)

    def _pick_mouse_coord(self, key_name: str):
        def _worker():
            for i in range(3, 0, -1):
                self.append_log(f"Di chuyển chuột đến vị trí mong muốn... Lấy tọa độ sau {i} giây", "warning")
                time.sleep(1.0)
            cur_pos = self.controller.move_mouse.__globals__["pydirectinput"].position()
            self.append_log(f"Đã lưu tọa độ cho '{key_name}': {cur_pos}", "success")

            def _update_ui():
                e_x, e_y = self.entries_coord[key_name]
                e_x.delete(0, "end")
                e_x.insert(0, str(cur_pos[0]))
                e_y.delete(0, "end")
                e_y.insert(0, str(cur_pos[1]))
                self._save_settings(show_msg=False)

            self.after(0, _update_ui)

        threading.Thread(target=_worker, daemon=True).start()

    def _save_settings(self, show_msg: bool = True):
        try:
            self.config_data["manual_mode"] = self.var_manual_mode.get()
            self.config_data["submit_method"] = self.var_submit.get()
            if hasattr(self, "var_skip_redeemed"):
                self.config_data["skip_already_redeemed"] = self.var_skip_redeemed.get()

            for key, ent in self.setting_entries.items():
                val = ent.get().strip()
                if key == "typing_delay_ms":
                    self.config_data[key] = int(val)
                elif key in ("countdown_sec", "wait_after_open_sec", "wait_after_confirm_sec", "confidence_threshold"):
                    self.config_data[key] = float(val)

            coords = {}
            for key, (e_x, e_y) in self.entries_coord.items():
                x_val = int(e_x.get().strip() or 0)
                y_val = int(e_y.get().strip() or 0)
                coords[key] = [x_val, y_val]
            self.config_data["manual_coords"] = coords

            save_config(self.config_data)
            self.bot.config = self.config_data
            if show_msg:
                messagebox.showinfo("Thành công", "Đã lưu cài đặt thành công!")
                self.append_log("Đã cập nhật cấu hình hệ thống.", "info")
        except Exception as e:
            if show_msg:
                messagebox.showerror("Lỗi", f"Không thể lưu cấu hình:\n{e}")

    def _view_redeemed_history(self):
        history = load_history()
        if not history:
            messagebox.showinfo("Lịch sử nhập code", "Hiện chưa có mã nào được lưu trong lịch sử!")
            return

        dialog = tk.Toplevel(self)
        dialog.title(f"Lịch sử mã đã nhập ({len(history)} code)")
        dialog.geometry("520x450")
        dialog.configure(bg="#18181b")
        dialog.transient(self)

        top_info = tk.Frame(dialog, bg="#27272a", padx=10, pady=8)
        top_info.pack(fill="x")
        tk.Label(
            top_info,
            text=f"Tổng số: {len(history)} mã code đã lưu trong redeemed_codes.json",
            font=("Segoe UI", 10, "bold"),
            fg="#34d399",
            bg="#27272a"
        ).pack(side="left")

        txt_frame = tk.Frame(dialog, bg="#09090b")
        txt_frame.pack(fill="both", expand=True, padx=10, pady=10)

        scrollbar = tk.Scrollbar(txt_frame)
        scrollbar.pack(side="right", fill="y")

        txt = tk.Text(
            txt_frame,
            font=("Consolas", 10),
            bg="#09090b",
            fg="#e4e4e7",
            relief="flat",
            yscrollcommand=scrollbar.set
        )
        txt.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=txt.yview)

        lines = [f"{'STT':<4}  {'MÃ CODE':<18}  {'THỜI GIAN NHẬP':<20}  {'TRẠNG THÁI'}", "-" * 60]
        for idx, (code, data) in enumerate(sorted(history.items(), key=lambda x: x[1].get("timestamp", ""), reverse=True), 1):
            ts = data.get("timestamp", "N/A")
            st = data.get("status", "success")
            lines.append(f"{idx:<4}  {code:<18}  {ts:<20}  {st}")

        txt.insert("end", "\n".join(lines))
        txt.config(state="disabled")

    def _clear_redeemed_history(self):
        history = load_history()
        if not history:
            messagebox.showinfo("Thông báo", "Lịch sử hiện tại đang trống!")
            return

        if messagebox.askyesno(
            "Xác nhận xóa lịch sử",
            f"Bạn có chắc chắn muốn xóa toàn bộ {len(history)} code trong lịch sử đã nhập?\n\n"
            "Thao tác này thường dùng khi bạn muốn nhập lại cho một tài khoản hoặc nhân vật mới."
        ):
            clear_history()
            if hasattr(self, "lbl_history_stat"):
                self.lbl_history_stat.config(text="Lịch sử hiện tại: 0 code đã lưu")
            self._populate_tree()
            self.append_log("Đã xóa toàn bộ lịch sử code đã nhập.", "info")
            messagebox.showinfo("Thành công", "Đã reset lịch sử code thành công!")

    def _paste_clipboard(self):
        try:
            clip = self.clipboard_get()
            self.txt_batch.insert("end", f"\n{clip}\n")
            self._update_code_count()
        except Exception:
            pass

    def _import_txt_file(self):
        fpath = filedialog.askopenfilename(
            title="Chọn tệp danh sách code",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if fpath and os.path.exists(fpath):
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    content = f.read()
                self.txt_batch.delete("1.0", "end")
                self.txt_batch.insert("end", content)
                self._update_code_count()
                self.append_log(f"Đã tải danh sách code từ tệp: {os.path.basename(fpath)}", "info")
            except Exception as e:
                messagebox.showerror("Lỗi", f"Không thể đọc tệp:\n{e}")

    def _clear_batch_text(self):
        self.txt_batch.delete("1.0", "end")
        self._update_code_count()

    def _update_code_count(self):
        lines = [line.strip() for line in self.txt_batch.get("1.0", "end").splitlines() if line.strip()]
        self.lbl_code_count.config(text=f"Số lượng: {len(lines)} code")

    def _copy_log(self):
        try:
            self.clipboard_clear()
            self.clipboard_append(self.txt_log.get("1.0", "end"))
            messagebox.showinfo("Thông báo", "Đã sao chép toàn bộ nhật ký vào Clipboard!")
        except Exception:
            pass

    def _clear_log(self):
        self.txt_log.delete("1.0", "end")

    def _start_global_hotkeys(self):
        try:
            from pynput import keyboard

            def _on_f8():
                if self.notebook.index("current") == 0 or self._get_selected_codes():
                    self.after(0, self.action_run_selected_codes)
                else:
                    self.after(0, self.action_run_batch)

            def _on_f9():
                self.after(0, self.action_run_single)

            def _on_f10():
                self.after(0, self.action_stop)

            def _on_f7():
                self.after(0, self.action_test_scan)

            hotkey_map = {
                "<f8>": _on_f8,
                "<f9>": _on_f9,
                "<f10>": _on_f10,
                "<f7>": _on_f7
            }
            self._hotkey_listener = keyboard.GlobalHotKeys(hotkey_map)
            self._hotkey_listener.daemon = True
            self._hotkey_listener.start()
        except Exception as e:
            self.append_log(f"Không thể khởi động phím tắt toàn cục: {e}", "warning")

    def _update_task(self, work, done):
        results = queue.Queue()

        def run():
            try:
                results.put((work(), None))
            except Exception as error:
                results.put((None, str(error) or type(error).__name__))

        def poll():
            try:
                result, error = results.get_nowait()
            except queue.Empty:
                self.after(120, poll)
                return
            self.update_busy = False
            self.update_button.state(["!disabled"])
            done(result, error)

        self.update_busy = True
        self.update_button.state(["disabled"])
        threading.Thread(target=run, daemon=True).start()
        self.after(120, poll)

    def check_app_update(self, manual):
        if self.update_busy:
            return

        def checked(release, error):
            if error:
                self.append_log(f"Kiểm tra bản cập nhật: {error}", "warning")
                if manual:
                    messagebox.showwarning("Cập nhật", error, parent=self)
                return
            if release is None:
                if manual:
                    messagebox.showinfo("Cập nhật", f"v{VERSION} không có bản cập nhật mới.", parent=self)
                return
            if self.bot.is_running() or not getattr(sys, "frozen", False):
                text = f"Có bản {release.version}. Để cài, hãy mở bản EXE và dừng tác vụ nhập code."
                self.append_log(text, "warning")
                if manual:
                    messagebox.showinfo("Cập nhật", text, parent=self)
                return
            if messagebox.askyesno("Cập nhật ứng dụng", f"Có bản {release.version}. Tải và khởi động lại?", parent=self):
                self.update_installing = True
                self.update_button.configure(text="Đang tải bản cập nhật…")
                self._update_task(lambda: stage_release(release, Path(sys.executable).resolve().parent),
                                  lambda path, err: self._install_update(release, path, err))

        self._update_task(latest_release, checked)

    def _install_update(self, release, path, error):
        self.update_installing = False
        self.update_button.configure(text=f"v{VERSION} · Kiểm tra cập nhật")
        try:
            if error:
                raise RuntimeError(error)
            if self.bot.is_running():
                raise RuntimeError("Đang nhập code. Hãy thử cập nhật sau khi hoàn tất.")
            launch_installer(path, release)
        except Exception as exc:
            if path:
                path.unlink(missing_ok=True)
            messagebox.showwarning("Chưa cài bản cập nhật", str(exc), parent=self)
            return
        self._on_close()

    def _on_close(self):
        if self.update_installing:
            messagebox.showinfo("Cập nhật", "Vui lòng chờ tải và xác minh tệp.", parent=self)
            return
        if self.bot.is_running():
            self.bot.stop()
        if self._hotkey_listener:
            try:
                self._hotkey_listener.stop()
            except Exception:
                pass
        self.destroy()
