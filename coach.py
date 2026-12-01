# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""The coach: runs one routine, step by step, in time with the pictures.

Nothing here knows about OVOS. The skill hands in what to do for saying a
sentence, showing a picture and saying a number, and an event that stops
the routine at the next sentence or pause.

Timing: a repetition starts on the clock, not after the speech, so the
counting keeps the pace of the moving picture even when the voice is a
little slow. The picture is shown again (and so starts again) right when
the counting starts.
"""
import re
import time

LEVELS = {"easier": 0.6, "normal": 1.0, "harder": 1.5}


class Stopped(Exception):
    """The routine was stopped."""


def normalize(text):
    """Lower case, dashes and digits spaced out, single spaces."""
    text = str(text or "").lower().replace("-", " ")
    text = re.sub(r"(\d)", r" \1 ", text)
    return " ".join(re.sub(r"[^\w ]", " ", text).split())


def find_routine(utterance, texts, among=None):
    """The routine the utterance names, by the names in coach.json, or None.
    The longest name found wins, so "box breathing" beats "breathing"."""
    utt = f" {normalize(utterance)} "
    best, best_len = None, 0
    for routine_id, words in texts["routines"].items():
        if among is not None and routine_id not in among:
            continue
        for name in [words["name"]] + list(words.get("names", [])):
            name = normalize(name)
            if name and f" {name} " in utt and len(name) > best_len:
                best, best_len = routine_id, len(name)
    return best


def join_list(items, word):
    """'a, b or c' with the language's own word for or/and."""
    items = list(items)
    if len(items) < 2:
        return "".join(items)
    return f"{', '.join(items[:-1])} {word} {items[-1]}"


def scaled(amount, level):
    return max(1, round(amount * LEVELS.get(level, 1.0)))


class Coach:
    def __init__(self, texts, exercises, routines, *, say, show, number, stop_event,
                 level="normal", rest_seconds=5, count_aloud=True, safety_note=True,
                 clock=time.monotonic):
        """
        Args:
            texts: the language's coach.json.
            exercises, routines: exercises.json and routines.json.
            say: say(text), returns when it is said.
            show: show(image, title, exercise) shows a picture, starting it
                from the beginning.
            number: number(n) returns n as a word in the language.
            stop_event: a threading.Event; when set, the routine stops.
        """
        self.texts, self.exercises, self.routines = texts, exercises, routines
        self._say, self._show, self._number = say, show, number
        self._stop = stop_event
        self.level = level if level in LEVELS else "normal"
        self.rest_seconds = rest_seconds
        self.count_aloud = count_aloud
        self.safety_note = safety_note
        self._clock = clock

    # -- small pieces ------------------------------------------------------

    def say(self, text):
        if self._stop.is_set():
            raise Stopped()
        if text:
            self._say(text)

    def phrase(self, key, **values):
        text = self.texts["say"][key].format(**values)
        return text[:1].upper() + text[1:]

    def sleep(self, seconds):
        if seconds > 0 and self._stop.wait(seconds):
            raise Stopped()
        if self._stop.is_set():
            raise Stopped()

    def until(self, deadline):
        self.sleep(deadline - self._clock())

    def show(self, image, title, exercise=None):
        if self._stop.is_set():
            raise Stopped()
        self._show(image, title, exercise)

    # -- routines ----------------------------------------------------------

    def run(self, routine_id):
        routine = self.routines[routine_id]
        words = self.texts["routines"][routine_id]
        if "breathing" in routine:
            self._breathing(routine, words)
        else:
            self._workout(routine, words)

    def _workout(self, routine, words):
        steps = routine["steps"]
        first = steps[0][0]
        self.show(f"{first}.svg", self.texts["exercises"][first]["name"], first)
        self.say(words["intro"])
        self.say(words.get("needs", ""))
        if self.safety_note:
            self.say(self.phrase("safety"))
        last = len(steps) - 1
        for index, (name, amount) in enumerate(steps):
            exercise = self.exercises[name]
            ex_words = self.texts["exercises"][name]
            title = ex_words["name"]
            amount = scaled(amount, self.level)
            key = "first" if index == 0 else "last" if index == last else "next"
            self.show(f"{name}.svg", title, name)
            self.say(self.phrase(key, name=title))
            for line in ex_words["how"]:
                self.say(line)
            hold = exercise.get("kind") == "hold"
            if hold:
                self.say(self.phrase("hold_for", count=self._number(amount)))
            else:
                self.say(self.phrase("times_each_side" if exercise.get("sides") else "times",
                                     count=self._number(amount)))
            sides = [False, True] if exercise.get("sides") else [False]
            for other in sides:
                image = f"{name}_other.svg" if other else f"{name}.svg"
                self.say(self.phrase("other_side" if other else "go"))
                self.show(image, title, name)
                if hold:
                    self._count(amount, 1)
                    self.say(self.phrase("relax"))
                else:
                    self._count(amount, exercise.get("tempo", 2))
            if index < last:
                self.say(self.phrase("rest"))
                self.sleep(self.rest_seconds)
        self.say(words["outro"])

    def _count(self, total, tempo):
        """One number per repetition (or second), on the clock."""
        start = self._clock()
        for n in range(1, total + 1):
            self.until(start + (n - 1) * tempo)
            if self.count_aloud:
                self.say(self._number(n))
        self.until(start + total * tempo)

    def _breathing(self, routine, words):
        title = words["name"]
        self.show("breathe_rest.svg", title)
        self.say(words["intro"])
        self.say(self.phrase("breathing_start"))
        rounds = scaled(routine.get("rounds", 4), self.level)
        for _ in range(rounds):
            for phase, seconds in routine["breathing"]:
                image = (f"breathe_{phase}_{seconds:g}.svg" if phase in ("in", "out")
                         else f"breathe_{phase}.svg")
                start = self._clock()
                self.show(image, title)
                self.say(self.phrase({"in": "breathe_in", "out": "breathe_out"}.get(phase, phase)))
                for n in range(2, int(seconds) + 1):
                    self.until(start + n - 1)
                    if self.count_aloud:
                        self.say(self._number(n))
                self.until(start + seconds)
        self.show("breathe_rest.svg", title)
        self.say(words["outro"])
