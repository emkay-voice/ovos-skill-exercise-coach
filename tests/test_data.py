"""The data files, the pictures and the languages agree with each other."""
import json
import subprocess
import sys

import pytest

from conftest import LANGS, ROOT, load


def test_routines_use_known_exercises(data):
    exercises, routines = data
    for routine in routines.values():
        for name, amount in routine.get("steps", []):
            assert name in exercises and amount > 0


def test_pictures_match_the_drawing_script(tmp_path):
    subprocess.run([sys.executable, str(ROOT / "tools" / "draw.py"), str(tmp_path)],
                   check=True, capture_output=True)
    made = {p.name: p.read_text() for p in tmp_path.glob("*.svg")}
    on_disk = {p.name: p.read_text() for p in (ROOT / "images").glob("*.svg")}
    assert made.keys() == on_disk.keys()
    for name, text in made.items():
        assert on_disk[name] == text, name


def test_every_exercise_has_its_pictures(data):
    exercises, _ = data
    for name, info in exercises.items():
        assert (ROOT / "images" / f"{name}.svg").is_file()
        if info.get("sides"):
            assert (ROOT / "images" / f"{name}_other.svg").is_file()


def _shape(value):
    if isinstance(value, dict):
        return {k: _shape(v) for k, v in value.items() if k != "names"}
    if isinstance(value, list):
        return len(value)
    return type(value).__name__


def _fields(value):
    variants = value if isinstance(value, list) else [value]
    return [{f for f in ("{name}", "{count}", "{list}", "{style}") if f in v} for v in variants]


@pytest.mark.parametrize("lang", LANGS)
def test_every_language_has_every_text(lang, data):
    exercises, routines = data
    english = load(ROOT / "locale" / "en-US" / "coach.json")
    texts = load(ROOT / "locale" / lang / "coach.json")
    assert set(texts["routines"]) == set(routines)
    assert set(texts["exercises"]) == set(exercises)
    assert set(texts["say"]) == set(english["say"])
    for key, text in english["say"].items():
        wanted = _fields(text)[0]
        # every way of saying it fills in the same things
        for fields in _fields(texts["say"][key]) + _fields(text):
            assert fields == wanted, (lang, key)
    for routine in texts["routines"].values():
        assert routine["name"] and routine["names"] and routine["intro"] and routine["outro"]


@pytest.mark.parametrize("lang", LANGS)
def test_routine_vocabulary_lists_every_name(lang):
    texts = load(ROOT / "locale" / lang / "coach.json")
    voc = (ROOT / "locale" / lang / "routine.voc").read_text(encoding="utf-8").split("\n")
    voc = {line.strip() for line in voc if line.strip()}
    names = {n.lower() for r in texts["routines"].values() for n in [r["name"]] + r["names"]}
    assert voc == names


@pytest.mark.parametrize("lang", LANGS)
def test_language_files(lang):
    folder = ROOT / "locale" / lang
    for name in ("exercise.intent", "breathing.intent", "list.intent", "routine.voc",
                 "skill.json", "controlpanel.json", "coach.json"):
        assert (folder / name).is_file(), name
    skill = json.loads((folder / "skill.json").read_text(encoding="utf-8"))
    assert skill["skill_id"] == "ovos-skill-exercise-coach.emkay-voice"


def test_control_panel_page_is_translated():
    page = json.loads((ROOT / "controlpanel.json").read_text())
    keys = set()

    def walk(value):
        if isinstance(value, dict):
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)
        elif isinstance(value, str) and value.startswith("coach."):
            keys.add(value)
    walk(page)
    assert len(keys) > 30
    for lang in LANGS:
        strings = json.loads((ROOT / "locale" / lang / "controlpanel.json").read_text())
        assert keys <= set(strings), (lang, keys - set(strings))
    assert (ROOT / "controlpanel.svg").stat().st_size < 16 * 1024
    pictures = {b.get("picture") for b in page["blocks"]}
    assert page["pictures"] == "images"


def test_every_tempo_fits_the_beat(data):
    exercises, _ = data
    for name, info in exercises.items():
        tempo = info.get("tempo", 2)
        assert (tempo * 2) == int(tempo * 2), name       # whole beats at 120 a minute


@pytest.mark.parametrize("lang", LANGS)
def test_every_name_finds_its_routine(lang):
    from ovos_skill_exercise_coach.coach import find_routine
    texts = load(ROOT / "locale" / lang / "coach.json")
    for routine_id, words in texts["routines"].items():
        for name in [words["name"]] + words["names"]:
            assert find_routine(name, texts) == routine_id, (lang, name)


#: what the coach may say in different ways: the words around the training
FILLER = {"go", "rest", "halfway", "last_rep", "other_side", "relax", "cheer", "continue", "again",
          "skipped", "week_first", "week_count", "streak", "music_intro", "music_intro_style", "now"}


def test_only_the_filler_varies():
    """The exercises are said the same way every time (names, how-to, how
    many); the cheering and moving on may vary."""
    english = load(ROOT / "locale" / "en-US" / "coach.json")
    for key, text in english["say"].items():
        if isinstance(text, list):
            assert key in FILLER or key in ("surprise",), key
    for lang in ("en-US", "da-DK"):
        texts = load(ROOT / "locale" / lang / "coach.json")
        for key in ("go", "rest", "halfway", "last_rep", "cheer"):
            assert len(texts["say"][key]) >= 5, (lang, key)
    for ex in english["exercises"].values():
        assert isinstance(ex["name"], str) and all(isinstance(line, str) for line in ex["how"])
