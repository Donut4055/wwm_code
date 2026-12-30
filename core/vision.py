import os
import sys
import time
from typing import Dict, Any, Optional, Tuple, List
import cv2
import numpy as np
import mss


def get_assets_dir() -> str:
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        external_assets = os.path.join(exe_dir, "assets")
        if os.path.exists(external_assets):
            return external_assets
        bundled_dir = getattr(sys, "_MEIPASS", exe_dir)
        return os.path.join(bundled_dir, "assets")
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


ASSETS_DIR = get_assets_dir()


def imread_unicode(path: str, flags: int = cv2.IMREAD_COLOR) -> Optional[np.ndarray]:
    try:
        if not os.path.exists(path):
            return None
        data = np.fromfile(path, dtype=np.uint8)
        return cv2.imdecode(data, flags)
    except Exception:
        return None


def imwrite_unicode(path: str, img: np.ndarray) -> bool:
    try:
        ext = os.path.splitext(path)[1]
        if not ext:
            ext = ".png"
        ret, buf = cv2.imencode(ext, img)
        if ret:
            buf.tofile(path)
            return True
        return False
    except Exception:
        return False


class VisionScanner:
    def __init__(self, assets_dir: Optional[str] = None):
        self.assets_dir = assets_dir or ASSETS_DIR
        self.templates: Dict[str, np.ndarray] = {}
        self.load_templates()

    def load_templates(self) -> None:
        template_files = {
            "menu_item": "template_exchange_menu.png",
            "menu_row": "template_menu_row.png",
            "dialog_title": "template_dialog_title.png",
            "input_icon": "template_input_icon.png",
            "confirm_btn": "template_confirm.png"
        }
        for key, fname in template_files.items():
            fpath = os.path.join(self.assets_dir, fname)
            img = imread_unicode(fpath, cv2.IMREAD_GRAYSCALE)
            if img is not None:
                self.templates[key] = img

    def capture_screen(self, monitor_index: int = 1) -> Tuple[np.ndarray, Dict[str, int]]:
        with mss.mss() as sct:
            idx = monitor_index if monitor_index < len(sct.monitors) else 1
            mon = sct.monitors[idx]
            raw = sct.grab(mon)
            img_bgr = np.array(raw)
            if img_bgr.shape[2] == 4:
                img_bgr = cv2.cvtColor(img_bgr, cv2.COLOR_BGRA2BGR)
            return img_bgr, mon

    def match_template(
        self,
        scene_gray: np.ndarray,
        templ_gray: np.ndarray,
        min_scale: float = 0.6,
        max_scale: float = 3.2,
        step: float = 0.1,
        threshold: float = 0.68
    ) -> Dict[str, Any]:
        if templ_gray is None or scene_gray is None:
            return {"found": False, "score": 0.0, "center": None, "box": None, "scale": 1.0}

        th, tw = templ_gray.shape[:2]
        sh, sw = scene_gray.shape[:2]

        down = 2
        scene_small = cv2.resize(scene_gray, (sw // down, sh // down))

        scales = np.arange(min_scale, max_scale + step / 2, step)
        coarse_best_val = -1.0
        coarse_best_scale = 1.0
        coarse_best_loc = None

        for s in scales:
            rw = int(tw * s / down)
            rh = int(th * s / down)
            if rw >= scene_small.shape[1] or rh >= scene_small.shape[0] or rw < 8 or rh < 8:
                continue
            t_s = cv2.resize(templ_gray, (rw, rh), interpolation=cv2.INTER_AREA if (s / down) < 1.0 else cv2.INTER_LINEAR)
            res = cv2.matchTemplate(scene_small, t_s, cv2.TM_CCOEFF_NORMED)
            _, max_v, _, max_l = cv2.minMaxLoc(res)
            if max_v > coarse_best_val:
                coarse_best_val = max_v
                coarse_best_scale = float(s)
                coarse_best_loc = max_l

        if coarse_best_val < 0.45:
            return {"found": False, "score": float(coarse_best_val), "center": None, "box": None, "scale": coarse_best_scale}

        fine_scales = np.linspace(max(min_scale, coarse_best_scale - step), min(max_scale, coarse_best_scale + step), 7)
        fine_best_val = -1.0
        fine_best_loc = None
        fine_best_scale = coarse_best_scale

        for fs in fine_scales:
            rw = int(tw * fs)
            rh = int(th * fs)
            if rw >= sw or rh >= sh or rw < 10 or rh < 10:
                continue
            t_f = cv2.resize(templ_gray, (rw, rh), interpolation=cv2.INTER_AREA if fs < 1.0 else cv2.INTER_LINEAR)
            res = cv2.matchTemplate(scene_gray, t_f, cv2.TM_CCOEFF_NORMED)
            _, max_v, _, max_l = cv2.minMaxLoc(res)
            if max_v > fine_best_val:
                fine_best_val = max_v
                fine_best_loc = max_l
                fine_best_scale = float(fs)

        if fine_best_val >= threshold and fine_best_loc is not None:
            cw = int(tw * fine_best_scale)
            ch = int(th * fine_best_scale)
            cx = fine_best_loc[0] + cw // 2
            cy = fine_best_loc[1] + ch // 2
            return {
                "found": True,
                "score": float(fine_best_val),
                "center": (int(cx), int(cy)),
                "box": (int(fine_best_loc[0]), int(fine_best_loc[1]), int(cw), int(ch)),
                "scale": float(fine_best_scale)
            }

        return {
            "found": False,
            "score": float(fine_best_val),
            "center": None,
            "box": None,
            "scale": float(fine_best_scale)
        }

    def detect_menu_button(self, scene_gray: np.ndarray, threshold: float = 0.68) -> Dict[str, Any]:
        templ = self.templates.get("menu_item")
        if templ is not None:
            res = self.match_template(scene_gray, templ, threshold=threshold)
            if res["found"]:
                res["label"] = "Menu: Exchange Code"
                return res

        templ_row = self.templates.get("menu_row")
        if templ_row is not None:
            res = self.match_template(scene_gray, templ_row, threshold=threshold)
            if res["found"]:
                res["label"] = "Menu: Exchange Row"
                return res

        return {"found": False, "score": 0.0, "center": None, "box": None, "scale": 1.0, "label": "Menu Button"}

    def detect_dialog_input(self, scene_gray: np.ndarray, threshold: float = 0.68) -> Dict[str, Any]:
        templ_icon = self.templates.get("input_icon")
        if templ_icon is not None:
            res_icon = self.match_template(scene_gray, templ_icon, threshold=threshold)
            if res_icon["found"]:
                bx, by, bw, bh = res_icon["box"]
                scale = res_icon["scale"]
                target_x = int(bx + bw + 150 * scale)
                target_y = int(by + bh // 2)
                return {
                    "found": True,
                    "score": res_icon["score"],
                    "center": (target_x, target_y),
                    "box": (bx, by, int(bw + 300 * scale), bh),
                    "scale": scale,
                    "label": "Dialog: Input Box"
                }

        templ_title = self.templates.get("dialog_title")
        if templ_title is not None:
            res_title = self.match_template(scene_gray, templ_title, threshold=threshold)
            if res_title["found"]:
                tx, ty, tw, th = res_title["box"]
                scale = res_title["scale"]
                target_x = int(tx + tw // 2)
                target_y = int(ty + th + 60 * scale)
                return {
                    "found": True,
                    "score": res_title["score"],
                    "center": (target_x, target_y),
                    "box": (int(tx - 50 * scale), int(ty + th + 30 * scale), int(tw + 100 * scale), int(50 * scale)),
                    "scale": scale,
                    "label": "Dialog: Input Box (via Title)"
                }

        return {"found": False, "score": 0.0, "center": None, "box": None, "scale": 1.0, "label": "Dialog Input"}

    def detect_confirm_button(self, scene_gray: np.ndarray, threshold: float = 0.68) -> Dict[str, Any]:
        templ = self.templates.get("confirm_btn")
        if templ is not None:
            res = self.match_template(scene_gray, templ, threshold=threshold)
            if res["found"]:
                res["label"] = "Dialog: Confirm Button"
                return res

        return {"found": False, "score": 0.0, "center": None, "box": None, "scale": 1.0, "label": "Confirm Button"}

    def scan_full_state(
        self,
        scene_bgr: Optional[np.ndarray] = None,
        threshold: float = 0.68,
        monitor_index: int = 1
    ) -> Dict[str, Any]:
        screen_offset = (0, 0)
        if scene_bgr is None:
            scene_bgr, mon = self.capture_screen(monitor_index)
            screen_offset = (mon["left"], mon["top"])

        scene_gray = cv2.cvtColor(scene_bgr, cv2.COLOR_BGR2GRAY)

        input_res = self.detect_dialog_input(scene_gray, threshold=threshold)
        confirm_res = self.detect_confirm_button(scene_gray, threshold=threshold)
        menu_res = self.detect_menu_button(scene_gray, threshold=threshold)

        if input_res["found"] or confirm_res["found"]:
            state = "dialog"
        elif menu_res["found"]:
            state = "menu"
        else:
            state = "unknown"

        annotated = scene_bgr.copy()
        detections: List[Dict[str, Any]] = []

        for item, color in [(menu_res, (0, 255, 0)), (input_res, (255, 180, 0)), (confirm_res, (0, 200, 255))]:
            if item["found"] and item["box"] is not None:
                bx, by, bw, bh = item["box"]
                cx, cy = item["center"]
                cv2.rectangle(annotated, (bx, by), (bx + bw, by + bh), color, 2)
                cv2.circle(annotated, (cx, cy), 5, (0, 0, 255), -1)
                label_txt = f"{item['label']} ({item['score']:.1%})"
                cv2.putText(annotated, label_txt, (bx, max(20, by - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                detections.append(item)

        return {
            "state": state,
            "menu_button": menu_res,
            "input_box": input_res,
            "confirm_button": confirm_res,
            "detections": detections,
            "annotated_image": annotated,
            "screen_offset": screen_offset
        }
