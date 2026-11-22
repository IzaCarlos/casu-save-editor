from core.item_meta import (
    is_liquid_container,
    is_battery_item,
    is_magazine_item,
    is_gun_item,
    refill_liquid,
    set_liquid_stack,
    get_item_meta,
    get_battery_state,
    set_battery_state,
    get_magazine_state,
    set_magazine_state,
    refill_magazine,
    get_gun_state,
    set_gun_state,
    refill_gun,
    WATER_COMP_KEY,
    BATTERY_COMP_KEY,
    PAINKILLERS_COMP_KEY,
    AMMO_COMP_KEY,
    GUN_COMP_KEY,
    SPLINT_COMP_KEY,
    analyze_item_hierarchy,
    WEAR_SLOT_DEFINITIONS,
)


def unmark_cheated(data: dict) -> None:
    data["cheatedSave"] = False


def heal_player(data: dict) -> None:
    body = data.get("body", {})
    body.update({
        "bloodOxygen": 100.0,
        "bloodVolume": 100.0,
        "heartRate": 80.0,
        "respiratoryRate": 100.0,
        "bloodPressure": 120.0,
        "bloodVesselSize": 1.0,
        "fibrillationProgress": 0.0,
        "fibrillationForced": False,
        "bloodViscosity": 0.0,
        "adrenaline": 0.0,
        "curAdrenaline": 0.0,
        "happiness": 100.0,
        "hunger": 100.0,
        "thirst": 100.0,
        "stamina": 100.0,
        "energy": 100.0,
        "brainHealth": 100.0,
        "consciousness": 100.0,
        "shock": 0.0,
        "temperature": 36.6,
        "sicknessAmount": 0.0,
        "septicShock": 0.0,
        "disfigured": False,
        "eyeGone": False,
        "bothEyesGone": False,
        "radiationSickness": 0.0,
        "hearingLoss": 0.0,
        "internalBleeding": 0.0,
        "hemothorax": 0.0,
        "painShock": 0.0,
        "traumaAmount": 0.0,
        "wetness": 0.0,
        "snowAmount": 0.0,
        "dirtyness": 0.0,
        "brainGrowSickness": 0.0,
        "hasPulmonaryEmbolism": False,
        "strokeAmount": 0.0,
        "venomTotal": 0.0,
        "venomCurrent": 0.0,
        "venomFake": 0.0,
    })

    # Clear Painkillers / opiate toxicity in bodyComponents
    body_comps = data.get("bodyComponents", {})
    if PAINKILLERS_COMP_KEY in body_comps:
        body_comps[PAINKILLERS_COMP_KEY].update({
            "opiateAmount": 0.0,
            "opiateTolerance": 0.0,
            "opiateReception": 0.0,
            "actualOpiateReception": 0.0,
            "antagonistAmount": 0.0,
        })


def clear_toxins_and_rads(data: dict) -> None:
    body = data.get("body", {})
    body.update({
        "venomTotal": 0.0,
        "venomCurrent": 0.0,
        "venomFake": 0.0,
        "radiationSickness": 0.0,
        "sicknessAmount": 0.0,
        "septicShock": 0.0,
        "internalBleeding": 0.0,
        "hemothorax": 0.0,
    })
    body_comps = data.get("bodyComponents", {})
    if PAINKILLERS_COMP_KEY in body_comps:
        body_comps[PAINKILLERS_COMP_KEY].update({
            "opiateAmount": 0.0,
            "opiateReception": 0.0,
            "actualOpiateReception": 0.0,
        })


def _clear_limb_component(limb_comps: list, name_substr: str, indices: list[int] | None = None) -> None:
    if not isinstance(limb_comps, list):
        return
    targets = indices if indices is not None else range(len(limb_comps))
    for i in targets:
        if 0 <= i < len(limb_comps) and isinstance(limb_comps[i], dict):
            for k in [k for k in limb_comps[i] if name_substr in str(k)]:
                limb_comps[i].pop(k, None)


def clear_limb_tourniquets(limb_comps: list, indices: list[int] | None = None) -> None:
    _clear_limb_component(limb_comps, "TourniquetScript", indices)


def clear_limb_splints(limb_comps: list, indices: list[int] | None = None) -> None:
    _clear_limb_component(limb_comps, "SplintLimb", indices)


def get_limb_splint(data: dict, idx: int) -> tuple[str, float]:
    """Returns (item_id, condition) from SplintLimb component on limb idx, or ('', 1.0)."""
    limb_comps = data.get("limbComponents") or []
    if 0 <= idx < len(limb_comps) and isinstance(limb_comps[idx], dict):
        for k, v in limb_comps[idx].items():
            if "SplintLimb" in str(k) and isinstance(v, dict):
                return str(v.get("item") or "splint"), max(0.01, min(1.0, float(v.get("condition", 1.0))))
    limbs = data.get("limbs") or []
    if 0 <= idx < len(limbs) and limbs[idx].get("splinted"):
        return "splint", 1.0
    return "", 1.0


def set_limb_splint(data: dict, idx: int, splint_item: str, condition: float = 1.0) -> None:
    """Attaches or removes real SplintLimb component so game loads/removes splint or carcasssplint properly."""
    limbs = data.get("limbs") or []
    if not (0 <= idx < len(limbs)):
        return
    splint_item = (splint_item or "").strip()
    limb_comps = data.setdefault("limbComponents", [])
    while len(limb_comps) < len(limbs):
        limb_comps.append({})

    # Game forbids SplintLimb on Head (0) or Thorax/vital (1)
    if idx <= 1 or not splint_item:
        clear_limb_splints(limb_comps, [idx])
        if "splinted" in limbs[idx]:
            limbs[idx]["splinted"] = False
        return

    cond = max(0.01, min(1.0, float(condition)))
    loss = 0.036 if splint_item == "carcasssplint" else 0.015
    if not isinstance(limb_comps[idx], dict):
        limb_comps[idx] = {}
    limb_comps[idx][SPLINT_COMP_KEY] = {
        "condition": cond,
        "conditionLossMinute": loss,
        "item": splint_item,
    }
    if "splinted" in limbs[idx]:
        limbs[idx]["splinted"] = True


def heal_limbs(data: dict) -> None:
    clear_limb_tourniquets(data.get("limbComponents"))
    clear_limb_splints(data.get("limbComponents"))
    for limb in data.get("limbs", []):
        limb.update({
            "skinHealth": 100.0,
            "muscleHealth": 100.0,
            "dislocated": False,
            "broken": False,
            "splinted": False,
            "infected": False,
            "infectionAmount": 0.0,
            "pain": 0.0,
            "bleedAmount": 0.0,
            "dislocationTimer": 0.0,
            "boneHealTimer": 0.0,
            "blockedBleeding": False,
            "shrapnel": 0,
            "furBloodAmount": 0.0,
            "disinfectionTime": 0.0,
            "bandageSlowAmount": 0.0,
            "skinHealAmount": 0.0,
            "dismembered": False,
        })


LIMB_CHAINS = (
    (3, 4, 5),     # Right arm: upper arm -> forearm -> hand
    (6, 7, 8),     # Left arm: upper arm -> forearm -> hand
    (9, 10, 11),   # Right leg: thigh -> crus -> foot
    (12, 13, 14),  # Left leg: thigh -> crus -> foot
)


def get_lower_limb_indices(idx: int) -> list[int]:
    """Returns idx and all distal child limbs in its chain (matches TourniquetScript.GetLowerLimbs)."""
    for chain in LIMB_CHAINS:
        if idx in chain:
            pos = chain.index(idx)
            return list(chain[pos:])
    return [idx]


def get_parent_limb_indices(idx: int) -> list[int]:
    """Returns proximal parent limbs up to idx (inclusive)."""
    for chain in LIMB_CHAINS:
        if idx in chain:
            pos = chain.index(idx)
            return list(chain[:pos + 1])
    return [idx]


_PROSTHETIC_PRESETS = {
    "peglimb": (-0.55, -0.1, "woodscraps", "Sprites/peglimboverlay", 10, 0.412, 0.231, 0.174),
    "steelprosthesis": (0.0, 0.2, "scrapmetal", "Sprites/steelprosthesisoverlay", 15, 0.5, 0.5, 0.5),
    "peo": (0.25, 0.6, "titaniumsheet", "Sprites/peooverlay", 20, 0.361, 0.729, 0.729),
}


def set_limb_prosthetic(limb: dict, prosthetic_id: str) -> None:
    prosthetic_id = prosthetic_id.strip() if prosthetic_id else ""
    prev = limb.get("prostheticInfo")
    if not isinstance(prev, dict):
        prev = {}
    if prosthetic_id:
        if prosthetic_id in _PROSTHETIC_PRESETS:
            force, armor, destroy_id, app_path, holes, r, g, b = _PROSTHETIC_PRESETS[prosthetic_id]
        else:
            force = float(prev.get("forceChange", 0.2))
            armor = float(prev.get("armorChange", 0.0))
            destroy_id = prosthetic_id
            app_path = str(prev.get("appearancePath", ""))
            holes = int(prev.get("maxHoles", 0))
            r = float(prev.get("r", 0.0))
            g = float(prev.get("g", 0.0))
            b = float(prev.get("b", 0.0))
        limb["prostheticInfo"] = {
            "hasProsthetic": True,
            "itemId": prosthetic_id,
            "forceChange": force,
            "armorChange": armor,
            "destroyItem": destroy_id,
            "appearancePath": app_path,
            "maxHoles": holes,
            "r": r,
            "g": g,
            "b": b,
        }
        limb["dismembered"] = False
        limb["bleedAmount"] = 0.0
    else:
        limb["prostheticInfo"] = {
            "hasProsthetic": False,
            "itemId": "",
            "forceChange": 0.0,
            "armorChange": 0.0,
            "destroyItem": "",
            "appearancePath": "",
            "maxHoles": 0,
            "r": 0.0,
            "g": 0.0,
            "b": 0.0,
        }


def apply_prosthetic_to_limb(limbs: list[dict], idx: int, prosthetic_id: str) -> list[int]:
    """Attaches or removes a prosthetic across the whole arm/leg chain (trunk/head 0..2 cannot have prosthetics)."""
    if idx <= 2 or not (0 <= idx < len(limbs)):
        return []
    chain = next((c for c in LIMB_CHAINS if idx in c), None)
    if chain is None:
        return []
    affected = [i for i in chain if 0 <= i < len(limbs)]
    for i in affected:
        set_limb_prosthetic(limbs[i], prosthetic_id)
    return affected


def set_limb_dismembered(limbs: list[dict], idx: int, dismembered: bool) -> list[int]:
    """Amputates idx and all distal child limbs (head/thorax/abdomen 0..2 cannot be dismembered)."""
    if not (0 <= idx < len(limbs)):
        return []
    if idx <= 2:
        limbs[idx]["dismembered"] = False
        return []
    if dismembered:
        affected = [i for i in get_lower_limb_indices(idx) if 0 <= i < len(limbs)]
        for i in affected:
            limb = limbs[i]
            limb["dismembered"] = True
            set_limb_prosthetic(limb, "")
            if i != idx:
                limb["infected"] = False
                limb["infectionAmount"] = 0.0
                limb["muscleHealth"] = 0.0
                limb["skinHealth"] = 0.0
                limb["bleedAmount"] = 0.0
        return affected
    # Reattaching a distal limb also reattaches any dismembered parent limbs above it
    affected = [i for i in get_parent_limb_indices(idx) if 0 <= i < len(limbs)]
    for i in affected:
        limbs[i]["dismembered"] = False
        if limbs[i].get("skinHealth", 0.0) <= 0.0:
            limbs[i]["skinHealth"] = 100.0
        if limbs[i].get("muscleHealth", 0.0) <= 0.0:
            limbs[i]["muscleHealth"] = 100.0
    return affected


def full_heal_everything(data: dict) -> None:
    heal_player(data)
    heal_limbs(data)


def repair_all_items(data: dict) -> None:
    items = data.get("items", [])
    comps = data.get("itemComponents", [])
    for i, item in enumerate(items):
        item["condition"] = 1.0
        comp = comps[i] if i < len(comps) else {}
        item_id = item.get("id", "")
        if is_liquid_container(item_id, comp):
            refill_liquid(item, comp)
        elif is_battery_item(item_id, comp):
            b_state = get_battery_state(item, comp)
            b_type = b_state["battery_type"] or ("largebattery" if item_id == "gravbag" else "mediumbattery")
            set_battery_state(item, comp, b_type, 100.0)
        elif is_magazine_item(item_id, comp):
            refill_magazine(item, comp)
        elif is_gun_item(item_id, comp):
            refill_gun(item, comp)


def add_item(
    data: dict,
    item_id: str,
    condition: float = 1.0,
    slot: int = 0,
    wear_slot: str | None = None,
    label: str = "",
    swatch: int = 0,
    liquid_stack: list[dict] | None = None,
    battery_type: str | None = None,
    ammo_rounds: int | None = None,
    has_mag: bool | None = None,
    rounds_in_mag: int | None = None,
    round_in_chamber: int = 0,
) -> dict:
    meta = get_item_meta(item_id)
    new_item = {
        "id": item_id,
        "condition": float(condition),
        "slot": slot,
        "wearSlot": wear_slot,
        "favourited": False,
        "label": label,
        "swatch": swatch,
    }

    comp = {}
    if is_liquid_container(item_id):
        if liquid_stack is not None:
            stack = liquid_stack
        else:
            stack = meta.get("defaultContents", [])
            if not stack:
                def_liq = meta.get("defaultLiquid", "water")
                cap = float(meta.get("capacity", 100.0))
                stack = [{"liquidId": def_liq, "amount": cap}]
        set_liquid_stack(new_item, comp, stack)
    elif is_battery_item(item_id):
        b_type = battery_type if battery_type is not None else ("largebattery" if item_id == "gravbag" else "mediumbattery")
        set_battery_state(new_item, comp, b_type, condition * 100.0)
    elif is_magazine_item(item_id):
        refill_magazine(new_item, comp)
        if ammo_rounds is not None:
            set_magazine_state(new_item, comp, rounds=ammo_rounds)
    elif is_gun_item(item_id):
        refill_gun(new_item, comp)
        if has_mag is not None or rounds_in_mag is not None or round_in_chamber != 0:
            gstate = get_gun_state(new_item, comp)
            hm = has_mag if has_mag is not None else gstate["has_mag"]
            rm = rounds_in_mag if rounds_in_mag is not None else gstate["rounds_in_mag"]
            set_gun_state(
                new_item,
                comp,
                has_mag=hm,
                rounds_in_mag=rm,
                round_in_chamber=round_in_chamber,
                safe=False,
                racked=True,
            )

    data.setdefault("items", []).append(new_item)
    data.setdefault("itemComponents", []).append(comp)
    normalize_item_indices(data)
    return new_item


def find_free_slot(items: list[dict]) -> int | None:
    used = {
        s for it in items
        if isinstance(it, dict)
        and isinstance((s := it.get("slot")), int)
        and not isinstance(s, bool)
        and s >= 0
    }
    for s in range(6):
        if s not in used:
            return s
    return None


def normalize_item_indices(data: dict) -> None:
    """Reorders items & itemComponents into canonical SaveSystem.SaveGame() order."""
    items = data.get("items")
    if not isinstance(items, list) or len(items) <= 1:
        return
    comps = data.setdefault("itemComponents", [])
    while len(comps) < len(items):
        comps.append({})

    hierarchy = analyze_item_hierarchy(items)
    children_of: dict[int, list[int]] = {}
    held_roots: list[tuple[int, int]] = []
    worn_roots: list[tuple[int, str]] = []
    orphans: list[int] = []

    for h in hierarchy:
        idx = h["index"]
        if h["is_orphan"]:
            orphans.append(idx)
        elif h["depth"] > 0 and h["parent_idx"] is not None:
            children_of.setdefault(h["parent_idx"], []).append(idx)
        elif h["slot"] >= 0:
            held_roots.append((h["slot"], idx))
        else:
            worn_roots.append((idx, str(h.get("wearSlot") or "")))

    held_roots.sort(key=lambda pair: (pair[0], pair[1]))
    wear_rank = {w: i for i, (_, w) in enumerate(WEAR_SLOT_DEFINITIONS)}
    worn_roots.sort(key=lambda pair: (wear_rank.get(pair[1], 999), pair[0]))

    order: list[int] = []
    for _, root_idx in held_roots:
        order.append(root_idx)
        order.extend(children_of.get(root_idx, []))
    for root_idx, _ in worn_roots:
        order.append(root_idx)
        order.extend(children_of.get(root_idx, []))
    order.extend(orphans)

    if len(order) == len(items):
        data["items"] = [items[i] for i in order]
        data["itemComponents"] = [comps[i] for i in order]


def remove_item(data: dict, index: int) -> bool:
    items = data.get("items", [])
    comps = data.get("itemComponents", [])
    if 0 <= index < len(items):
        items.pop(index)
        if index < len(comps):
            comps.pop(index)
        return True
    return False
