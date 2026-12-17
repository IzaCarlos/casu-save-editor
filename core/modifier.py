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
    default_battery_for_item,
    get_magazine_state,
    set_magazine_state,
    refill_magazine,
    get_gun_state,
    set_gun_state,
    refill_gun,
    WATER_COMP_KEY,
    BATTERY_COMP_KEY,
    PAINKILLERS_COMP_KEY,
    ANTIDEPRESSANTS_COMP_KEY,
    SLEEPING_PILLS_COMP_KEY,
    AMMO_COMP_KEY,
    GUN_COMP_KEY,
    SPLINT_COMP_KEY,
    CHILLED_COMP_KEY,
    analyze_item_hierarchy,
    WEAR_SLOT_DEFINITIONS,
)


def unmark_cheated(data: dict) -> None:
    data["cheatedSave"] = False


def reset_last_stand(data: dict) -> None:
    body = data.get("body", {})
    body.update({
        "triedRollingLastStand": False,
        "succesfullyRolledLastStand": False,
        "lastStandTime": -1000.0,
        "badSleepAmount": 0.0,
        "temporarySlowdown": 0.0,
        "slowdownAmount": 0.0,
    })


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
        "clawHealth": 100.0,
        "clawRegrowTime": 0.0,
        "badSleepAmount": 0.0,
        "temporarySlowdown": 0.0,
        "slowdownAmount": 0.0,
        "triedRollingLastStand": False,
        "succesfullyRolledLastStand": False,
        "lastStandTime": -1000.0,
    })

    # Clear meds / mindwipe in bodyComponents if present
    body_comps = data.get("bodyComponents", {})
    if PAINKILLERS_COMP_KEY in body_comps:
        body_comps[PAINKILLERS_COMP_KEY].update({
            "opiateAmount": 0.0,
            "opiateTolerance": 0.0,
            "opiateReception": 0.0,
            "actualOpiateReception": 0.0,
            "antagonistAmount": 0.0,
        })
    if ANTIDEPRESSANTS_COMP_KEY in body_comps:
        body_comps[ANTIDEPRESSANTS_COMP_KEY].update({"amount": 0.0, "currentAmount": 0.0})
    if SLEEPING_PILLS_COMP_KEY in body_comps:
        body_comps[SLEEPING_PILLS_COMP_KEY].update({"amount": 0.0})
    # MindwipeScript with active=False triggers WipeRoutine() on game load, so remove the component cleanly
    for k in [k for k in body_comps if "MindwipeScript" in str(k)]:
        body_comps.pop(k, None)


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
        "brainGrowSickness": 0.0,
        "caffeinated": 0.0,
    })
    body_comps = data.get("bodyComponents", {})
    if PAINKILLERS_COMP_KEY in body_comps:
        body_comps[PAINKILLERS_COMP_KEY].update({
            "opiateAmount": 0.0,
            "opiateReception": 0.0,
            "actualOpiateReception": 0.0,
        })
    if ANTIDEPRESSANTS_COMP_KEY in body_comps:
        body_comps[ANTIDEPRESSANTS_COMP_KEY].update({"amount": 0.0, "currentAmount": 0.0})
    if SLEEPING_PILLS_COMP_KEY in body_comps:
        body_comps[SLEEPING_PILLS_COMP_KEY].update({"amount": 0.0})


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

    # head (0) and thorax (1) can't take splints in-game
    if idx <= 1 or not splint_item:
        clear_limb_splints(limb_comps, [idx])
        if "splinted" in limbs[idx]:
            limbs[idx]["splinted"] = False
        return

    cond = max(0.01, min(1.0, float(condition)))
    # TODO: drain rate is hardcoded for vanilla splint vs carcasssplint, modded splints fall back to 0.015
    loss = 0.036 if splint_item == "carcasssplint" else 0.015
    if not isinstance(limb_comps[idx], dict):
        limb_comps[idx] = {}
    limb_comps[idx][SPLINT_COMP_KEY] = {
        "condition": cond,
        "conditionLossMinute": loss,
        "item": splint_item,
    }
    if "splinted" in limbs[idx]:
        # game mostly keys off SplintLimb presence on load and treats the bool as decorative, keep it synced anyway
        limbs[idx]["splinted"] = True
        # TODO: check if any modded splint leaves SplintLimb empty and relies purely on limbs[idx]["splinted"]


def get_limb_chilled(data: dict, idx: int) -> tuple[bool, float, float]:
    """Returns (is_chilled, time_left, max_time) from ChilledLimb component on limb idx."""
    limb_comps = data.get("limbComponents") or []
    if 0 <= idx < len(limb_comps) and isinstance(limb_comps[idx], dict):
        for k, v in limb_comps[idx].items():
            if "ChilledLimb" in str(k) and isinstance(v, dict):
                t_left = max(0.0, float(v.get("timeLeft", 0.0)))
                max_t = max(t_left, float(v.get("maxTime", max(60.0, t_left))))
                return (t_left > 0.0), t_left, max_t
    return False, 0.0, 60.0


def set_limb_chilled(
    data: dict, idx: int, chilled: bool, time_left: float = 60.0, max_time: float | None = None
) -> None:
    limbs = data.get("limbs") or []
    if not (0 <= idx < len(limbs)):
        return
    limb_comps = data.setdefault("limbComponents", [])
    while len(limb_comps) < len(limbs):
        limb_comps.append({})
    if not chilled or float(time_left) <= 0.0:
        _clear_limb_component(limb_comps, "ChilledLimb", [idx])
        return
    if not isinstance(limb_comps[idx], dict):
        limb_comps[idx] = {}
    t_left = max(0.1, float(time_left))
    m_time = max(t_left, float(max_time)) if max_time is not None else max(60.0, t_left)
    limb_comps[idx][CHILLED_COMP_KEY] = {"timeLeft": t_left, "maxTime": m_time}


def heal_limbs(data: dict) -> None:
    clear_limb_tourniquets(data.get("limbComponents"))
    clear_limb_splints(data.get("limbComponents"))
    _clear_limb_component(data.get("limbComponents"), "ChilledLimb")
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
    (3, 4, 5),     # right arm: upper > forearm > hand
    (6, 7, 8),     # left arm: upper > forearm > hand
    (9, 10, 11),   # right leg: thigh > crus > foot
    (12, 13, 14),  # left leg: thigh > crus > foot
)


def get_lower_limb_indices(idx: int) -> list[int]:
    # idx + distal child limbs (mirrors TourniquetScript.GetLowerLimbs)
    for chain in LIMB_CHAINS:
        if idx in chain:
            pos = chain.index(idx)
            return list(chain[pos:])
    return [idx]


def get_parent_limb_indices(idx: int) -> list[int]:
    # proximal parents down to idx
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
            # modded prosthetic: reuse old JSON stats since we don't know its prefab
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
        # attaching a prosthetic replaces dead/amputated segments so health isn't stuck at 0%
        if limb.get("skinHealth", 0.0) <= 0.0:
            limb["skinHealth"] = 100.0
        if limb.get("muscleHealth", 0.0) <= 0.0:
            limb["muscleHealth"] = 100.0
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
    # prosthetics cover the whole arm/leg chain; head/trunk (0..2) can't take them
    if idx <= 2 or not (0 <= idx < len(limbs)):
        return []
    chain = next((c for c in LIMB_CHAINS if idx in c), None)
    if chain is None:
        return []
    affected = [i for i in chain if 0 <= i < len(limbs)]
    for i in affected:
        set_limb_prosthetic(limbs[i], prosthetic_id)
    return affected


def apply_prosthetic_to_stump(limbs: list[dict], idx: int, prosthetic_id: str) -> list[int]:
    # attaches/removes on idx and distal segments only so intact upper arms/thighs stay natural (modded/partial prosthetics)
    if idx <= 2 or not (0 <= idx < len(limbs)):
        return []
    affected = [i for i in get_lower_limb_indices(idx) if 0 <= i < len(limbs)]
    for i in affected:
        set_limb_prosthetic(limbs[i], prosthetic_id)
    return affected


def set_limb_dismembered(limbs: list[dict], idx: int, dismembered: bool) -> list[int]:
    # cutting a parent cascades down the chain; restoring a child pulls parents back (0..2 locked)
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
    item_comps = data.get("itemComponents", [])
    for idx, item in enumerate(items):
        item["condition"] = 1.0
        comp_dict = item_comps[idx] if idx < len(item_comps) else {}
        item_id = item.get("id", "")
        if is_liquid_container(item_id, comp_dict):
            refill_liquid(item, comp_dict, preserve_contents=True)
        elif is_battery_item(item_id, comp_dict):
            bat_state = get_battery_state(item, comp_dict)
            bat_type = bat_state["battery_type"] or default_battery_for_item(item_id)
            set_battery_state(item, comp_dict, bat_type, 100.0, max_charge=bat_state.get("max_charge") or None)
        elif is_magazine_item(item_id, comp_dict):
            refill_magazine(item, comp_dict)
        elif is_gun_item(item_id, comp_dict):
            refill_gun(item, comp_dict)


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

    comp_dict = {}
    if is_liquid_container(item_id):
        if liquid_stack is not None:
            stack = liquid_stack
        else:
            stack = meta.get("defaultContents", [])
            if not stack:
                # TODO: modded liquid containers lack defaultContents/capacity in metadata; 100ml water is a guess
                def_liq = meta.get("defaultLiquid", "water")
                cap = float(meta.get("capacity", 100.0))
                stack = [{"liquidId": def_liq, "amount": cap}]
        set_liquid_stack(new_item, comp_dict, stack)
    elif is_battery_item(item_id):
        bat_type = battery_type if battery_type is not None else default_battery_for_item(item_id)
        set_battery_state(new_item, comp_dict, bat_type, condition * 100.0)
    elif is_magazine_item(item_id):
        refill_magazine(new_item, comp_dict)
        if ammo_rounds is not None:
            set_magazine_state(new_item, comp_dict, rounds=ammo_rounds)
    elif is_gun_item(item_id):
        refill_gun(new_item, comp_dict)
        if has_mag is not None or rounds_in_mag is not None or round_in_chamber != 0:
            gun_state = get_gun_state(new_item, comp_dict)
            hm = has_mag if has_mag is not None else gun_state["has_mag"]
            rm = rounds_in_mag if rounds_in_mag is not None else gun_state["rounds_in_mag"]
            set_gun_state(
                new_item,
                comp_dict,
                has_mag=hm,
                rounds_in_mag=rm,
                round_in_chamber=round_in_chamber,
                safe=False,
                racked=True,
            )

    data.setdefault("items", []).append(new_item)
    data.setdefault("itemComponents", []).append(comp_dict)
    normalize_item_indices(data)
    return new_item


def find_free_slot(items: list[dict]) -> int | None:
    used = {
        s for item in items
        if isinstance(item, dict)
        and isinstance((s := item.get("slot")), int)
        and not isinstance(s, bool)
        and s >= 0
    }
    for s in range(6):
        if s not in used:
            return s
    return None


def normalize_item_indices(data: dict) -> None:
    # keeps items & itemComponents in SaveSystem.SaveGame() serialization order
    items = data.get("items")
    if not isinstance(items, list) or len(items) <= 1:
        return
    item_comps = data.setdefault("itemComponents", [])
    while len(item_comps) < len(items):
        item_comps.append({})

    hierarchy = analyze_item_hierarchy(items)
    children_of: dict[int, list[int]] = {}
    held_roots: list[tuple[int, int]] = []
    worn_roots: list[tuple[int, str]] = []
    orphans: list[int] = []

    for node in hierarchy:
        idx = node["index"]
        if node["is_orphan"]:
            orphans.append(idx)
        elif node["depth"] > 0 and node["parent_idx"] is not None:
            children_of.setdefault(node["parent_idx"], []).append(idx)
        elif node["slot"] >= 0:
            held_roots.append((node["slot"], idx))
        else:
            worn_roots.append((idx, str(node.get("wearSlot") or "")))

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
        data["itemComponents"] = [item_comps[i] for i in order]


def remove_item(data: dict, index: int) -> bool:
    items = data.get("items", [])
    item_comps = data.get("itemComponents", [])
    if 0 <= index < len(items):
        items.pop(index)
        if index < len(item_comps):
            item_comps.pop(index)
        return True
    return False
