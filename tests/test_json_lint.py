from core.json_lint import lint_save_json


def test_lint_save_json_syntax_and_schema():
    # Empty
    res_empty = lint_save_json("")
    assert res_empty[0]["level"] == "error"

    # Syntax error captures line number
    bad_json = '{\n  "body": {},\n  "limbs": [\n}'
    res_syn = lint_save_json(bad_json)
    assert res_syn[0]["level"] == "error"
    assert res_syn[0]["line"] >= 3

    # Non-finite constant rejected
    nan_json = '{"body": {"hp": NaN}, "limbs": [], "items": [], "itemComponents": []}'
    res_nan = lint_save_json(nan_json)
    assert res_nan[0]["level"] == "error"

    # Warnings on schema mismatches (limb count / items vs comps length / orphan)
    warn_json = '{"body": {}, "limbs": [{}], "items": [{"id": "foliage", "slot": -1}], "itemComponents": []}'
    res_warn = lint_save_json(warn_json)
    assert any(i["level"] == "warning" and "limbs" in i["message"] for i in res_warn)
    assert any(i["level"] == "warning" and "lengths do not match" in i["message"] for i in res_warn)

    # Clean valid minimal save (15 limbs, matched items & components)
    import json
    valid = {
        "body": {},
        "limbs": [{} for _ in range(15)],
        "items": [{"id": "foliage", "slot": 0}],
        "itemComponents": [{}],
        "runSettings": [{"Item1": "unchipped", "Item2": False}],
    }
    assert lint_save_json(json.dumps(valid)) == []
