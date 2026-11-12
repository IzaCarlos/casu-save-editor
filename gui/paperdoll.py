from PyQt6.QtWidgets import QWidget, QToolTip
from PyQt6.QtCore import Qt, QRect, pyqtSignal
from PyQt6.QtGui import QPainter, QPixmap, QColor, QImage, QTransform

from core.constants import LIMB_NAMES, safe_float, safe_bool
from gui.widgets import get_paperdoll_pixmap

# Exact SampleScene.unity WoundView coordinates divided by 3.0 (native pixel space, Y flipped down)
# Origin (0, 0) is Unity UI center; virtual canvas is x in [-118, +118], y in [-106, +98] (236x204)
_LIMB_LAYOUT = [
    (0, 0.0, -79.5, "headmiddle.png", "headoutline.png", False),
    (1, 0.0, -41.5, "thoraxmiddle.png", "thoraxoutline.png", False),
    (2, 0.0, -10.0, "abdomenmiddle.png", "abdomenoutline.png", False),
    # Right side (viewer's left)
    (3, -32.0, -46.5, "armmiddle.png", "armoutline.png", False),
    (4, -67.0, -43.5, "forearmmiddle.png", "forearmoutline.png", False),
    (5, -97.5, -43.5, "handmiddle.png", "handoutline.png", False),
    (9, -15.5, 22.0, "thighmiddle.png", "thighoutline.png", False),
    (10, -16.0, 53.5, "crusmiddle.png", "crusoutline.png", False),
    (11, -16.0, 78.0, "footmiddle.png", "footoutline.png", False),
    # Left side (viewer's right, mirrored)
    (6, 32.0, -46.5, "armmiddle.png", "armoutline.png", True),
    (7, 67.0, -43.5, "forearmmiddle.png", "forearmoutline.png", True),
    (8, 97.5, -43.5, "handmiddle.png", "handoutline.png", True),
    (12, 15.5, 22.0, "thighmiddle.png", "thighoutline.png", True),
    (13, 16.07, 53.5, "crusmiddle.png", "crusoutline.png", True),
    (14, 16.07, 78.0, "footmiddle.png", "footoutline.png", True),
]

_SPECIES_HEADS = {
    0: ("headmiddle.png", "headoutline.png"),
    1: ("milkheadmiddle.png", "milkheadouter.png"),
    2: ("headmiddledune.png", "headouterdune.png"),
}


def _tint_pixmap(pm: QPixmap, color: QColor) -> QPixmap:
    if pm.isNull():
        return pm
    img = pm.toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    p.fillRect(img.rect(), color)
    p.end()
    return QPixmap.fromImage(img)


class PaperdollWidget(QWidget):
    limb_selected = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.limbs: list[dict] = []
        self.species: int = 0
        self.selected_limb: int = 0
        self.hovered_limb: int = -1
        self._hit_rects: dict[int, QRect] = {}
        self.setMinimumSize(200, 185)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_data(self, limbs: list[dict], species: int = 0, selected_limb: int = 0):
        self.limbs = limbs or []
        self.species = species if species in _SPECIES_HEADS else 0
        self.selected_limb = selected_limb
        self.update()

    def set_selected_limb(self, limb_idx: int):
        if self.selected_limb != limb_idx:
            self.selected_limb = limb_idx
            self.update()

    def _limb_colors(self, limb: dict, idx: int) -> tuple[QColor, QColor]:
        is_dism = safe_bool(limb.get("dismembered"))
        is_brk = safe_bool(limb.get("broken"))
        is_disl = safe_bool(limb.get("dislocated"))
        bleed = safe_float(limb.get("bleedAmount"), 0.0)
        skin = safe_float(limb.get("skinHealth"), 100.0, 0.0, 100.0)
        muscle = safe_float(limb.get("muscleHealth"), 100.0, 0.0, 100.0)
        inf = safe_float(limb.get("infectionAmount"), 0.0, 0.0, 100.0)
        pros_info = limb.get("prostheticInfo") or {}
        has_pros = safe_bool(pros_info.get("hasProsthetic"))

        if is_dism:
            fill = QColor(18, 20, 28, 70)
            outline = QColor(248, 113, 113, 150) if idx == self.selected_limb else QColor(100, 116, 139, 95)
            return fill, outline

        # Match in-game WoundView.cs coloring:
        # Middle fill: dark/black when healthy -> red as muscleHealth drops -> purple with infectionAmount
        # Prosthetics use metallic gray/baseColor at ~50% alpha
        if has_pros:
            fill = QColor(135, 145, 160, 150)
        else:
            m_dmg = 1.0 - (muscle / 100.0)
            inf_t = min(1.0, inf / 100.0)
            r = int(14 + 215 * max(m_dmg, inf_t * 0.55))
            g = int(16 * (1.0 - m_dmg * 0.6))
            b = int(22 + 190 * inf_t)
            fill = QColor(min(255, r), max(0, g), min(255, b), 235)

        # Outline: white when healthy, turns red as skinHealth (or muscleHealth for prosthetics) drops
        health_for_outline = muscle if has_pros else skin
        o_ratio = health_for_outline / 100.0
        if idx == self.selected_limb:
            outline = QColor(255, 255, 255, 255)
        elif idx == self.hovered_limb:
            outline = QColor(165, 180, 252, 255)
        elif bleed > 0.5 and o_ratio > 0.6:
            outline = QColor(248, 113, 113, 255)
        elif (is_brk or is_disl) and o_ratio > 0.6:
            outline = QColor(251, 146, 60, 255)
        else:
            outline = QColor(245, int(40 + 205 * o_ratio), int(40 + 205 * o_ratio), 245)

        return fill, outline

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)

        w, h = self.width(), self.height()
        scale = min(w / 245.0, h / 255.0)
        cx_origin = w * 0.5
        cy_origin = h * 0.5 + 16.0 * scale

        self._hit_rects.clear()

        for idx, vx, vy, mid_name, out_name, mirror in _LIMB_LAYOUT:
            if idx == 0:
                mid_name, out_name = _SPECIES_HEADS.get(self.species, (mid_name, out_name))

            pm_mid = get_paperdoll_pixmap(mid_name)
            pm_out = get_paperdoll_pixmap(out_name)
            if pm_mid.isNull() and pm_out.isNull():
                continue

            if mirror:
                xf = QTransform().scale(-1, 1)
                if not pm_mid.isNull():
                    pm_mid = pm_mid.transformed(xf)
                if not pm_out.isNull():
                    pm_out = pm_out.transformed(xf)

            limb = self.limbs[idx] if idx < len(self.limbs) else {}
            fill_col, out_col = self._limb_colors(limb, idx)

            # All WoundView sprites share PixelsToUnits=33.333332 (1.0x native pixel ratio)
            part_scale = scale
            if idx == 0 and self.species == 2:
                vy_draw = vy - 3.5
            elif idx == 0 and self.species == 1:
                vy_draw = vy + 1.0
            else:
                vy_draw = vy

            base_pm = pm_out if not pm_out.isNull() else pm_mid
            out_w = max(1, round(base_pm.width() * part_scale))
            out_h = max(1, round(base_pm.height() * part_scale))
            cx = cx_origin + vx * scale
            cy = cy_origin + vy_draw * scale
            rect = QRect(round(cx - out_w * 0.5), round(cy - out_h * 0.5), out_w, out_h)
            self._hit_rects[idx] = rect

            # Draw Outline first, then Middle centered at its own native ratio
            if not pm_out.isNull():
                painter.drawPixmap(rect, _tint_pixmap(pm_out, out_col))
            if not pm_mid.isNull():
                mid_w = max(1, round(pm_mid.width() * part_scale))
                mid_h = max(1, round(pm_mid.height() * part_scale))
                mid_rect = QRect(round(cx - mid_w * 0.5), round(cy - mid_h * 0.5), mid_w, mid_h)
                painter.drawPixmap(mid_rect, _tint_pixmap(pm_mid, fill_col))

        painter.end()

    def _limb_at(self, pos) -> int:
        for idx, rect in reversed(list(self._hit_rects.items())):
            if rect.contains(pos):
                return idx
        return -1

    def mouseMoveEvent(self, event):
        idx = self._limb_at(event.pos())
        if idx != self.hovered_limb:
            self.hovered_limb = idx
            self.update()
        if 0 <= idx < len(self.limbs):
            limb = self.limbs[idx]
            name = LIMB_NAMES[idx] if idx < len(LIMB_NAMES) else f"Limb {idx}"
            skin = safe_float(limb.get("skinHealth"), 100.0)
            muscle = safe_float(limb.get("muscleHealth"), 100.0)
            flags = []
            if safe_bool(limb.get("dismembered")):
                flags.append("Dismembered")
            if safe_bool(limb.get("broken")):
                flags.append("Broken")
            if safe_bool(limb.get("dislocated")):
                flags.append("Dislocated")
            if safe_float(limb.get("bleedAmount"), 0.0) > 0:
                flags.append(f"Bleed {safe_float(limb.get('bleedAmount'), 0.0):.1f}")
            tip = f"{name}\nSkin: {skin:.1f}% | Muscle: {muscle:.1f}%"
            if flags:
                tip += "\n" + ", ".join(flags)
            QToolTip.showText(event.globalPosition().toPoint(), tip, self)
        else:
            QToolTip.hideText()

    def leaveEvent(self, event):
        if self.hovered_limb != -1:
            self.hovered_limb = -1
            self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            idx = self._limb_at(event.pos())
            if idx >= 0:
                self.selected_limb = idx
                self.update()
                self.limb_selected.emit(idx)
