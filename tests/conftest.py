import pytest


@pytest.fixture
def sample_save_data():
    return {
        "body": {
            "bloodOxygen": 40.0,
            "bloodVolume": 60.0,
            "hunger": 20.0,
            "thirst": 10.0,
            "shock": 50.0,
            "skills": {"STR": 10, "RES": 10, "INT": 10},
        },
        "limbs": [
            {
                "skinHealth": 50.0,
                "muscleHealth": 40.0,
                "broken": True,
                "dislocated": False,
                "bleedAmount": 10.0,
                "pain": 15.0,
                "dismembered": False,
                "shrapnel": 0,
            }
        ],
        "items": [
            {"id": "splint", "condition": 0.5, "slot": 0, "wearSlot": None, "favourited": False, "label": "", "swatch": 0}
        ],
        "itemComponents": [{}],
        "biome": 3,
        "cheatedSave": True,
    }
