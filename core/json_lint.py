import json
import re


def _reject_nonfinite(token: str):
    # python's json module accepts NaN/Infinity by default, but unity does not like them
    raise ValueError(f"Non-standard JSON constant '{token}' is not allowed")


def _find_key_line(lines: list[str], key: str) -> int:
    # TODO: resolve exact line numbers for array entries like items[idx] instead of jumping to array top
    pat = re.compile(rf'"{re.escape(key)}"\s*:')
    for line_no, line in enumerate(lines, 1):
        if pat.search(line):
            return line_no
    return 1


def lint_save_json(text: str) -> list[dict]:
    # basic syntax + structural sanity checks before overwriting active save dict
    stripped = text.strip()
    if not stripped:
        return [{"level": "error", "line": 1, "col": 1, "message": "JSON document is empty."}]

    try:
        parsed = json.loads(stripped, parse_constant=_reject_nonfinite)
    except json.JSONDecodeError as e:
        return [{"level": "error", "line": max(1, e.lineno), "col": max(1, e.colno), "message": f"Syntax error: {e.msg}"}]
    except ValueError as e:
        return [{"level": "error", "line": 1, "col": 1, "message": f"Syntax error: {e}"}]

    if not isinstance(parsed, dict):
        return [{"level": "error", "line": 1, "col": 1, "message": "Root JSON value must be an object ({ ... })."}]

    issues: list[dict] = []
    lines = text.splitlines()

    if "body" not in parsed or not isinstance(parsed["body"], dict):
        issues.append({"level": "error", "line": _find_key_line(lines, "body"), "col": 1, "message": "Missing or invalid 'body' object."})

    limbs = parsed.get("limbs")
    if not isinstance(limbs, list):
        issues.append({"level": "error", "line": _find_key_line(lines, "limbs"), "col": 1, "message": "Missing or invalid 'limbs' array."})
    else:
        if len(limbs) != 15:
            issues.append({"level": "warning", "line": _find_key_line(lines, "limbs"), "col": 1, "message": f"'limbs' has {len(limbs)} entries (expected 15)."})
        for idx, limb in enumerate(limbs):
            if not isinstance(limb, dict):
                issues.append({"level": "error", "line": _find_key_line(lines, "limbs"), "col": 1, "message": f"limbs[{idx}] must be an object."})
                break

    items = parsed.get("items")
    comps = parsed.get("itemComponents")
    if not isinstance(items, list):
        issues.append({"level": "error", "line": _find_key_line(lines, "items"), "col": 1, "message": "Missing or invalid 'items' array."})
    if not isinstance(comps, list):
        issues.append({"level": "error", "line": _find_key_line(lines, "itemComponents"), "col": 1, "message": "Missing or invalid 'itemComponents' array."})
    if isinstance(items, list) and isinstance(comps, list) and len(items) != len(comps):
        issues.append({
            "level": "warning",
            "line": _find_key_line(lines, "itemComponents"),
            "col": 1,
            "message": f"'items' ({len(items)}) and 'itemComponents' ({len(comps)}) lengths do not match.",
        })

    if isinstance(items, list):
        item_line = _find_key_line(lines, "items")
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                issues.append({"level": "error", "line": item_line, "col": 1, "message": f"items[{idx}] must be an object."})
                continue
            if not str(item.get("id") or "").strip():
                issues.append({"level": "error", "line": item_line, "col": 1, "message": f"items[{idx}] is missing a non-empty 'id'."})
            slot = item.get("slot", -1)
            wear = item.get("wearSlot")
            if isinstance(slot, int) and slot < 0 and not wear:
                issues.append({"level": "warning", "line": item_line, "col": 1, "message": f"items[{idx}] ('{item.get('id', '?')}') has slot < 0 and no wearSlot (orphan)."})

    run_settings = parsed.get("runSettings")
    if run_settings is not None:
        rs_line = _find_key_line(lines, "runSettings")
        if not isinstance(run_settings, list):
            issues.append({"level": "error", "line": rs_line, "col": 1, "message": "'runSettings' must be an array of {Item1, Item2} objects."})
        else:
            for idx, entry in enumerate(run_settings):
                if not isinstance(entry, dict) or "Item1" not in entry or "Item2" not in entry:
                    issues.append({"level": "warning", "line": rs_line, "col": 1, "message": f"runSettings[{idx}] is missing 'Item1' or 'Item2'."})
                    break

    return issues
