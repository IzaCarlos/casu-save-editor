from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
)

from core.constants import safe_int
from core.item_meta import (
    SLOT_NAMES,
    WEAR_SLOT_DEFINITIONS,
    analyze_item_hierarchy,
    get_orphaned_indices,
    is_wearable_in_slot,
)
from core.modifier import find_free_slot, normalize_item_indices, remove_item
from gui.widgets import NoWheelComboBox


def format_orphan_summary(data: dict, orphan_indices: list[int], limit: int = 8) -> str:
    items = (data or {}).get("items") or []
    hierarchy = analyze_item_hierarchy(items)
    lines = []
    for idx in orphan_indices[:limit]:
        if not (0 <= idx < len(items)):
            continue
        item = items[idx]
        reason = hierarchy[idx]["location_label"] if idx < len(hierarchy) else "Orphaned"
        lines.append(f"  - [{idx}] {item.get('id', '?')} ({reason})")
    if len(orphan_indices) > limit:
        lines.append(f"  ...and {len(orphan_indices) - limit} more")
    return "\n".join(lines)


def _move_items_after_container(data: dict, moved_objs: list[dict], container_obj: dict) -> None:
    # place orphaned items immediately after their target container before normalizing,
    # otherwise an earlier orphan index steals the root slot on normalize/reload
    items = data.get("items") or []
    item_comps = data.setdefault("itemComponents", [])
    while len(item_comps) < len(items):
        item_comps.append({})

    target_slot = container_obj.get("slot", -1)
    target_wear = container_obj.get("wearSlot")
    pairs = []
    for obj in list(moved_objs):
        idx = next((i for i, x in enumerate(items) if x is obj), -1)
        if idx >= 0:
            pairs.append((idx, obj))
    pairs.sort(key=lambda pair: pair[0], reverse=True)

    popped = []
    for idx, obj in pairs:
        obj["slot"] = target_slot
        obj["wearSlot"] = target_wear
        items.pop(idx)
        comp = item_comps.pop(idx) if idx < len(item_comps) else {}
        popped.append((obj, comp))

    c_idx = next((i for i, x in enumerate(items) if x is container_obj), -1)
    insert_at = (c_idx + 1) if c_idx >= 0 else len(items)
    for obj, comp in reversed(popped):
        items.insert(insert_at, obj)
        item_comps.insert(insert_at, comp)
        insert_at += 1


def build_safe_orphan_destinations(data: dict, orphan_indices: list[int]) -> list[dict]:
    items = (data or {}).get("items") or []
    hierarchy = analyze_item_hierarchy(items)
    orphan_set = set(orphan_indices)
    orphan_items = [items[i] for i in orphan_indices if 0 <= i < len(items)]

    occupied_slots = {
        h["slot"] for h in hierarchy
        if not h["is_orphan"] and h["depth"] == 0 and h["slot"] >= 0 and h["index"] not in orphan_set
    }
    occupied_wears = {
        h["wearSlot"] for h in hierarchy
        if not h["is_orphan"] and h["depth"] == 0 and h["wearSlot"] and h["index"] not in orphan_set
    }

    containers = [
        h for h in hierarchy
        if h["is_container"] and not h["is_orphan"] and h["index"] not in orphan_set
    ]
    free_slots = [s for s in range(6) if s not in occupied_slots]

    destinations: list[dict] = []
    if containers or free_slots or any(not h["wearSlot"] for h in hierarchy):
        destinations.append({
            "mode": "auto",
            "label": "Auto-fix: Distribute into Free Slots & Containers (Safe)",
        })

    for node in containers:
        idx = node["index"]
        name = node["item_id"]
        slot = node["slot"]
        wear = node["wearSlot"]
        if slot >= 0:
            slot_lbl = SLOT_NAMES.get(slot, f"Slot {slot}")
            lbl = f"Inside {name} ({slot_lbl})"
        else:
            lbl = f"Inside {name} (Worn: {wear})"
        destinations.append({
            "mode": "container",
            "container_idx": idx,
            "slot": slot,
            "wearSlot": wear,
            "label": lbl,
        })

    for s in free_slots:
        destinations.append({
            "mode": "root_slot",
            "slot": s,
            "wearSlot": None,
            "label": f"{SLOT_NAMES.get(s, f'Slot {s}')} (Free)",
        })

    # only offer empty wear slots that every selected orphan can legally occupy
    if orphan_items:
        for wear_lbl, wear_id in WEAR_SLOT_DEFINITIONS:
            if wear_id in occupied_wears:
                continue
            if all(is_wearable_in_slot(str(it.get("id") or ""), wear_id, is_root=True) for it in orphan_items):
                destinations.append({
                    "mode": "root_wear",
                    "slot": -1,
                    "wearSlot": wear_id,
                    "label": f"{wear_lbl} (Free)",
                })

    return destinations


def apply_orphan_destination(data: dict, orphan_indices: list[int], dest: dict) -> list[int]:
    """Places orphaned items into dest without creating fresh orphans. Returns still-orphaned indices."""
    items = (data or {}).get("items") or []
    orphan_objs = [items[i] for i in orphan_indices if 0 <= i < len(items)]
    if not orphan_objs:
        return []

    mode = dest.get("mode")
    if mode == "container":
        c_idx = safe_int(dest.get("container_idx"), -1, -1)
        if 0 <= c_idx < len(items):
            _move_items_after_container(data, orphan_objs, items[c_idx])
    elif mode == "root_wear":
        first = orphan_objs[0]
        first["slot"] = -1
        first["wearSlot"] = dest.get("wearSlot")
        # spill extras so putting >1 non-container in the same wear slot never re-orphans them
        if len(orphan_objs) > 1:
            _distribute_remaining_orphans(data, orphan_objs[1:])
    elif mode == "root_slot":
        first = orphan_objs[0]
        first["slot"] = dest.get("slot", 0)
        first["wearSlot"] = None
        if len(orphan_objs) > 1:
            _distribute_remaining_orphans(data, orphan_objs[1:])
    else:
        _distribute_remaining_orphans(data, orphan_objs)

    normalize_item_indices(data)
    return get_orphaned_indices(data.get("items") or [])


def _distribute_remaining_orphans(data: dict, orphan_objs: list[dict]) -> None:
    items = data.get("items") or []
    pending = list(orphan_objs)

    # 1. prefer placing wearable items in their own free wearSlot or free held slots 0..5 first
    for obj in list(pending):
        free_slot = find_free_slot(items)
        if free_slot is not None:
            obj["slot"] = free_slot
            obj["wearSlot"] = None
            pending.remove(obj)

    if not pending:
        return

    # 2. spill overflow into the first valid non-orphan storage container
    hierarchy = analyze_item_hierarchy(items)
    container_obj = next(
        (items[h["index"]] for h in hierarchy if h["is_container"] and not h["is_orphan"] and items[h["index"]] not in pending),
        None,
    )
    if container_obj is not None:
        _move_items_after_container(data, pending, container_obj)
        return

    # 3. last resort: try empty legal wearSlots (for wearables / modded gear)
    occupied_wears = {
        h["wearSlot"] for h in hierarchy
        if not h["is_orphan"] and h["depth"] == 0 and h["wearSlot"] and items[h["index"]] not in pending
    }
    for obj in list(pending):
        item_id = str(obj.get("id") or "")
        for _, wear_id in WEAR_SLOT_DEFINITIONS:
            if wear_id not in occupied_wears and is_wearable_in_slot(item_id, wear_id, is_root=True):
                obj["slot"] = -1
                obj["wearSlot"] = wear_id
                occupied_wears.add(wear_id)
                pending.remove(obj)
                break


class OrphanFixDialog(QDialog):
    def __init__(self, parent, data: dict, orphan_indices: list[int]):
        super().__init__(parent)
        self.data = data
        self.orphan_indices = orphan_indices
        self.remaining_orphans: list[int] = list(orphan_indices)
        self.destinations = build_safe_orphan_destinations(data, orphan_indices)

        self.setWindowTitle("Fix Orphaned Items")
        layout = QVBoxLayout(self)

        names_str = format_orphan_summary(data, orphan_indices)
        layout.addWidget(QLabel(
            f"The following {len(orphan_indices)} item(s) have invalid slots or missing containers:\n{names_str}\n"
        ))

        if self.destinations:
            layout.addWidget(QLabel("Select a valid destination (additional items spill safely to free slots / containers):"))
            self.combo_dest = NoWheelComboBox()
            for dest in self.destinations:
                self.combo_dest.addItem(dest["label"])
            layout.addWidget(self.combo_dest)
        else:
            self.combo_dest = None
            layout.addWidget(QLabel(
                "No free held slots, legal empty wear slots, or storage containers are available.\n"
                "Delete orphaned items or clear space in your inventory."
            ))

        btn_box = QHBoxLayout()
        if self.destinations:
            self.btn_move = QPushButton("Fix / Move All")
            self.btn_move.setStyleSheet("background-color: #059669; color: white; font-weight: 600;")
            self.btn_move.clicked.connect(self._on_move)
            btn_box.addWidget(self.btn_move)

        self.btn_del = QPushButton("Delete All Orphaned Items")
        self.btn_del.setStyleSheet("background-color: #b91c1c; color: white;")
        self.btn_del.clicked.connect(self._on_delete)
        btn_box.addWidget(self.btn_del)

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.clicked.connect(self.reject)
        btn_box.addWidget(self.btn_cancel)
        layout.addLayout(btn_box)

    def _on_move(self):
        if self.combo_dest is None:
            return
        idx = self.combo_dest.currentIndex()
        if 0 <= idx < len(self.destinations):
            self.remaining_orphans = apply_orphan_destination(self.data, self.orphan_indices, self.destinations[idx])
        self.accept()

    def _on_delete(self):
        for o_idx in sorted(self.orphan_indices, reverse=True):
            remove_item(self.data, o_idx)
        self.remaining_orphans = get_orphaned_indices(self.data.get("items") or [])
        self.accept()
