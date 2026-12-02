"""The coach on its own: the order of what it says and shows, timing, and
pause, skip, once more and "how many left"."""
import pytest

from conftest import FakeClock, FakeControls
from ovos_skill_exercise_coach.coach import Coach, Stopped, find_routine, join_list, scaled


def make(texts, data, lang="en-US", stop_after=None, at=None, align=None, **options):
    exercises, routines = data
    clock = FakeClock()
    log = []
    controls = FakeControls(clock, stop_after, at)
    coach = Coach(texts[lang], exercises, routines,
                  say=lambda t: log.append(("say", round(clock.t, 2), t)),
                  show=lambda image, title, ex=None, **extra: log.append(("show", round(clock.t, 2), image, extra)),
                  number=str, controls=controls, clock=clock, align=align,
                  pick=lambda options: options[0], **options)
    return coach, log, clock


def said(log):
    return [e[2] for e in log if e[0] == "say"]


ALL = ["chair", "band", "dumbbells", "balance", "standing", "stretching", "office_break", "morning",
       "calm_breathing", "box_breathing", "sleep_breathing"]


@pytest.mark.parametrize("routine", ALL)
def test_every_routine_runs_to_the_end(texts, data, routine):
    coach, log, _ = make(texts, data)
    coach.run(routine)
    assert said(log)[0] == texts["en-US"]["routines"][routine]["intro"]
    assert said(log)[-1] == texts["en-US"]["routines"][routine]["outro"]


def test_counting_keeps_the_pace_of_the_picture(texts, data):
    exercises, _ = data
    coach, log, _ = make(texts, data)
    coach.run("chair")
    start = next(i for i, e in enumerate(log) if e[0] == "say" and e[2] == "Here we go.")
    # three, two, one - in the time of a repetition - then the picture moves, and "now!"
    tempo = exercises["seated_march"]["tempo"]
    assert [e[2] for e in log[start + 1:start + 4]] == ["3", "2", "1"]
    assert [b[1] - a[1] for a, b in zip(log[start + 1:start + 4], log[start + 2:start + 5])] == [tempo] * 3
    ready_at = start
    start += 3
    show = log[start + 1]
    assert show[0] == "show" and show[2] == "seated_march.svg"
    tempo = exercises["seated_march"]["tempo"]
    assert show[3]["countdown"] == 12 * tempo and show[3]["step"] == (1, 7)
    # the picture moves from the first count, one movement each number
    motion = show[3]["motion"]
    assert motion["start"] == show[1] and motion["exercise"] and motion["tempo"] == tempo
    counts = [e for e in log[start + 2:start + 14] if e[0] == "say"]
    assert [e[2] for e in counts] == ["Now!"] + [str(n) for n in range(2, 12)] + ["Last one!"]
    times = [e[1] for e in counts]
    assert all(abs((b - a) - tempo) < 1e-6 for a, b in zip(times, times[1:]))
    assert times[0] == show[1]
    # before that, from "here we go", the figure stands still in its starting position
    ready = log[ready_at - 1]
    assert ready[0] == "show" and ready[2] == "seated_march.svg"
    assert ready[3]["motion"]["frozen"] == ready[3]["motion"]["start"] and "countdown" not in ready[3]


def test_one_side_then_the_other(texts, data):
    coach, log, _ = make(texts, data)
    coach.run("balance")
    shown = [e[2] for e in log if e[0] == "show"]
    i = shown.index("side_leg_raise_other.svg")
    assert "side_leg_raise.svg" in shown[:i]
    assert said(log).count("Now the other side.") == 3
    assert "8 times on each side." in said(log)


def test_hold_counts_seconds_and_relaxes(texts, data):
    coach, log, _ = make(texts, data)
    coach.run("balance")
    s = said(log)
    i = s.index("Hold for 10 seconds.")
    assert s[i + 1] == "Here we go."
    assert s[i + 2:i + 15] == ["3", "2", "1", "Now!"] + [str(n) for n in range(2, 11)]
    assert s[i + 15] == "And relax."


def test_breathing_follows_its_pattern(texts, data):
    coach, log, clock = make(texts, data)
    coach.run("sleep_breathing")
    shown = [e[2] for e in log if e[0] == "show"]
    assert shown[:4] == ["breathe_rest.svg", "breathe_in_4.svg", "breathe_hold_full.svg", "breathe_out_8.svg"]
    assert shown.count("breathe_in_4.svg") == 4
    assert clock.t == pytest.approx(4 * 19)


def test_level_changes_the_numbers(texts, data):
    assert scaled(10, "easier") == 6 and scaled(10, "harder") == 15 and scaled(1, "easier") == 1
    coach, log, _ = make(texts, data, level="easier")
    coach.run("chair")
    assert "7 times." in said(log)


def test_quiet_counting_and_no_safety_note(texts, data):
    coach, log, _ = make(texts, data, count_aloud=False, safety_note=False)
    coach.run("chair")
    assert "1" not in said(log)
    assert texts["en-US"]["say"]["safety"] not in said(log)


def test_stop_ends_at_once(texts, data):
    coach, log, clock = make(texts, data, stop_after=20)
    with pytest.raises(Stopped):
        coach.run("chair")
    assert clock.t < 25
    assert texts["en-US"]["routines"]["chair"]["outro"] not in said(log)


def _counting_started(log):
    """When the first movement is: "now!"."""
    return next(e[1] for e in log if e[0] == "say" and e[2] == "Now!")


def test_pause_and_continue_at_the_same_repetition(texts, data):
    probe, plog, _ = make(texts, data)
    probe.run("chair")
    t0 = _counting_started(plog)
    coach, log, _ = make(texts, data, at={t0 + 5.1: "pause", t0 + 30: "resume"})
    coach.run("chair")
    s = said(log)
    p = s.index("Paused. Say continue when you're ready.")
    assert s[p - 1] == "3" and s[p + 1] == "Let's continue."
    # three, two, one again, and from the third march: "now!", four, five ...
    assert s[p + 2:p + 15] == ["3", "2", "1", "Now!"] + [str(n) for n in range(4, 12)] + ["Last one!"]
    paused = [e for e in log if e[0] == "show" and e[3].get("paused")]
    assert paused and paused[0][2] == "seated_march.svg"
    assert s[-1] == texts["en-US"]["routines"]["chair"]["outro"]


def test_skip_and_once_more(texts, data):
    probe, plog, _ = make(texts, data)
    probe.run("chair")
    t0 = _counting_started(plog)
    coach, log, _ = make(texts, data, at={t0 + 3.1: "skip"})
    coach.run("chair")
    s = said(log)
    assert "Okay, let's skip that one." in s
    assert s[s.index("Okay, let's skip that one.") + 1] == "Have a little rest."
    coach, log, _ = make(texts, data, at={t0 + 3.1: "again"})
    coach.run("chair")
    s = said(log)
    i = s.index("Okay, once more.")
    assert s[i + 1] == "First: marching."


def test_how_many_left(texts, data):
    coach, _, _ = make(texts, data)
    assert coach.left() == ""
    coach.status = {"exercise": "knee_extension", "index": 3, "of": 7, "done": 2, "total": 8, "sides": 2, "side": 1}
    assert coach.left() == "14 more to go on this one. 3 exercises left after this one."
    coach.status = {"exercise": "x", "index": 6, "of": 7, "done": 10, "total": 12, "sides": 1, "side": 1}
    assert coach.left() == "2 more to go on this one. This is the last exercise."
    coach.status = {"breathing": True, "done": 1, "total": 4}
    assert coach.left() == "3 more rounds."


def test_counting_on_the_music(texts, data):
    # the band's bars are 2 seconds long and began at 0.3
    def align(t, unit):
        step = 2.0 if unit == "bar" else 0.5
        k = max(0, -(-(t - 0.3) // step))
        return 0.3 + k * step
    coach, log, _ = make(texts, data, align=align)
    coach.run("chair")
    ones = [e[1] for e in log if e[0] == "say" and e[2] == "Now!"]
    assert ones and all(abs(((t - 0.3) / 2.0) - round((t - 0.3) / 2.0)) < 1e-6 for t in ones)


def test_find_routine(texts):
    en, da = texts["en-US"], texts["da-DK"]
    assert find_routine("let's do some chair exercises", en) == "chair"
    assert find_routine("start box breathing please", en) == "box_breathing"
    assert find_routine("4-7-8 breathing", en) == "sleep_breathing"
    assert find_routine("time for an office break", en) == "office_break"
    assert find_routine("the band one", en) is None
    assert find_routine("lad os lave stolegymnastik", da) == "chair"
    assert find_routine("firkant-vejrtrækning", da) == "box_breathing"
    assert find_routine("morgengymnastik tak", da) == "morning"
    assert find_routine("box breathing", en, among=("chair",)) is None


def test_join_list():
    assert join_list(["a"], "or") == "a"
    assert join_list(["a", "b", "c"], "or") == "a, b or c"


def test_cheering_halfway_and_on_the_last(texts, data):
    coach, log, _ = make(texts, data)
    coach.run("band")
    s = said(log)
    i = s.index("Next: rowing.")
    counting = s[s.index("Here we go.", i) + 4:]          # after three, two, one
    assert counting[:7] == ["Now!", "2", "3", "4", "5", "Halfway!", "6"]
    assert counting[10] == "Last one!"


def test_the_coach_varies_its_words(texts, data):
    exercises, routines = data
    seen = set()
    for k in range(3):
        coach, log, _ = make(texts, data)
        coach._pick = lambda options, k=k: options[k % len(options)]
        coach.run("morning")
        seen.update(t for t in said(log) if t in texts["en-US"]["say"]["go"])
    assert len(seen) == 3
