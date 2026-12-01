"""Shared fixtures. The package is installed (pip install -e .), so it is
imported as ovos_skill_exercise_coach."""
import itertools
import json
import os
import sys
import tempfile
from pathlib import Path

# the tests import their helpers from here (pytest runs in importlib mode)
sys.path.insert(0, str(Path(__file__).resolve().parent))

# keep the tests' configuration and data out of the user's folders
_TMP = tempfile.mkdtemp(prefix="exercise-coach-tests-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_TMP, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_TMP, "data")

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LANGS = sorted(p.name for p in (ROOT / "locale").iterdir() if p.is_dir())
_ids = itertools.count(1)


def load(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


class FakeClock:
    """A clock that moves only when the coach waits, so tests run at once."""

    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class FakeStop:
    """Stands in for threading.Event: waiting moves the fake clock on.
    stop_after: set the event once this many seconds have passed."""

    def __init__(self, clock, stop_after=None):
        self.clock, self.stop_after, self._set = clock, stop_after, False

    def is_set(self):
        if self.stop_after is not None and self.clock.t >= self.stop_after:
            self._set = True
        return self._set

    def set(self):
        self._set = True

    def wait(self, seconds):
        self.clock.t += seconds
        return self.is_set()


@pytest.fixture
def texts():
    return {lang: load(ROOT / "locale" / lang / "coach.json") for lang in LANGS}


@pytest.fixture
def data():
    return load(ROOT / "exercises.json"), load(ROOT / "routines.json")


@pytest.fixture
def skill():
    from ovos_utils.fakebus import FakeBus
    from ovos_skill_exercise_coach import ExerciseCoachSkill
    ExerciseCoachSkill.__del__ = lambda self: None
    s = ExerciseCoachSkill(bus=FakeBus(), skill_id=f"ovos-skill-exercise-coach.test{next(_ids)}")
    s.said, s.answers, s.pages, s.released = [], [], [], 0
    s.speak = lambda text, *a, **k: s.said.append(text)
    s.get_response = lambda *a, **k: s.answers.pop(0) if s.answers else None
    s.gui.show_page = lambda page, **k: s.pages.append(page)

    def release():
        s.released += 1
    s.gui.release = release
    # no real waiting in the tests
    s._stop_event.wait = lambda seconds: s._stop_event.is_set()
    yield s
    s.shutdown()
