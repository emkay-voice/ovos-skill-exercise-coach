"""The skill on a fake bus: intents, the screen, the bus and stop."""
from ovos_bus_client.message import Message


def utterance(text):
    return Message("test", {"utterance": text})


def test_routine_by_name_runs_with_pictures(skill):
    steps = []
    skill.bus.on("ovos.exercise_coach.step", lambda m: steps.append(m.data))
    ended = []
    skill.bus.on("ovos.exercise_coach.ended", lambda m: ended.append(m.data))
    skill.handle_routine(utterance("let's do box breathing"))
    assert skill.said[0].startswith("Four sides of four")
    assert skill.pages == ["SYSTEM_ImageFrame"]
    assert skill.gui["image"].startswith("data:image/svg+xml;base64,")
    assert steps[0]["image"] == "breathe_rest.svg" and steps[0]["routine"] == "box_breathing"
    assert ended == [{"routine": "box_breathing"}] and skill.released == 1
    assert skill._running is None


def test_general_ask_asks_which(skill):
    skill.answers.append("the chair one please, chair exercises")
    skill.handle_exercise(utterance("let's exercise"))
    assert skill.said[0].startswith("Which one would you like? chair exercises, band exercises or balance")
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
    assert skill.said == ["I can guide you through chair exercises, band exercises, balance exercises, "
                          "calm breathing, box breathing and four seven eight breathing."]


def test_numbers_in_words(skill):
    skill.handle_routine(utterance("chair exercises"))
    assert "twelve times." in [s.lower() for s in skill.said]
    assert "three" in skill.said


def test_stop(skill):
    assert not skill.can_stop(None) and skill.stop() is False
    skill._running = "chair"
    assert skill.can_stop(None)
    assert skill.stop() is True and skill._stop_event.is_set()
    assert skill.said[-1] == "Okay, we'll stop here."
