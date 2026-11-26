import random
from PyQt6.QtWidgets import QWidget, QToolTip, QSizePolicy
from PyQt6.QtCore import Qt, QRect, QTimer, pyqtSignal
from PyQt6.QtGui import QPainter, QPixmap, QColor, QImage, QTransform

from core.constants import LIMB_NAMES, safe_int, safe_float, safe_bool
from gui.widgets import get_paperdoll_pixmap, get_wound_pixmap

# SampleScene.unity WoundView coordinates divided by 3.0 (native pixel space, Y flipped down)
# Origin (0, 0) is Unity UI center; virtual canvas is x in [-118, +118], y in [-106, +98] (236x204)
_LIMB_LAYOUT = [
    (0, 0.0, -79.5, "headmiddle.png", "headoutline.png", False),
    (1, 0.0, -41.5, "thoraxmiddle.png", "thoraxoutline.png", False),
    (2, 0.0, -10.0, "abdomenmiddle.png", "abdomenoutline.png", False),
    # Right side (viewer left)
    (3, -32.0, -46.5, "armmiddle.png", "armoutline.png", False),
    (4, -67.0, -43.5, "forearmmiddle.png", "forearmoutline.png", False),
    (5, -97.5, -43.5, "handmiddle.png", "handoutline.png", False),
    (9, -15.5, 22.0, "thighmiddle.png", "thighoutline.png", False),
    (10, -16.0, 53.5, "crusmiddle.png", "crusoutline.png", False),
    (11, -16.0, 78.0, "footmiddle.png", "footoutline.png", False),
    # Left side (viewing right, mirrored)
    (6, 32.0, -46.5, "armmiddle.png", "armoutline.png", True),
    (7, 67.0, -43.5, "forearmmiddle.png", "forearmoutline.png", True),
    (8, 97.5, -43.5, "handmiddle.png", "handoutline.png", True),
    (12, 15.5, 22.0, "thighmiddle.png", "thighoutline.png", True),
    (13, 16.07, 53.5, "crusmiddle.png", "crusoutline.png", True),
    (14, 16.07, 78.0, "footmiddle.png", "footoutline.png", True),
]

_SPECIES_HEADS = {
    0: ("headmiddle.png", "headoutline.png"),       # Expie
    1: ("milkheadmiddle.png", "milkheadouter.png"), # Milky
    2: ("headmiddledune.png", "headouterdune.png"), # Dune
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


def _tint_pixmap_multiply(pm: QPixmap, color: QColor) -> QPixmap:
    # multiply keeps dark outlines + transparency intact while dyeing the white fill
    if pm.isNull():
        return pm
    img = pm.toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
    p.fillRect(img.rect(), QColor(color.red(), color.green(), color.blue(), 255))
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    p.drawPixmap(0, 0, pm)
    p.end()
    return QPixmap.fromImage(img)


_BLEED_STOPS = (
    (0.05, (255, 255, 255)),
    (0.10, (255, 255, 0)),
    (0.20, (188, 133, 0)),
    (0.45, (137, 26, 0)),
    (1.00, (53, 7, 0)),
)


def _bleed_gradient_color(bleed: float) -> QColor:
    # copied from SampleScene.unity WoundView.bleedGradient (t = bleed * 0.01)
    t = max(0.0, min(1.0, bleed * 0.01))
    if t <= _BLEED_STOPS[0][0]:
        r, g, b = _BLEED_STOPS[0][1]
        return QColor(r, g, b, 255)
    for idx in range(1, len(_BLEED_STOPS)):
        t1, c1 = _BLEED_STOPS[idx]
        if t <= t1:
            t0, c0 = _BLEED_STOPS[idx - 1]
            u = (t - t0) / (t1 - t0)
            r = round(c0[0] + (c1[0] - c0[0]) * u)
            g = round(c0[1] + (c1[1] - c0[1]) * u)
            b = round(c0[2] + (c1[2] - c0[2]) * u)
            return QColor(r, g, b, 255)
    r, g, b = _BLEED_STOPS[-1][1]
    return QColor(r, g, b, 255)


class PaperdollWidget(QWidget):
    limb_selected = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.limbs: list[dict] = []
        self.limb_components: list[dict] = []
        self.species: int = 0
        self.selected_limb: int = 0
        self.hovered_limb: int = -1
        self._hit_rects: dict[int, QRect] = {}
        self._phase: float = 0.0
        self._flash: list[float] = [0.0] * 15
        self._lerp: list[float] = [0.0] * 15
        # about 30fps tick just for low-muscle/pain shudder and hover glow, stops when hidden
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(33)
        self._anim_timer.timeout.connect(self._tick_anim)
        self.setMinimumSize(220, 210)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._anim_timer.isActive():
            self._anim_timer.start()

    def hideEvent(self, event):
        self._anim_timer.stop()
        super().hideEvent(event)

    def _tick_anim(self):
        if not self.isVisible() or not self.limbs:
            return
        self._phase += 0.033
        focus_idx = self.hovered_limb if self.hovered_limb >= 0 else self.selected_limb
        needs_repaint = False
        for i in range(min(15, len(self.limbs))):
            limb = self.limbs[i]
            if self._flash[i] > 0.01:
                self._flash[i] = max(0.0, self._flash[i] - 0.12)
                needs_repaint = True
            target = 1.0 if i == focus_idx else 0.0
            if abs(self._lerp[i] - target) > 0.02:
                self._lerp[i] += (target - self._lerp[i]) * 0.25
                needs_repaint = True
            elif self._lerp[i] != target:
                self._lerp[i] = target
                needs_repaint = True
            if not safe_bool(limb.get("dismembered")):
                bleed = safe_float(limb.get("bleedAmount"), 0.0, 0.0)
                tq_active = (self._tourniquet_tint(i) is not None and bleed > 1.0)
                if safe_float(limb.get("muscleHealth"), 100.0) < 10.0 or safe_float(limb.get("pain"), 0.0) > 10.0 or tq_active:
                    needs_repaint = True
        if needs_repaint:
            self.update()

    def set_data(self, limbs: list[dict], species: int = 0, selected_limb: int = 0, limb_components: list[dict] | None = None):
        self.limbs = limbs or []
        self.limb_components = limb_components or []
        self.species = species if species in _SPECIES_HEADS else 0
        self.selected_limb = selected_limb
        self.update()

    def set_selected_limb(self, limb_idx: int):
        if self.selected_limb != limb_idx:
            self.selected_limb = limb_idx
            if 0 <= limb_idx < len(self._flash):
                self._flash[limb_idx] = 1.0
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
        flash = self._flash[idx] if idx < len(self._flash) else 0.0

        if is_dism:
            fill = QColor(18, 20, 28, 70)
            outline = QColor(248, 113, 113, 150) if idx == self.selected_limb else QColor(100, 116, 139, 95)
            return fill, outline

        # Match in-game WoundView.cs coloring + muscleHealth < 10 PingPong flash
        if has_pros:
            pr = safe_float(pros_info.get("r"), 0.0, 0.0, 1.0)
            pg = safe_float(pros_info.get("g"), 0.0, 0.0, 1.0)
            pb = safe_float(pros_info.get("b"), 0.0, 0.0, 1.0)
            if pr > 0.01 or pg > 0.01 or pb > 0.01:
                fill = QColor(round(pr * 255), round(pg * 255), round(pb * 255), 220)
            else:
                fill = QColor(135, 145, 160, 180)
        elif muscle < 10.0:
            ping = abs((self._phase * 4.0) % 2.0 - 1.0)
            fill = QColor(int(255 * ping), 0, 0, 235)
        else:
            m_dmg = 1.0 - (muscle / 100.0)
            r = int(14 + 235 * m_dmg)
            fill = QColor(min(255, r), 12, 16, 235)

        health_for_outline = muscle if has_pros else skin
        o_ratio = health_for_outline / 100.0
        flash_amt = (flash * 0.6) if idx != self.hovered_limb else max(flash * 0.6, 0.32)
        base_g = round(255 * o_ratio)
        if flash_amt > 0.02:
            r_out = max(0, min(255, round(255 - 150 * flash_amt)))
            g_out = max(0, min(255, round(base_g - 110 * flash_amt)))
            b_out = max(0, min(255, round(base_g + 90 * flash_amt)))
            outline = QColor(r_out, g_out, b_out, 250)
        else:
            outline = QColor(255, base_g, base_g, 245)

        return fill, outline

    def _tourniquet_tint(self, idx: int) -> QColor | None:
        # tourniquet overlay tint from TourniquetScript / blockedBleeding
        if not (0 <= idx < len(self.limbs)) or safe_bool(self.limbs[idx].get("dismembered")):
            return None
        comp = self.limb_components[idx] if idx < len(self.limb_components) and isinstance(self.limb_components[idx], dict) else {}
        for k, v in comp.items():
            if "TourniquetScript" in str(k):
                t_app = safe_float((v or {}).get("timeApplied"), 0.0, 0.0) if isinstance(v, dict) else 0.0
                fade = max(0.0, min(1.0, 1.0 - t_app / 540.0))
                return QColor(255, round(255 * fade), round(255 * fade), 255)
        if safe_bool(self.limbs[idx].get("blockedBleeding")):
            return QColor(255, 255, 255, 255)
        return None

    def _has_splint(self, idx: int) -> bool:
        if not (0 <= idx < len(self.limbs)) or safe_bool(self.limbs[idx].get("dismembered")):
            return False
        comp = self.limb_components[idx] if idx < len(self.limb_components) and isinstance(self.limb_components[idx], dict) else {}
        if any("SplintLimb" in str(k) for k in comp):
            return True
        return safe_bool(self.limbs[idx].get("splinted"))

    def _chilled_tint(self, idx: int) -> QColor | None:
        # WoundView.cs: Color.Lerp(Color.gray, (54, 137, 255), timeLeft / maxTime)
        if not (0 <= idx < len(self.limbs)) or safe_bool(self.limbs[idx].get("dismembered")):
            return None
        comp = self.limb_components[idx] if idx < len(self.limb_components) and isinstance(self.limb_components[idx], dict) else {}
        for k, v in comp.items():
            if "ChilledLimb" in str(k) and isinstance(v, dict):
                t_left = safe_float(v.get("timeLeft"), 0.0)
                if t_left > 0.0:
                    max_t = max(0.01, safe_float(v.get("maxTime"), t_left))
                    t = max(0.0, min(1.0, t_left / max_t))
                    r = round(128 + (54 - 128) * t)
                    g = round(128 + (137 - 128) * t)
                    b = round(128 + (255 - 128) * t)
                    return QColor(r, g, b, 255)
        return None

    def _collect_wound_icons(self, limb: dict, has_tourniquet: bool = False, has_splint: bool = False, chill_tint: QColor | None = None) -> list[tuple[str, QColor]]:
        # TODO: modded prosthetics only show tint/name, no custom sprite lookup from DLLs
        if safe_bool(limb.get("dismembered")):
            return []
        icons: list[tuple[str, QColor]] = []
        pros_info = limb.get("prostheticInfo") or {}
        has_pros = safe_bool(pros_info.get("hasProsthetic"))

        # tourniquet staunches bleed visually on WoundView while keeping bleedAmount intact in data
        bleed = safe_float(limb.get("bleedAmount"), 0.0, 0.0)
        if bleed > 1.0 and not has_tourniquet:
            bandaged = safe_float(limb.get("bandageSlowAmount"), 0.0) > 0.0
            if bleed > 20.0:
                base = "strongbleedbandaged.png" if bandaged else "strongbleed.png"
            elif bleed > 8.0:
                base = "bleedingbandaged.png" if bandaged else "bleeding.png"
            elif bleed > 3.75:
                base = "midbleedingbandaged.png" if bandaged else "midbleeding.png"
            else:
                base = "smallbleedingbandaged.png" if bandaged else "smallbleeding.png"
            bleed_col = _bleed_gradient_color(bleed)
            icons.append((base, bleed_col))

        inf = safe_float(limb.get("infectionAmount"), 0.0, 0.0)
        infected = safe_bool(limb.get("infected"))
        if inf >= 25.0 or infected:
            # game hides mild infection icons until >= 25% (unless revealed in-run via showInfection)
            it = min(1.0, inf / 100.0)
            inf_col = QColor(int(255 - 92 * it), int(255 * (1.0 - it)), int(255 - 73 * it), 255)
            icons.append(("infectionup.png" if infected else "infection.png", inf_col))

        # WoundView.cs never hides broken/materialloss under a splint (only bleed gets masked by TotalBleedAmount)
        if safe_bool(limb.get("broken")):
            ht = max(0.0, min(1.0, safe_float(limb.get("boneHealTimer"), 100.0) * 0.01))
            c = int(255 * (1.0 - ht))
            icons.append(("materialloss.png" if has_pros else "brokenbone.png", QColor(255, c, c, 255)))

        if safe_bool(limb.get("dislocated")):
            ht = max(0.0, min(1.0, safe_float(limb.get("dislocationTimer"), 100.0) * 0.01))
            c = int(255 * (1.0 - ht))
            icons.append(("bentlimb.png" if has_pros else "dislocatedbone_0.png", QColor(255, c, c, 255)))

        disinf_t = safe_float(limb.get("disinfectionTime"), 0.0)
        if disinf_t > 0.0:
            v = min(255, int((0.1 + disinf_t / 220.0) * 255))
            icons.append(("disinfected.png", QColor(v, v, v, 255)))

        if safe_int(limb.get("shrapnel"), 0) > 0:
            icons.append(("shrapnel.png", QColor(173, 106, 54, 255)))

        if chill_tint is not None:
            icons.append(("chilled.png", chill_tint))

        return icons

    def _content_bounds(self) -> tuple[float, float, float, float]:
        # virtual bounding box per species so dune's big ass head doesn't clip at the top
        min_x, max_x = 1e9, -1e9
        min_y, max_y = 1e9, -1e9
        for idx, vx, vy, mid_name, out_name, _ in _LIMB_LAYOUT:
            if idx == 0:
                mid_name, out_name = _SPECIES_HEADS.get(self.species, (mid_name, out_name))
            pm = get_paperdoll_pixmap(out_name)
            if pm.isNull():
                pm = get_paperdoll_pixmap(mid_name)
            if pm.isNull():
                continue
            vy_draw = (vy - 3.5) if (idx == 0 and self.species == 2) else ((vy + 1.0) if (idx == 0 and self.species == 1) else vy)
            hw, hh = pm.width() * 0.5, pm.height() * 0.5
            min_x = min(min_x, vx - hw)
            max_x = max(max_x, vx + hw)
            min_y = min(min_y, vy_draw - hh)
            max_y = max(max_y, vy_draw + hh)
        if min_x >= max_x or min_y >= max_y:
            return -120.0, 120.0, -110.0, 100.0
        pad = 6.0
        return min_x - pad, max_x + pad, min_y - pad, max_y + pad

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#141722"))
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)

        w, h = self.width(), self.height()
        min_x, max_x, min_y, max_y = self._content_bounds()
        box_w = max(1.0, max_x - min_x)
        box_h = max(1.0, max_y - min_y)
        scale = min(max(0.1, w - 12) / box_w, max(0.1, h - 12) / box_h)
        cx_origin = w * 0.5 - (min_x + max_x) * 0.5 * scale
        cy_origin = h * 0.5 - (min_y + max_y) * 0.5 * scale

        self._hit_rects.clear()
        centers: dict[int, tuple[float, float]] = {}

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

            part_scale = scale
            if idx == 0 and self.species == 2:
                vy_draw = vy - 3.5
            elif idx == 0 and self.species == 1:
                vy_draw = vy + 1.0
            else:
                vy_draw = vy

            jx, jy = 0.0, 0.0
            pain = safe_float(limb.get("pain"), 0.0, 0.0)
            muscle = safe_float(limb.get("muscleHealth"), 100.0, 0.0, 100.0)
            if not safe_bool(limb.get("dismembered")) and self.isVisible() and (pain > 10.0 or muscle < 10.0):
                # keep tremor subtle so limbs shiver under heavy pain instead of vibrating all over the canvas
                mag = max(
                    min(0.8, max(0.0, pain - 10.0) * 0.008),
                    0.45 if muscle < 10.0 else 0.0,
                ) * scale
                jx = random.uniform(-mag, mag)
                jy = random.uniform(-mag, mag)

            base_pm = pm_out if not pm_out.isNull() else pm_mid
            # snap edges from continuous float bounds so touching joints share exact integer pixels (no 1px slivers)
            def _edge_rect(pm: QPixmap) -> QRect:
                hw, hh = pm.width() * 0.5, pm.height() * 0.5
                x0 = round(cx_origin + (vx - hw) * part_scale + jx)
                x1 = round(cx_origin + (vx + hw) * part_scale + jx)
                y0 = round(cy_origin + (vy_draw - hh) * part_scale + jy)
                y1 = round(cy_origin + (vy_draw + hh) * part_scale + jy)
                return QRect(x0, y0, max(1, x1 - x0), max(1, y1 - y0))

            cx0 = cx_origin + vx * scale
            cy0 = cy_origin + vy_draw * scale
            centers[idx] = (cx0, cy0)
            cx = cx0 + jx
            cy = cy0 + jy
            rect = _edge_rect(base_pm)
            self._hit_rects[idx] = rect

            if not pm_out.isNull():
                painter.drawPixmap(rect, _tint_pixmap(pm_out, out_col))
            if not pm_mid.isNull():
                painter.drawPixmap(_edge_rect(pm_mid), _tint_pixmap(pm_mid, fill_col))

            tq_tint = self._tourniquet_tint(idx)
            if tq_tint is not None:
                pm_tq = get_wound_pixmap("tourniqueticon.png")
                if not pm_tq.isNull():
                    tq_w = max(4, round(pm_tq.width() * part_scale * 0.85))
                    tq_h = max(4, round(pm_tq.height() * part_scale * 0.85))
                    tjx, tjy = 0.0, 0.0
                    bleed = safe_float(limb.get("bleedAmount"), 0.0, 0.0)
                    if bleed > 1.0 and self.isVisible():
                        # tremble tourniquet when actively staunching a bleed
                        t_mag = min(1.0, 0.3 + bleed * 0.015) * scale
                        tjx = random.uniform(-t_mag, t_mag)
                        tjy = random.uniform(-t_mag, t_mag)
                    tq_rect = QRect(round(cx + tjx - tq_w * 0.5), round(cy + tjy - tq_h * 0.5), tq_w, tq_h)
                    painter.drawPixmap(tq_rect, _tint_pixmap_multiply(pm_tq, tq_tint))

            if self._has_splint(idx):
                pm_sp = get_wound_pixmap("splinticon.png")
                if not pm_sp.isNull():
                    sp_w = max(4, round(pm_sp.width() * part_scale * 0.90))
                    sp_h = max(4, round(pm_sp.height() * part_scale * 0.90))
                    sp_rect = QRect(round(cx - sp_w * 0.5), round(cy - sp_h * 0.5), sp_w, sp_h)
                    painter.drawPixmap(sp_rect, _tint_pixmap_multiply(pm_sp, QColor(255, 255, 255, 255)))

        # overlay vanilla WoundView status icons above all limbs (Unity +Y up > Qt -Y, bottom-left to top-right)
        for idx, (cx, cy) in centers.items():
            if idx >= len(self.limbs):
                continue
            has_tq = self._tourniquet_tint(idx) is not None
            has_sp = self._has_splint(idx)
            chill_tint = self._chilled_tint(idx)
            status_icons = self._collect_wound_icons(self.limbs[idx], has_tourniquet=has_tq, has_splint=has_sp, chill_tint=chill_tint)
            if not status_icons:
                continue
            lerp = self._lerp[idx] if idx < len(self._lerp) else 0.0
            spread = 18.0 * scale
            count = len(status_icons)
            zoom = 1.0 + 0.10 * lerp
            for m, (fname, tint) in enumerate(status_icons):
                pm = get_wound_pixmap(fname)
                if pm.isNull():
                    continue
                offset = (m * spread - (count - 1) * spread * 0.5) * (lerp * 0.85 + 0.15)
                iw = max(4, round(pm.width() * scale * zoom))
                ih = max(4, round(pm.height() * scale * zoom))
                ix = round(cx + offset - iw * 0.5)
                iy = round(cy - offset * 0.2 - ih * 0.5)
                painter.drawPixmap(QRect(ix, iy, iw, ih), _tint_pixmap_multiply(pm, tint))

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
            if 0 <= idx < len(self._flash):
                self._flash[idx] = max(self._flash[idx], 0.65)
            self.update()
        if 0 <= idx < len(self.limbs):
            limb = self.limbs[idx]
            name = LIMB_NAMES[idx] if idx < len(LIMB_NAMES) else f"Limb {idx}"
            skin = safe_float(limb.get("skinHealth"), 100.0)
            muscle = safe_float(limb.get("muscleHealth"), 100.0)
            has_pros = safe_bool((limb.get("prostheticInfo") or {}).get("hasProsthetic"))
            flags = []
            if safe_bool(limb.get("dismembered")):
                flags.append("Dismembered")
            if safe_bool(limb.get("broken")):
                brk_label = "Material Loss" if has_pros else "Broken"
                flags.append(f"{brk_label} (Splinted)" if self._has_splint(idx) else brk_label)
            elif self._has_splint(idx):
                flags.append("Splinted")
            if safe_bool(limb.get("dislocated")):
                flags.append("Bent Limb" if has_pros else "Dislocated")
            if safe_float(limb.get("bleedAmount"), 0.0) > 0:
                bleed_amt = safe_float(limb.get("bleedAmount"), 0.0)
                if self._tourniquet_tint(idx) is not None:
                    flags.append(f"Bleed {bleed_amt:.1f} [Staunched by TQ]")
                elif safe_float(limb.get("bandageSlowAmount"), 0.0) > 0.0:
                    flags.append(f"Bleed {bleed_amt:.1f} [Bandaged]")
                else:
                    flags.append(f"Bleed {bleed_amt:.1f}")
            elif safe_float(limb.get("bandageSlowAmount"), 0.0) > 0.0:
                flags.append("Bandaged")
            if safe_int(limb.get("shrapnel"), 0) > 0:
                flags.append(f"Shrapnel x{safe_int(limb.get('shrapnel'), 0)}")
            if self._chilled_tint(idx) is not None:
                flags.append("Chilled")
            if safe_bool(limb.get("infected")) or safe_float(limb.get("infectionAmount"), 0.0) >= 25.0:
                flags.append(f"Infected {safe_float(limb.get('infectionAmount'), 0.0):.0f}%")
            if has_pros:
                tip = f"{name} (Prosthetic)\nIntegrity (Muscle): {muscle:.1f}%"
            else:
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
