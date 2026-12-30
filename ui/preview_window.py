import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox
import cv2
import numpy as np
from PIL import Image, ImageTk
from typing import Dict, Any, Optional
from core.vision import imwrite_unicode


class PreviewWindow(tk.Toplevel):
    def __init__(self, parent: tk.Tk, scan_result: Dict[str, Any]):
        super().__init__(parent)
        self.title("🔍 Kết quả Quét Màn hình (Screen Scan Preview)")
        self.geometry("980x720")
        self.configure(bg="#1e1e24")
        self.transient(parent)

        self.scan_result = scan_result
        self.annotated_bgr = scan_result.get("annotated_image")
        self.tk_photo: Optional[ImageTk.PhotoImage] = None

        self._create_widgets()
        self._display_image()

    def _create_widgets(self):
        info_frame = tk.Frame(self, bg="#282830", padx=15, pady=10)
        info_frame.pack(fill="x", side="top")

        state = self.scan_result.get("state", "unknown")
        state_color = "#10b981" if state in ("menu", "dialog") else "#f59e0b"
        state_text = f"Trạng thái nhận diện: {state.upper()}"
        if state == "menu":
            state_text += " (Đang ở Menu - Tìm thấy nút Exchange Code)"
        elif state == "dialog":
            state_text += " (Đang ở Popup - Tìm thấy ô nhập code & nút xác nhận)"
        else:
            state_text += " (Chưa nhận diện được game menu hoặc popup)"

        lbl_state = tk.Label(
            info_frame,
            text=state_text,
            font=("Segoe UI", 11, "bold"),
            fg=state_color,
            bg="#282830"
        )
        lbl_state.pack(side="left")

        btn_save = tk.Button(
            info_frame,
            text="💾 Lưu ảnh chụp debug",
            font=("Segoe UI", 9, "bold"),
            bg="#3b82f6",
            fg="white",
            relief="flat",
            padx=10,
            pady=4,
            command=self._save_debug_image
        )
        btn_save.pack(side="right")

        summary_frame = tk.Frame(self, bg="#18181c", padx=15, pady=6)
        summary_frame.pack(fill="x", side="top")

        detections = self.scan_result.get("detections", [])
        if detections:
            det_texts = []
            for d in detections:
                det_texts.append(f"• {d['label']}: Tọa độ {d['center']} (Độ tin cậy: {d['score']:.1%})")
            det_label = tk.Label(
                summary_frame,
                text=" | ".join(det_texts),
                font=("Consolas", 10),
                fg="#a7f3d0",
                bg="#18181c"
            )
            det_label.pack(side="left")
        else:
            det_label = tk.Label(
                summary_frame,
                text="⚠️ Không phát hiện phần tử nào với ngưỡng hiện tại. Vui lòng kiểm tra lại màn hình game hoặc giảm ngưỡng.",
                font=("Segoe UI", 9),
                fg="#fca5a5",
                bg="#18181c"
            )
            det_label.pack(side="left")

        self.canvas_frame = tk.Frame(self, bg="#121214")
        self.canvas_frame.pack(fill="both", expand=True, padx=10, pady=10)

        self.canvas = tk.Canvas(self.canvas_frame, bg="#121214", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

    def _display_image(self):
        if self.annotated_bgr is None:
            return

        img_rgb = cv2.cvtColor(self.annotated_bgr, cv2.COLOR_BGR2RGB)
        h, w = img_rgb.shape[:2]

        max_w = 940
        max_h = 580
        scale = min(max_w / w, max_h / h, 1.0)
        new_w = int(w * scale)
        new_h = int(h * scale)

        resized = cv2.resize(img_rgb, (new_w, new_h), interpolation=cv2.INTER_AREA)
        pil_img = Image.fromarray(resized)
        self.tk_photo = ImageTk.PhotoImage(pil_img)

        self.canvas.delete("all")
        self.canvas.create_image(max_w // 2, max_h // 2, image=self.tk_photo, anchor="center")

    def _save_debug_image(self):
        if self.annotated_bgr is None:
            return
        if getattr(sys, "frozen", False):
            base_dir = os.path.dirname(sys.executable)
        else:
            base_dir = "."
        debug_dir = os.path.join(base_dir, "debug")
        os.makedirs(debug_dir, exist_ok=True)
        filename = os.path.join(debug_dir, f"scan_{int(np.datetime64('now').astype('int64'))}.png")
        if imwrite_unicode(filename, self.annotated_bgr):
            messagebox.showinfo("Thành công", f"Đã lưu ảnh debug tại:\n{filename}")
        else:
            messagebox.showerror("Lỗi", "Không thể lưu ảnh debug!")
