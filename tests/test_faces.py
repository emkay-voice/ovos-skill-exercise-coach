"""The face cheers you on: at the start, in the hard part, when it's done - never sad."""
from conftest import FakeClock, FakeControls
from ovos_skill_exercise_coach import FACE
from ovos_skill_exercise_coach.coach import Coach


def run(texts, data, routine, at=None, stop_after=None, **options):
    exercises, routines = data
    clock = FakeClock()
    log = []
    coach = Coach(texts["en-US"], exercises, routines,
                  say=lambda t: log.append(("say", round(clock.t, 2), t)),
                  show=lambda *a, **k: None, number=str, clock=clock,
                  controls=FakeControls(clock, stop_after, at), pick=lambda options: options[0],
                  face=lambda name, seconds=3: log.append(("face", round(clock.t, 2), name, seconds)),
                  **options)
    try:
        coach.run(routine)
    except Exception:  # noqa: BLE001 – a stopped routine
        pass
    return log


def faces(log):
    return [e[2] for e in log if e[0] == "face"]


def test_a_routine_starts_happy_and_ends_proud(texts, data):
    log = run(texts, data, "chair")
    got = faces(log)
    assert got[0] == "happy" and got[-1] == "proud"
    assert "sad" not in got
    assert all(2 <= e[3] <= 4 for e in log if e[0] == "face")         # moments, not the whole workout
    assert log[-1][2] == texts["en-US"]["routines"]["chair"]["outro"] and log[-2][2] == "proud"


def test_each_exercise_happy_at_go_and_when_done(texts, data):
    exercises, routines = data
    got = faces(run(texts, data, "chair"))
    steps = len(routines["chair"]["steps"])
    # "go" and the cheer after it, for every exercise
    assert got.count("happy") == 2 * steps


def test_panting_in_the_last_ten_seconds_only(texts, data):
    exercises, routines = data
    log = run(texts, data, "chair")
    pants = [e for e in log if e[0] == "face" and e[2] == "panting"]
    assert pants
    for e in pants:
        # it comes with a number, and the last count is less than ten seconds after it
        after = [x for x in log if x[0] == "say" and x[1] >= e[1]]
        assert after and after[0][1] == e[1]
    # once, as the last ten seconds start - and none in an exercise too short to have a hard part
    exercises, routines = data
    got = []
    coach = Coach(texts["en-US"], exercises, routines, say=None, show=None, number=str, controls=None,
                  face=lambda name, seconds=3: got.append(name))
    for k in range(1, 13):
        coach._face_at("seated_march", k, 12, 2)            # 24 seconds
    assert got == ["panting"]
    got.clear()
    for k in range(1, 6):
        coach._face_at("seated_march", k, 5, 2)             # 10 seconds: all of it is short
    assert got == []


def test_a_stretch_looks_where_the_exercise_says(texts, data):
    got = faces(run(texts, data, "stretching"))
    assert "look-up" in got and "look-down" in got


def test_a_pause_is_waiting(texts, data):
    probe = run(texts, data, "chair")
    t0 = next(e[1] for e in probe if e[0] == "say" and e[2] == "Now!")
    got = faces(run(texts, data, "chair", at={t0 + 5.1: "pause", t0 + 30: "resume"}))
    assert "waiting" in got


def test_stopping_early_is_never_sad(texts, data):
    got = faces(run(texts, data, "chair", stop_after=20))
    assert "sad" not in got and "proud" not in got


def test_the_skill_sends_the_message_and_smiles_when_you_stop(skill):
    skill._running = "chair"
    skill.stop()
    sent = []
    skill.bus.on(FACE, lambda m: sent.append(m.data))
    skill._running = "chair"
    skill.stop()
    assert sent == [{"name": "happy", "seconds": 3}]
    skill._face("proud", 4)
    assert sent[-1] == {"name": "proud", "seconds": 4}
