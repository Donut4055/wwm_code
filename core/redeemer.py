import time
import threading
from typing import List, Callable, Optional, Dict, Any
from core.vision import VisionScanner
from core.controller import InputController
from core.history import mark_as_redeemed, is_redeemed


class RedeemBot:
    def __init__(
        self,
        config: Dict[str, Any],
        on_log: Optional[Callable[[str, str], None]] = None,
        on_progress: Optional[Callable[[int, int, str, str], None]] = None,
        on_complete: Optional[Callable[[Dict[str, int]], None]] = None
    ):
        self.config = config
        self.on_log = on_log or (lambda msg, tag: None)
        self.on_progress = on_progress or (lambda curr, total, code, status: None)
        self.on_complete = on_complete or (lambda stats: None)

        self.scanner = VisionScanner()
        self.controller = InputController()

        self._running = False
        self._stop_requested = False
        self._thread: Optional[threading.Thread] = None

    def log(self, message: str, tag: str = "info") -> None:
        self.on_log(message, tag)

    def is_running(self) -> bool:
        return self._running

    def stop(self) -> None:
        if self._running:
            self._stop_requested = True
            self.log("Đang yêu cầu dừng tác vụ...", "warning")

    def run_single(self, code: str) -> None:
        if self._running:
            return
        clean_code = code.strip()
        if not clean_code:
            self.log("Vui lòng nhập mã code hợp lệ!", "error")
            return
        self._thread = threading.Thread(target=self._worker, args=([clean_code],), daemon=True)
        self._thread.start()

    def run_batch(self, code_list: List[str]) -> None:
        if self._running:
            return
        clean_codes = [c.strip() for c in code_list if c.strip()]
        if not clean_codes:
            self.log("Danh sách code trống! Vui lòng nhập ít nhất 1 code.", "error")
            return
        self._thread = threading.Thread(target=self._worker, args=(clean_codes,), daemon=True)
        self._thread.start()

    def _worker(self, codes: List[str]) -> None:
        self._running = True
        self._stop_requested = False
        total = len(codes)
        stats = {"success": 0, "failed": 0, "total": total}

        self.log(f"=== BẮT ĐẦU NHẬP {total} CODE ===", "info")

        countdown = int(self.config.get("countdown_sec", 2))
        if countdown > 0:
            for s in range(countdown, 0, -1):
                if self._stop_requested:
                    break
                self.log(f"Chuẩn bị chuyển sang cửa sổ game... Bắt đầu sau {s} giây", "warning")
                time.sleep(1.0)

        for idx, code in enumerate(codes):
            if self._stop_requested:
                self.log("Đã dừng tác vụ theo yêu cầu người dùng.", "warning")
                break

            skip_redeemed = self.config.get("skip_already_redeemed", True)
            if skip_redeemed and is_redeemed(code):
                self.on_progress(idx + 1, total, code, "Đã nhập trước đó")
                self.log(f"[{idx + 1}/{total}] Bỏ qua code '{code}' (Đã nhập trong lịch sử).", "info")
                stats["success"] += 1
                continue

            self.on_progress(idx + 1, total, code, "Đang xử lý")
            self.log(f"[{idx + 1}/{total}] Chuẩn bị nhập code: {code}", "info")

            success = self._redeem_one(code)
            if success:
                mark_as_redeemed(code, "success")
                stats["success"] += 1
                self.on_progress(idx + 1, total, code, "Thành công")
                self.log(f"[{idx + 1}/{total}] Nhập hoàn tất: {code}", "success")
            else:
                stats["failed"] += 1
                self.on_progress(idx + 1, total, code, "Thất bại")
                self.log(f"[{idx + 1}/{total}] Không thể nhập code: {code}", "error")

            if idx < total - 1 and not self._stop_requested:
                wait_after = float(self.config.get("wait_after_confirm_sec", 2.0))
                time.sleep(wait_after)

        self._running = False
        self.log(f"=== KẾT THÚC: Thành công {stats['success']}/{total} code ===", "success" if stats["success"] > 0 else "info")
        self.on_complete(stats)

    def _redeem_one(self, code: str) -> bool:
        threshold = float(self.config.get("confidence_threshold", 0.68))
        manual_mode = bool(self.config.get("manual_mode", False))
        manual_coords = self.config.get("manual_coords", {})

        target_input = None
        target_confirm = None

        if manual_mode:
            target_input = tuple(manual_coords.get("dialog_input_box", [0, 0]))
            target_confirm = tuple(manual_coords.get("dialog_confirm_btn", [0, 0]))
            menu_btn = tuple(manual_coords.get("menu_exchange_btn", [0, 0]))

            if menu_btn[0] > 0 and menu_btn[1] > 0:
                self.log(f"Thủ công: Bấm nút mở popup tại {menu_btn}", "info")
                self.controller.click(menu_btn[0], menu_btn[1], hold_ms=90)
                time.sleep(float(self.config.get("wait_after_open_sec", 0.8)))
        else:
            scan = self._scan_with_retries(retries=3, threshold=threshold)
            if not scan:
                self.log("Không thể nhận diện màn hình game! Hãy chuyển cửa sổ game lên trên cùng.", "error")
                return False

            if scan["state"] == "menu":
                menu_btn = scan["menu_button"]["center"]
                self.log(f"Tìm thấy nút Exchange Code tại {menu_btn} (Độ tin cậy: {scan['menu_button']['score']:.1%})", "info")
                # Click to open menu (use robust click)
                self.controller.click(menu_btn[0], menu_btn[1], hold_ms=90)
                wait_open = float(self.config.get("wait_after_open_sec", 0.8))
                time.sleep(wait_open)

                # Re-scan to find input dialog
                scan = self._scan_with_retries(retries=4, threshold=threshold)
                if not scan or scan["state"] != "dialog":
                    self.log("Popup nhập code chưa hiển thị sau khi bấm nút!", "error")
                    return False

            if scan["state"] == "dialog":
                if scan["input_box"]["found"]:
                    target_input = scan["input_box"]["center"]
                if scan["confirm_button"]["found"]:
                    target_confirm = scan["confirm_button"]["center"]

        if not target_input or target_input == (0, 0):
            self.log("Không tìm thấy vị trí ô nhập code trên màn hình!", "error")
            return False

        # Click input box to focus (double click ensures focus in UE5/DirectX games)
        self.log(f"Bấm kích hoạt ô nhập code tại {target_input}", "info")
        self.controller.double_click(target_input[0], target_input[1])
        time.sleep(0.2)

        # Clear existing text
        self.controller.clear_field()
        time.sleep(0.15)

        # Type code
        typing_delay = int(self.config.get("typing_delay_ms", 35))
        method = self.config.get("action_method", "directinput")
        self.log(f"Đang gõ mã '{code}' (Tốc độ {typing_delay}ms/ký tự)...", "info")
        self.controller.type_string(code, delay_ms=typing_delay, method=method)
        time.sleep(0.25)

        # Confirm
        submit_method = self.config.get("submit_method", "both")
        self.log(f"Gửi lệnh xác nhận ({submit_method})...", "info")
        self.controller.send_confirm(confirm_pos=target_confirm, method=submit_method)

        if self.config.get("close_after_confirm", False):
            time.sleep(0.6)
            self.controller.press_esc()

        return True

    def _scan_with_retries(self, retries: int = 3, threshold: float = 0.68) -> Optional[Dict[str, Any]]:
        for attempt in range(retries):
            if self._stop_requested:
                return None
            scan = self.scanner.scan_full_state(threshold=threshold)
            if scan["state"] in ("menu", "dialog"):
                return scan
            time.sleep(0.4)
        return None
