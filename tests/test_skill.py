"""The skill on a fake bus: intents, the screen, music, converse and stop."""
import base64
import threading
import time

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
    svg = overlay('<svg viewBox="0 0 400 400"></svg>', countdown=6, step=(2, 7))
    assert ">2/7<" in svg and svg.count('attributeName="visibility"') == 6 and 'dur="6s"' in svg
    assert 'rect x="160"' in overlay("<svg></svg>", step=(1, 2), paused=True)


def test_general_ask_asks_which(skill):
    skill.answers.append("chair exercises please")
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


def test_list(skill):
    skill.handle_list(utterance("what exercises do you know"))
    assert skill.said[0].startswith("I can guide you through chair exercises, band exercises, balance exercises, "
                                    "dumbbell exercises, stretching, office break")
    assert skill.said[0].endswith("box breathing and four seven eight breathing.")


def test_numbers_in_words(skill):
    skill.handle_routine(utterance("chair exercises"))
    assert "Twelve times." in skill.said
    assert "three" in skill.said


def test_music_from_the_jam_band(skill):
    asked, stopped = [], []

    def band(message):
        asked.append(message.data)
        skill.bus.emit(message.response({"ok": True, "bar_start": time.time() + 0.4, "tempo": 120,
                                         "beats_per_bar": 4}))
    skill.bus.on("ovos.jamband.background.start", band)
    skill.bus.on("ovos.jamband.background.stop", lambda m: stopped.append(m.data))
    skill.settings["music"] = "piano"
    skill.handle_routine(utterance("chair exercises"))
    assert asked[0]["style"] == "march" and asked[0]["tempo"] == 120 and asked[0]["volume"] == 0.45
    assert stopped == [{"finish": True, "source": skill.skill_id}]
    assert "Well done!" in skill.said[-1]


def test_no_band_no_music(skill):
    skill.settings["music"] = "funk"
    skill.bus.wait_for_response = lambda *a, **k: None
    skill.handle_routine(utterance("calm breathing"))
    assert skill.said[0] == "I couldn't start the music. Is the jam band installed?"
    assert skill.said[-1].startswith("Notice how calm")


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
