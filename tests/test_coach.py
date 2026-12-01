"""The coach on its own: the order of what it says and shows, and timing."""
import pytest

from conftest import FakeClock, FakeStop
from ovos_skill_exercise_coach.coach import Coach, Stopped, find_routine, join_list, scaled


def make(texts, data, lang="en-US", stop_after=None, **options):
    exercises, routines = data
    clock = FakeClock()
    log = []
    coach = Coach(texts[lang], exercises, routines,
                  say=lambda t: log.append(("say", round(clock.t, 2), t)),
                  show=lambda image, title, ex=None: log.append(("show", round(clock.t, 2), image)),
                  number=str, stop_event=FakeStop(clock, stop_after), clock=clock, **options)
    return coach, log, clock


@pytest.mark.parametrize("routine", ["chair", "band", "balance", "calm_breathing",
                                     "box_breathing", "sleep_breathing"])
def test_every_routine_runs_to_the_end(texts, data, routine):
    coach, log, _ = make(texts, data)
    coach.run(routine)
    said = [t for kind, _, t in log if kind == "say"]
    assert said[0] == texts["en-US"]["routines"][routine]["intro"]
    assert said[-1] == texts["en-US"]["routines"][routine]["outro"]


def test_counting_keeps_the_pace_of_the_picture(texts, data):
    exercises, _ = data
    coach, log, _ = make(texts, data)
    coach.run("chair")
    # the picture of the march is shown again right as the counting starts
    start = next(i for i, e in enumerate(log) if e[2] == "Here we go.")
    show = log[start + 1]
    assert show[0] == "show" and show[2] == "seated_march.svg"
    counts = [e for e in log[start + 2:start + 14] if e[0] == "say"]
    assert [e[2] for e in counts] == [str(n) for n in range(1, 13)]
    tempo = exercises["seated_march"]["tempo"]
    times = [e[1] for e in counts]
    assert all(abs((b - a) - tempo) < 1e-6 for a, b in zip(times, times[1:]))
    assert times[0] == show[1]


def test_one_side_then_the_other(texts, data):
    coach, log, _ = make(texts, data)
    coach.run("balance")
    shown = [e[2] for e in log if e[0] == "show"]
    i = shown.index("side_leg_raise_other.svg")
    assert "side_leg_raise.svg" in shown[:i]
    said = [e[2] for e in log if e[0] == "say"]
    assert said.count("Now the other side.") == 3
    assert "8 times on each side." in said


def test_hold_counts_seconds_and_relaxes(texts, data):
    coach, log, _ = make(texts, data)
    coach.run("balance")
    said = [e[2] for e in log if e[0] == "say"]
    i = said.index("Hold for 10 seconds.")
    assert said[i + 1] == "Here we go."
    assert said[i + 2:i + 12] == [str(n) for n in range(1, 11)]
    assert said[i + 12] == "And relax."


def test_breathing_follows_its_pattern(texts, data):
    coach, log, clock = make(texts, data)
    coach.run("sleep_breathing")
    shown = [e[2] for e in log if e[0] == "show"]
    assert shown[:4] == ["breathe_rest.svg", "breathe_in_4.svg", "breathe_hold_full.svg",
                         "breathe_out_8.svg"]
    assert shown.count("breathe_in_4.svg") == 4
    # 4 rounds of 4 + 7 + 8 seconds
    assert clock.t == pytest.approx(4 * 19)


def test_level_changes_the_numbers(texts, data):
    assert scaled(10, "easier") == 6 and scaled(10, "harder") == 15 and scaled(1, "easier") == 1
    coach, log, _ = make(texts, data, level="easier")
    coach.run("chair")
    said = [e[2] for e in log if e[0] == "say"]
    assert "7 times." in said            # 12 marches, a little less


def test_quiet_counting_and_no_safety_note(texts, data):
    coach, log, _ = make(texts, data, count_aloud=False, safety_note=False)
    coach.run("chair")
    said = [e[2] for e in log if e[0] == "say"]
    assert "1" not in said
    assert texts["en-US"]["say"]["safety"] not in said


def test_stop_ends_at_once(texts, data):
    coach, log, clock = make(texts, data, stop_after=20)
    with pytest.raises(Stopped):
        coach.run("chair")
    assert clock.t < 25
    assert texts["en-US"]["routines"]["chair"]["outro"] not in [e[2] for e in log]


def test_find_routine(texts):
    en, da = texts["en-US"], texts["da-DK"]
    assert find_routine("let's do some chair exercises", en) == "chair"
    assert find_routine("start box breathing please", en) == "box_breathing"
    assert find_routine("4-7-8 breathing", en) == "sleep_breathing"
    assert find_routine("the band one", en) is None
    assert find_routine("lad os lave stolegymnastik", da) == "chair"
    assert find_routine("firkant-vejrtrækning", da) == "box_breathing"
    assert find_routine("box breathing", en, among=("chair",)) is None


def test_join_list():
    assert join_list(["a"], "or") == "a"
    assert join_list(["a", "b", "c"], "or") == "a, b or c"
