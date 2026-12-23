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
#: Emkay's languages (emkay-voice/design's languages.json) have every text. Other
#: languages come one file at a time from OVOS Localize, so they may be partial.
LANGS = ["ca-ES", "da-DK", "de-DE", "en-US", "es-ES", "eu-ES", "fr-FR", "gl-ES", "it-IT", "nb-NO", "nl-NL",
         "pt-BR", "pt-PT", "sv-SE"]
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


class FakeControls:
    """Controls on the fake clock: waiting moves the clock on, at once.
    stop_after: stop once this many seconds have passed. at: {seconds: what}
    asks for "pause", "resume", "skip" or "again" once the clock gets there."""

    def __init__(self, clock, stop_after=None, at=None):
        from ovos_skill_exercise_coach.coach import Controls
        self.real = Controls()
        self.clock, self.stop_after, self.at = clock, stop_after, dict(at or {})

    def __getattr__(self, name):
        return getattr(self.real, name)

    def __setattr__(self, name, value):
        if name in ("stopped", "paused", "skip", "again"):
            setattr(self.real, name, value)
        else:
            object.__setattr__(self, name, value)

    def _due(self):
        if self.stop_after is not None and self.clock.t >= self.stop_after:
            self.real.stopped = True
        for when in sorted(self.at):
            if self.clock.t >= when:
                what = self.at.pop(when)
                {"pause": self.real.pause, "resume": self.real.resume, "skip": self.real.skip_exercise,
                 "again": self.real.do_again}[what]()

    def wait(self, seconds):
        nxt = [w for w in self.at if w > self.clock.t]
        step = max(0.0, seconds)
        if nxt:
            step = min(step, min(nxt) - self.clock.t)
        self.clock.t += step if step > 0 else 0.5      # a pause waits in steps
        self._due()
        return True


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
    # the first way of saying each thing, so the tests know what is said
    import ovos_skill_exercise_coach as package
    from ovos_skill_exercise_coach import coach as coach_module_for_pick
    package.random.choice = lambda options: options[0]
    package.random.random = lambda: 0.99      # the band's library, unless a test says otherwise
    coach_module_for_pick.random.choice = lambda options: options[0]
    # the moving picture's next frames are kept, not timed: a test runs them
    s.frames_due = []
    s._later = lambda seconds, fn, *args: s.frames_due.append((seconds, fn, args))
    # no jam band on the fake bus unless a test brings one: don't wait for it
    s._band_here = lambda: False

    def release():
        s.released += 1
    s.gui.release = release
    # no real waiting in the tests: the Controls of every routine wait at once
    from ovos_skill_exercise_coach import coach as coach_module
    original = coach_module.Controls.wait
    clock = FakeClock()
    s._clock = clock

    def wait(self, seconds):
        clock.t += max(seconds, 0.5)
        woken = self.wake.is_set()
        self.wake.clear()
        return woken
    coach_module.Controls.wait = wait
    s.restore_wait = lambda: setattr(coach_module.Controls, "wait", original)
    yield s
    s.restore_wait()
    s.shutdown()
