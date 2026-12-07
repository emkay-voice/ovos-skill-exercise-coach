"""The skill on a fake bus: intents, the screen, music, converse and stop."""
import base64
import threading
import time

import pytest

from ovos_bus_client.message import Message

from ovos_skill_exercise_coach import overlay


def utterance(text):
    return Message("test", {"utterance": text})


def test_routine_by_name_runs_with_pictures(skill):
    steps, ended = [], []
    skill.bus.on("ovos.exercise_coach.step", lambda m: steps.append(m.data))
    skill.bus.on("ovos.exercise_coach.ended", lambda m: ended.append(m.data))
    skill.handle_routine(utterance("let's do box breathing"))
    assert skill.said[0].startswith("Four sides of four")
    assert skill.pages == ["SYSTEM_ImageFrame"]
    assert skill.gui["image"].startswith("data:image/svg+xml;base64,")
    assert steps[0]["image"] == "breathe_rest.svg" and steps[0]["routine"] == "box_breathing"
    assert ended == [{"routine": "box_breathing"}] and skill.released == 1
    assert skill._running is None


def test_the_screen_counts_down(skill):
    skill.handle_routine(utterance("chair exercises"))
    svg = overlay('<svg viewBox="0 0 400 400"></svg>', left=5.2, total=6, step=(2, 7))
    assert ">2/7<" in svg and ">6</text>" in svg and 'width="312.0"' in svg
    assert "<animate" not in svg and "<set" not in svg
    assert 'rect x="160"' in overlay("<svg></svg>", step=(1, 2), paused=True)


def _picture(skill):
    return base64.b64decode(skill.gui["image"].split(",", 1)[1]).decode("utf-8")


def _next_frame(skill):
    seconds, fn, args = skill.frames_due.pop(0)
    skill._clock.t += seconds
    fn(*args)


def test_the_picture_moves_as_frames(skill):
    """Screens that don't play SVG animation (the Mark II's) still see the
    arms go up: a new still every quarter second, in time with the count."""
    skill._clock.t = 10.0
    skill._show("arm_raise.svg", "Arm raise", "arm_raise", countdown=6, step=(1, 7),
                motion={"exercise": "arm_raise", "mirror": False, "start": 10.0, "tempo": 3.0})
    first = _picture(skill)
    assert "<animate" not in first and ">6</text>" in first
    seen = {first}
    while skill._clock.t < 11.5:
        _next_frame(skill)
        seen.add(_picture(skill))
    assert len(seen) == 7 and all("<animate" not in svg for svg in seen)
    # paused: the frame it was on stays, with the pause bars, and no more frames
    skill.frames_due.clear()
    before = _picture(skill)
    skill._show("arm_raise.svg", "Arm raise", "arm_raise", step=(1, 7), paused=True)
    assert 'rect x="160"' in _picture(skill) and not skill.frames_due
    assert before.split("<text")[0] in _picture(skill)
    # the countdown runs out: the last frame, and then it rests
    skill._show("arm_raise.svg", "Arm raise", "arm_raise", countdown=1, step=(1, 7),
                motion={"exercise": "arm_raise", "mirror": False, "start": skill._clock.t, "tempo": 3.0})
    for _ in range(10):
        if not skill.frames_due:
            break
        _next_frame(skill)
    assert not skill.frames_due


def test_a_newer_picture_ends_the_film(skill):
    skill._show("arm_raise.svg", "Arm raise", "arm_raise",
                motion={"exercise": "arm_raise", "mirror": False, "start": 0.0, "tempo": 3.0})
    old = skill.frames_due.pop(0)
    skill._show("well_done.svg", "Done")
    shown = skill.gui["image"]
    old[1](*old[2])
    assert skill.gui["image"] == shown and not skill.frames_due


def test_general_ask_asks_which(skill):
    skill.settings["music"] = "off"
    skill.answers += ["chair exercises please", "no thanks"]
    skill.handle_exercise(utterance("let's exercise"))
    assert skill.said[0].startswith("Which one would you like? chair exercises, band exercises, dumbbell exercises")
    assert "That was the chair workout. Well done!" in skill.said


def test_no_answer(skill):
    skill.handle_breathing(utterance("help me breathe"))
    assert skill.said[-1] == "I didn't catch which one. Just ask again when you're ready."


def test_pictures_can_be_switched_off(skill):
    skill.settings["show_pictures"] = False
    skill.handle_routine(utterance("calm breathing"))
    assert skill.pages == [] and skill.released == 0


def test_the_tour(skill, monkeypatch):
    """'Which workouts can we do?': each workout with its picture and what it
    is, the music with a few bars of some styles, how to change it - and
    then the one you choose starts."""
    import ovos_skill_exercise_coach as package
    monkeypatch.setattr(package, "SAMPLE_SECONDS", 0)
    monkeypatch.setattr(package, "RING_SECONDS", 0)
    calls = _band(skill)
    skill.settings["music"] = "off"
    skill.answers = ["chair exercises please"]
    skill.handle_list(utterance("what workouts can we do"))
    said = skill.said
    assert said[0] == "I can take you through these workouts."
    assert said[1] == "Chair exercises: A gentle workout sitting on a chair, about five minutes."
    assert "And there are breathing exercises." in said
    assert any(s.startswith("While you exercise, the jam band plays along") and "reggae" in s for s in said)
    assert [c["style"] for c in calls["start"][:3]] == ["march", "funk", "reggae"]
    assert "Gymnastics piano." in said and "Reggae." in said
    assert any("for example: morning exercises with rock" in s and "control panel" in s for s in said)
    # pictures: a workout's first exercise, moving; then the face for the music
    assert skill.pages and skill._touring is False
    assert skill.released >= 1
    # and then the chair workout itself
    assert "That was the chair workout. Well done!" in said


def test_the_tour_without_the_band(skill):
    skill.answers = [None]
    skill.handle_list(utterance("which workouts are there"))
    assert "With the jam band installed, music plays along, in time with the counting." in skill.said
    assert not any(s.startswith("While you exercise") for s in skill.said)
    assert skill.said[-1].startswith("The coach picks the music")


def test_asking_about_the_music(skill, monkeypatch):
    import ovos_skill_exercise_coach as package
    monkeypatch.setattr(package, "SAMPLE_SECONDS", 0)
    monkeypatch.setattr(package, "RING_SECONDS", 0)
    calls = _band(skill)
    skill.handle_music_info(utterance("which music styles are there"))
    assert len(calls["start"]) == 3 and all(s["finish"] for s in calls["stop"])
    assert not any(s.startswith("Chair exercises:") for s in skill.said)


def test_stop_ends_the_tour(skill):
    said = skill.speak

    def speak(text, *a, **k):
        said(text, *a, **k)
        if len(skill.said) == 3:
            assert skill.can_stop(None)
            skill.stop()
    skill.speak = speak
    skill.handle_list(utterance("what workouts can we do"))
    assert len(skill.said) == 3 and not skill._touring


def test_numbers_in_words(skill):
    skill.handle_routine(utterance("chair exercises"))
    assert "Twelve times." in skill.said
    assert "three" in skill.said


def test_music_from_the_jam_band(skill):
    """Music for each exercise, not while the coach explains or you rest:
    after "here we go" the band's intro, "one" after it, a last chord at the
    end; a new tune each time; steady and quiet under the voice."""
    calls = _band(skill, mark=True)
    skill.settings["music"] = "piano"
    skill.handle_routine(utterance("chair exercises"))
    starts = calls["start"]
    assert len(starts) == 7 and len(calls["stop"]) >= 7
    first = starts[0]
    assert first["style"] == "march" and first["tempo"] == 120 and first["volume"] == 0.3
    assert first["steady"] is True and first["tune"] == "any"
    assert first["parts"][0] == "piano"            # the piano begins the intro
    assert starts[1]["not"] == ["tune1"] and starts[4]["not"] == ["tune2", "tune3", "tune4"]
    assert all(s["finish"] for s in calls["stop"])
    said = skill.said
    go = said.index("Here we go.")
    assert said[go + 1:go + 8] == ["<music>", "Get ready – the music is Tune 1, as gymnastics piano.",
                                   "three", "two", "one", "Now!", "two"]
    assert starts[0]["intro"] == 5 and starts[0]["lang"] == "en-US"     # 4 s to name it, 3 x 2 s to count
    # the counting waits for the intro: "one" is on the top, not before
    assert calls["one_at"] >= calls["top"][0] - 0.01
    end = said.index("<end>", go)
    assert said[end + 1] == "Nice!" and said[end + 2] == "Have a little rest."
    assert said.index("<music>", end) > said.index("Have a little rest.", end)
    assert "That was the chair workout. Well done!" in said


def test_the_coach_chooses_the_music_without_asking(skill):
    calls = _band(skill)
    skill.handle_routine(utterance("morning exercises"))      # the setting is "auto"
    assert calls["start"][0]["style"] == "pop"                # the morning's first: radio gymnastics
    assert not any("?" in s for s in skill.said if "music" in s.lower())     # nobody is asked


def test_no_jam_band_no_music_and_no_words(skill):
    skill.handle_routine(utterance("office break"))
    assert not any("music" in s.lower() for s in skill.said)


def test_no_band_no_music(skill):
    skill.settings["music"] = "funk"
    skill.bus.wait_for_response = lambda *a, **k: None
    skill.handle_routine(utterance("chair exercises"))
    said = [s for s in skill.said if "music" in s]
    assert said == ["I couldn't start the music. Is a new version of the jam band installed?"]


def test_a_band_without_an_instrument_says_so(skill):
    skill.settings["music"] = "funk"
    skill.bus.wait_for_response = lambda *a, **k: Message("", {"ok": False, "error": "no_midi"})
    skill.handle_routine(utterance("calm breathing"))
    assert "The jam band has no instrument to play on, so no music this time." in skill.said


def test_breathing_has_soft_strings(skill):
    calls = _band(skill)
    skill.settings["music"] = "jazz"
    skill.handle_routine(utterance("calm breathing"))
    assert len(calls["start"]) == 1
    assert calls["start"][0]["style"] == "pop" and calls["start"][0]["parts"] == ["strings"]
    assert calls["start"][0]["tempo"] == 60 and "tune" not in calls["start"][0]


def test_music_named_in_the_request(skill):
    calls = _band(skill)
    skill.settings["music"] = "off"
    skill.handle_routine(utterance("morning exercises"))
    assert calls["start"] == []
    skill.handle_routine(utterance("morning exercises with jazz"))
    assert calls["start"][0]["style"] == "swing"
    n = len(calls["start"])
    skill.settings["music"] = "auto"
    skill.handle_routine(utterance("morning exercises without music"))
    assert len(calls["start"]) == n


def _band(skill, mark=False):
    """A jam band on the fake bus: records what it is asked (and, with
    mark, puts <music> and <end> among what is said)."""
    calls = {"start": [], "stop": [], "volume": [], "top": []}

    def start(message):
        calls["start"].append(message.data)
        now = time.time()
        bar = 4 * 60.0 / message.data["tempo"]
        top = now + 0.5 + message.data.get("intro", 0) * bar
        calls["top"].append(top - now + skill._clock())
        if mark:
            skill.said.append("<music>")
        skill.bus.emit(message.response({"ok": True, "bar_start": now + 0.5, "top_start": top,
                                         "tempo": message.data["tempo"], "beats_per_bar": 4,
                                         "tune": f"tune{len(calls['start'])}",
                                         "title": f"Tune {len(calls['start'])}"}))

    def stop(message):
        calls["stop"].append(message.data)
        if mark:
            skill.said.append("<end>")
    skill.bus.on("ovos.jamband.background.start", start)
    skill.bus.on("ovos.jamband.background.stop", stop)
    skill.bus.on("ovos.jamband.background.volume", lambda m: calls["volume"].append(m.data))
    skill._band_here = lambda: True
    skill.settings["cool_down"] = False
    if mark:
        say = skill._say

        def said(text, **kw):
            if text == "Now!" and "one_at" not in calls:
                calls["one_at"] = skill._clock()
            return say(text, **kw)
        skill._say = said
    return calls


def test_music_by_voice_while_it_runs(skill):
    calls = _band(skill)
    skill._running = "chair"
    skill._volume_now = 0.3
    assert skill.can_converse(Message("", {"utterances": ["play some jazz"]}))
    skill.converse(Message("", {"utterances": ["play some jazz"]}))
    assert skill._choice == "jazz" and skill.said[-1] == "Music: jazz."
    skill._music_begin()                       # the next exercise
    assert calls["start"][-1]["style"] == "swing"
    skill.converse(Message("", {"utterances": ["louder"]}))
    assert calls["volume"][-1]["volume"] == pytest.approx(0.45)
    skill.converse(Message("", {"utterances": ["turn off the music"]}))
    assert skill._music is None and skill._choice is None and calls["stop"][-1]["finish"] is False
    assert skill.said[-1] == "No more music."
    skill.converse(Message("", {"utterances": ["music on"]}))
    assert skill._choice == "piano"
    skill._running = None


def test_converse_while_it_runs(skill):
    assert not skill.can_converse(Message("", {"utterances": ["pause"]}))
    skill._running = "chair"
    for words, flag in (("pause please", "paused"), ("skip this one", "skip"), ("once more", "again")):
        assert skill.can_converse(Message("", {"utterances": [words]}))
        assert skill.converse(Message("", {"utterances": [words]}))
        assert getattr(skill._controls, flag)
    assert skill.converse(Message("", {"utterances": ["continue"]})) and not skill._controls.paused
    assert not skill.can_converse(Message("", {"utterances": ["what's the weather"]}))
    skill._running = None


def test_stop(skill):
    assert not skill.can_stop(None) and skill.stop() is False
    skill._running = "chair"
    assert skill.can_stop(None)
    assert skill.stop() is True and skill._controls.stopped
    assert skill.said[-1] == "Okay, we'll stop here."
    skill._running = None


# -- music by voice ----------------------------------------------------------

# -- the log, praise, cool down, surprise ------------------------------------

def test_log_and_praise(skill):
    skill.settings["cool_down"] = False
    skill.settings["music"] = "off"
    skill.handle_routine(utterance("office break"))
    assert "That's your first workout this week." in skill.said
    skill.handle_routine(utterance("office break"))
    assert "That's two workouts this week." in skill.said
    skill.said.clear()
    skill.handle_stats(utterance("how much have i exercised"))
    assert skill.said[0].startswith("This week you've exercised two times")


def test_week_stats_and_streak():
    from ovos_skill_exercise_coach import week_stats
    import datetime
    now = datetime.datetime(2026, 12, 3, 12, tzinfo=datetime.timezone.utc).astimezone()   # a Thursday
    day = 24 * 3600
    t = now.timestamp()
    history = [{"when": t, "seconds": 300, "completed": True},
               {"when": t - day, "seconds": 600, "completed": True},
               {"when": t - 2 * day, "seconds": 60, "completed": False},
               {"when": t - 9 * day, "seconds": 600, "completed": True}]
    stats = week_stats(history, now)
    assert stats["week_count"] == 2 and stats["week_minutes"] == 15
    assert stats["streak"] == 2 and stats["total"] == 3


def test_cool_down_after_a_workout(skill):
    skill.settings["music"] = "off"
    skill.answers.append("yes please")
    skill.handle_routine(utterance("morning exercises"))
    assert "Shall we finish with a minute of calm breathing?" in skill.said
    assert any(s.startswith("Notice how calm") for s in skill.said)


def test_surprise(skill):
    skill.settings["music"] = "off"
    skill.settings["cool_down"] = False
    skill.handle_surprise(utterance("surprise me with a workout"))
    assert skill.said[0].startswith("How about ")
    assert "Well done" in " ".join(skill.said) or "Good morning" in " ".join(skill.said)


# -- the reminder and the control panel --------------------------------------

def test_daily_reminder_is_scheduled(skill):
    scheduled = []
    skill.schedule_repeating_event = lambda handler, when, freq, name=None: scheduled.append((when, freq, name))
    skill.settings["reminder_time"] = "10:30"
    skill._schedule_reminder()
    when, freq, name = scheduled[0]
    assert (when.hour, when.minute, freq, name) == (10, 30, 86400, "exercise_reminder")
    skill.settings["reminder_time"] = "nonsense"
    skill._schedule_reminder()
    assert len(scheduled) == 1


def test_reminder_asks_and_starts(skill):
    skill.settings["music"] = "off"
    skill.settings["cool_down"] = False
    skill.settings["reminder_routine"] = "office_break"
    skill.answers.append("yes")
    skill.handle_reminder()
    assert skill.said[0] == "Time to move a little! Shall we do office break?"
    assert "Back to work, a little looser. Well done!" in skill.said
    skill.said.clear()
    skill.answers.append("not now")
    skill.handle_reminder()
    assert skill.said[-1] == "Okay, maybe later."


def _panel(skill, what, data=None):
    answers = []
    skill.bus.on(f"ovos.exercise_coach.{what}.response", lambda m: answers.append(m.data))
    skill.bus.emit(Message(f"ovos.exercise_coach.{what}", data or {}))
    return answers[-1]


def test_panel(skill):
    routines = _panel(skill, "routines")
    chair = next(r for r in routines["items"] if r["id"] == "chair")
    assert chair["picture"] == "seated_march.svg" and chair["minutes"] >= 3
    assert _panel(skill, "stats")["week_count"] == 0
    assert _panel(skill, "history") == {"items": []}
    assert _panel(skill, "start", {"id": "nope"})["error"]
    assert _panel(skill, "stop") == {"stopped": False}


@pytest.mark.parametrize("words, style", [("morning exercises with rock", "rock"),
                                          ("morning exercises with reggae", "reggae"),
                                          ("chair exercises with a marching band", "march"),
                                          ("chair exercises with gymnastics piano", "march"),
                                          ("office break with bossa nova", "bossa"),
                                          ("stretching with tango", "tango"),
                                          ("chair exercises with a waltz", "waltz"),
                                          ("chair exercises with a viennese waltz", "viennese_waltz"),
                                          ("morning exercises with polka", "polka"),
                                          ("standing workout with salsa", "salsa"),
                                          ("office break with cha-cha", "chacha"),
                                          ("stretching with rumba", "rumba"),
                                          ("morning exercises with country", "country"),
                                          ("office break with lanciers", "quadrille")])
def test_every_style_of_the_band(skill, words, style):
    calls = _band(skill)
    skill.handle_routine(utterance(words))
    assert calls["start"][0]["style"] == style
    if "marching" in words:
        assert "brass" in calls["start"][0]["parts"]
    if "piano" in words:
        assert "brass" not in calls["start"][0]["parts"]


def test_the_coachs_own_themes(skill):
    """About half the time the band plays one of the coach's own themes,
    which the coach brings along; not the same one twice running."""
    import ovos_skill_exercise_coach as package
    from ovos_skill_exercise_coach import OWN_TUNES
    calls = _band(skill)
    package.random.random = lambda: 0.1
    skill.settings["music"] = "rock"
    skill.handle_routine(utterance("chair exercises"))
    first, second = calls["start"][0], calls["start"][1]
    assert first["tune"] == "coach:come_on" and first["own"] == [OWN_TUNES["coach:come_on"]]
    assert first["own"][0]["notes"] and first["own"][0]["chords"]
    package.random.random = lambda: 0.99


def test_own_themes_add_up():
    from ovos_skill_exercise_coach import OWN_TUNES
    assert len(OWN_TUNES) >= 5
    for tid, tune in OWN_TUNES.items():
        bars = tune["notes"]
        assert len(tune["chords"]) == len(bars), tid
        for i, bar in enumerate(bars):
            beats = sum(float(tok.partition(":")[2] or 1) for tok in bar.split())
            assert abs(beats - 4) < 1e-9, (tid, i + 1)


def test_three_two_one_now(skill):
    """'Three, two, one' a second apart at the end of the intro, the last
    just before the bar where the coach says 'now!' and the figure moves."""
    calls = _band(skill, mark=True)
    skill.settings["music"] = "funk"
    times = {}
    say = skill._say

    def said(text, **kw):
        times.setdefault(text, skill._clock())
        return say(text, **kw)
    skill._say = said
    skill.handle_routine(utterance("chair exercises"))
    # the first exercise (seated march) has a repetition each 2 seconds: the
    # countdown goes in the same time, so "now!" is simply the next one
    top = calls["one_at"]
    assert top == pytest.approx(calls["top"][0], abs=0.02)        # with the whole band
    assert [times[w] for w in ("three", "two", "one")] == [pytest.approx(top - 2 * k, abs=0.02) for k in (3, 2, 1)]
    assert times["two"] - times["three"] == pytest.approx(2.0, abs=0.02)


def test_three_two_one_without_music(skill):
    skill.settings["music"] = "off"
    skill.settings["cool_down"] = False
    skill.handle_routine(utterance("chair exercises"))
    go = skill.said.index("Here we go.")
    assert skill.said[go + 1:go + 6] == ["three", "two", "one", "Now!", "two"]


def test_a_pause_in_the_intro_starts_the_music_again(skill):
    calls = _band(skill, mark=True)
    skill.settings["music"] = "funk"
    said = skill._say

    def pausing(text, **kw):
        if text.startswith("Get ready") and len(calls["start"]) == 1 and "Paused" not in str(skill.said):
            skill._controls.pause()
        elif text.startswith("Paused."):
            skill._controls.resume()
        return said(text, **kw)
    skill._say = pausing
    skill.handle_routine(utterance("chair exercises"))
    log = skill.said
    first = log.index("<music>")
    assert log[first + 1].startswith("Get ready") and log[first + 2] == "<end>"
    assert any(s.startswith("Paused.") for s in log[first + 2:first + 5])
    assert log.count("Get ready – the music is Tune 2.") == 0
    again = log.index("<music>", first + 1)
    assert log[again + 1:again + 5] == ["three", "two", "one", "Now!"]


def test_the_ready_picture_stands_still(skill):
    skill._clock.t = 5.0
    skill._show("arm_raise.svg", "Arm raise", "arm_raise", step=(1, 7),
                motion={"exercise": "arm_raise", "mirror": False, "start": 5.0, "tempo": 3.0, "frozen": 5.0})
    from ovos_skill_exercise_coach.drawing import frame
    assert frame("arm_raise", 0.0).split("</svg>")[0] in _picture(skill) and not skill.frames_due


def test_the_style_is_named_with_the_tune_unless_it_is_at_home(skill):
    import ovos_skill_exercise_coach as package
    calls = _band(skill, mark=True)

    def start(message):               # the band plays what was asked, by its own name
        tune = message.data.get("tune")
        own = {t["id"]: t for t in message.data.get("own", [])}
        title = own[tune]["names"][0] if tune in own else "Can-can"
        skill.bus.emit(message.response({"ok": True, "bar_start": time.time() + 0.5,
                                         "top_start": time.time() + 8.5, "tempo": 120, "beats_per_bar": 4,
                                         "tune": tune if tune in own else "can_can", "title": title}))
    skill.bus.remove_all_listeners("ovos.jamband.background.start")
    skill.bus.on("ovos.jamband.background.start", start)
    package.random.random = lambda: 0.1                  # the coach's own themes
    skill.settings["music"] = "rock"
    skill.handle_routine(utterance("chair exercises"))
    assert "Get ready – the music is Come on." in skill.said             # rock: its home
    package.random.random = lambda: 0.99
    skill.said.clear()
    skill.settings["music"] = "reggae"
    skill.handle_routine(utterance("chair exercises"))
    assert "Get ready – the music is Can-can, as reggae." in skill.said


def test_the_intro_fits_the_countdown(skill):
    from ovos_skill_exercise_coach import ExerciseCoachSkill as S
    assert S._intro_bars(1) == 4 and S._intro_bars(2) == 5 and S._intro_bars(3) == 7 and S._intro_bars(None) == 4


def test_after_the_last_one_the_figure_is_back_in_its_starting_position(skill):
    """A hold (here: a stretch held for 10 seconds) ends in the starting
    position, not in the held one."""
    from ovos_skill_exercise_coach.drawing import frame
    hold = next(n for n, e in skill.exercises.items() if e.get("kind") == "hold")
    skill._clock.t = 0.0
    skill._show(f"{hold}.svg", "Hold", hold, countdown=10, step=(1, 5),
                motion={"exercise": hold, "mirror": False, "start": 0.0, "tempo": 2.0})
    while skill.frames_due:
        _next_frame(skill)
    assert frame(hold, 0.0).split("</svg>")[0] in _picture(skill)            # the starting position
    assert frame(hold, 1.0).split("</svg>")[0] not in _picture(skill)        # not the held one


def test_a_waltz_has_three_beats_in_the_bar(skill):
    """The intro is long enough in bars of three (and two) beats as well."""
    from ovos_skill_exercise_coach import ExerciseCoachSkill as S
    assert S._intro_bars(2, 3) == 7 and S._intro_bars(2, 2) == 10 and S._intro_bars(2) == 5
    calls = _band(skill)
    skill.settings["music"] = "waltz"
    skill.handle_routine(utterance("chair exercises"))
    assert calls["start"][0]["style"] == "waltz" and calls["start"][0]["intro"] == 7


# -- breaks while you work (emkay-voice/emkay#173) ------------------------------

def _break_skill(skill, present=True):
    skill.settings.update({"music": "off", "cool_down": False})
    skill._work_time = lambda now=None: True
    state = "on" if present else "off"
    skill.bus.on("ovos.phal.sensor.get", lambda m: skill.bus.emit(m.response(
        {"sensors": {"presence_user_active": {"state": state, "attributes": {}}}})))
    sent = []
    for t in ("ovos.attention", "ovos.attention.clear"):
        skill.bus.on(t, lambda m: sent.append((m.msg_type, m.data)))
    return sent


def test_breaks_are_scheduled_every_so_many_minutes(skill):
    scheduled = []
    skill.schedule_repeating_event = lambda handler, when, freq, name=None: scheduled.append((freq, name))
    skill.settings["break_minutes"] = 45
    skill._schedule_breaks()
    assert scheduled == [(2700, "exercise_break")]
    skill.settings["break_minutes"] = 0
    skill._schedule_breaks()
    assert len(scheduled) == 1


def test_breaks_only_on_weekdays_between_the_times(skill):
    import datetime
    skill.settings.update({"break_from": "08:00", "break_to": "16:00"})
    assert skill._work_time(datetime.datetime(2026, 12, 2, 10, 0))        # a Wednesday
    assert not skill._work_time(datetime.datetime(2026, 12, 2, 17, 0))
    assert not skill._work_time(datetime.datetime(2026, 12, 5, 10, 0))    # a Saturday


def test_a_break_asks_shows_and_starts(skill):
    sent = _break_skill(skill)
    skill.answers.append("yes")
    skill.handle_break()
    assert skill.said[0] == "Time to move a little! Shall we do office break?"
    kind, data = sent[0]
    assert kind == "ovos.attention" and data["id"] == "exercise_coach.break"
    assert [a["id"] for a in data["actions"]] == ["start", "later"]
    assert data["actions"][1]["focus"] is False
    assert ("ovos.attention.clear", {"id": "exercise_coach.break"}) in sent
    assert "Back to work, a little looser. Well done!" in skill.said


def test_a_tap_on_start_starts_and_later_comes_back(skill):
    _break_skill(skill)
    skill.handle_break()                         # no answer by voice: the notification waits
    assert skill._break_open
    skill.handle_attention_action(Message("ovos.attention.action",
                                          {"id": "exercise_coach.break", "action": "start"}))
    assert "Back to work, a little looser. Well done!" in skill.said
    # a second tap (or a late "yes") does nothing
    skill.said.clear()
    skill.handle_attention_action(Message("ovos.attention.action",
                                          {"id": "exercise_coach.break", "action": "start"}))
    assert skill.said == []
    later = []
    skill.schedule_event = lambda handler, when, name=None: later.append(name)
    skill.handle_break()
    skill.handle_attention_action(Message("ovos.attention.action",
                                          {"id": "exercise_coach.break", "action": "later"}))
    assert [n for n in later if not n.startswith("patient_listening")] == ["exercise_break_later"]


def test_no_break_when_you_are_away(skill):
    sent = _break_skill(skill, present=False)
    skill.handle_break()
    assert skill.said == [] and sent == []
