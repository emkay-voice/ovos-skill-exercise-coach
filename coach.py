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
sentence, showing a picture and saying a number, and a Controls object
through which a routine is stopped, paused, skipped or done again.

Timing: a repetition starts on the clock, not after the speech, so the
counting keeps the pace of the moving picture even when the voice is a
little slow. The music plays for the exercise itself, not while the coach
explains it or you rest: after "here we go" it starts with an intro, the
counting begins on the bar after it (`align` puts it on the bar line, and a
breath on the beat), and it ends on a last chord when the exercise does.
The picture moves from the first count, in the same time.
"""
import random
import re
import threading
import time

LEVELS = {"easier": 0.6, "normal": 1.0, "harder": 1.5}


class Stopped(Exception):
    """The routine was stopped."""


class Paused(Exception):
    """Pause was asked for."""


class Skipped(Exception):
    """Skip this exercise."""


class Again(Exception):
    """Do this exercise once more, from the start."""


class Controls:
    """What the user asks for while a routine runs. Every request wakes
    the coach at once, wherever it is waiting."""

    def __init__(self):
        self.wake = threading.Event()
        self.stopped = False
        self.paused = False
        self.skip = False
        self.again = False

    def _set(self, name, value=True):
        setattr(self, name, value)
        self.wake.set()

    def stop(self):
        self._set("stopped")

    def pause(self):
        self._set("paused")

    def resume(self):
        self._set("paused", False)

    def skip_exercise(self):
        self._set("skip")

    def do_again(self):
        self._set("again")

    def wait(self, seconds):
        """Wait, but wake as soon as something is asked for. True if woken."""
        woken = self.wake.wait(seconds) if seconds > 0 else self.wake.is_set()
        self.wake.clear()
        return woken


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
    def __init__(self, texts, exercises, routines, *, say, show, number, controls,
                 level="normal", rest_seconds=5, count_aloud=True, safety_note=True,
                 clock=time.monotonic, align=None, pick=None, music=None, face=None):
        """
        Args:
            texts: the language's coach.json.
            exercises, routines: exercises.json and routines.json.
            say: say(text), returns when it is said.
            show: show(image, title, exercise=None, countdown=None, step=None,
                paused=False) shows a picture from its beginning; countdown:
                seconds left of the exercise, step: (number, of how many).
            number: number(n) returns n as a word in the language.
            controls: a Controls.
            music: (begin, end) - the music for one exercise: begin(tempo) starts
                it with its intro and returns {"top" (the coach's clock, when
                the intro is over), "beat", "title"} or None for no music;
                align then puts the first count after the intro. end() lets
                it end on a last chord. None: no music.
            align: align(t, unit) -> the time on or after t that is on the
                music's next "bar" or "beat"; None without music.
            pick: chooses one of a phrase's ways of saying it (a list in
                coach.json), so the coach doesn't sound the same every time.
                Only the words around the training vary - cheering, moving
                on, resting, praise. The exercises themselves (their names,
                how they are done, how many) are always said the same way,
                so you know them again.
            face: face(name, seconds) shows an expression for a moment - happy
                as an exercise starts and when it is done, panting in the last
                ten seconds, proud when the routine is finished. None: no face.
        """
        self.texts, self.exercises, self.routines = texts, exercises, routines
        self._say, self._show, self._number = say, show, number
        self.controls = controls
        self.level = level if level in LEVELS else "normal"
        self.rest_seconds = rest_seconds
        self.count_aloud = count_aloud
        self.safety_note = safety_note
        self._clock = clock
        self._align = align or (lambda t, unit: t)
        self._music_begin, self._music_end = music or (lambda tempo=None: None, lambda: None)
        self._playing = None          # the music now playing ({"top", "beat", "title"}), or None
        self._pick = pick or (lambda options: random.choice(options))
        self._face = face or (lambda name, seconds=3: None)
        self.status = {}          # where we are, for "how many are left?"

    # -- small pieces ------------------------------------------------------

    def check(self, counting=False):
        """Raise what the user asked for. A pause outside the counting just
        waits here until "continue"."""
        c = self.controls
        if c.stopped:
            raise Stopped()
        if c.skip:
            c.skip = False
            raise Skipped()
        if c.again:
            c.again = False
            raise Again()
        if c.paused:
            if counting:
                raise Paused()
            self.wait_for_resume()

    def wait_for_resume(self):
        self._face("waiting", 4)
        self._say(self.phrase("paused"))
        while self.controls.paused and not self.controls.stopped:
            self.controls.wait(1.0)
        if self.controls.stopped:
            raise Stopped()
        self._say(self.phrase("continue"))

    def say(self, text, counting=False):
        self.check(counting)
        if text:
            self._say(text)
        self.check(counting)

    def phrase(self, key, **values):
        text = self.texts["say"][key]
        if isinstance(text, list):
            text = self._pick(text)
        text = text.format(**values)
        return text[:1].upper() + text[1:]

    def sleep(self, seconds, counting=False):
        end = self._clock() + seconds
        while True:
            self.check(counting)
            left = end - self._clock()
            if left <= 0:
                return
            self.controls.wait(left)

    def until(self, deadline, counting=False):
        self.sleep(deadline - self._clock(), counting)

    def show(self, image, title, exercise=None, **extra):
        self.check()
        self._show(image, title, exercise, **extra)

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
        self.show(f"{first}.svg", self.texts["exercises"][first]["name"], first, step=(1, len(steps)))
        self.say(words["intro"])
        self.say(words.get("needs", ""))
        if self.safety_note:
            self.say(self.phrase("safety"))
        index = 0
        while index < len(steps):
            try:
                self._exercise(steps, index)
            except Skipped:
                self._say(self.phrase("skipped"))
            except Again:
                self._say(self.phrase("again"))
                continue
            index += 1
            if index < len(steps):
                try:
                    self.say(self.phrase("rest"))
                    self.sleep(self.rest_seconds)
                except Skipped:
                    pass
                except Again:                  # "once more" in the rest: the one just done
                    self._say(self.phrase("again"))
                    index -= 1
        self.status = {}
        self.show("well_done.svg", words["name"])
        self._face("proud", 4)                 # for you: the routine is done
        self.say(words["outro"])

    def _exercise(self, steps, index):
        name, amount = steps[index]
        exercise = self.exercises[name]
        ex_words = self.texts["exercises"][name]
        title = ex_words["name"]
        amount = scaled(amount, self.level)
        hold = exercise.get("kind") == "hold"
        tempo = 1 if hold else exercise.get("tempo", 2)
        step = (index + 1, len(steps))
        self.status = {"exercise": name, "index": index, "of": len(steps), "done": 0, "total": amount,
                       "sides": 2 if exercise.get("sides") else 1, "side": 1}
        last = len(steps) - 1
        key = "first" if index == 0 else "last" if index == last else "next"
        # the movement shows while the coach explains it
        self.show(f"{name}.svg", title, name, step=step, motion=self._motion(name, False, self._clock()))
        self.say(self.phrase(key, name=title))
        for line in ex_words["how"]:
            self.say(line)
        if hold:
            self.say(self.phrase("hold_for", count=self._number(amount)))
        else:
            self.say(self.phrase("times_each_side" if exercise.get("sides") else "times",
                                 count=self._number(amount)))
        sides = [False, True] if exercise.get("sides") else [False]
        try:
            for side, other in enumerate(sides, start=1):
                self.status["side"] = side
                image = f"{name}_other.svg" if other else f"{name}.svg"
                # ready: the figure stands in the starting position until "one"
                self._ready(image, title, name, step, other)
                if not other:
                    self._face("happy", 3)     # here we go
                self.say(self.phrase("other_side" if other else "go"))
                # the music starts here, with its intro; "now" on the bar after it.
                # The other side: the music plays on, "three, two, one" to the bar
                self._lead_in(self._begin(tempo) if not other else self._playing, tempo, named=not other)
                self._count(amount, tempo, image, title, name, step, other)
                if hold:
                    self.say(self.phrase("relax"))
        finally:
            self._end()                        # a last chord; silence while resting
        self._face("happy", 3)
        self.say(self.phrase("cheer"))

    def _motion(self, name, other, start):
        """What moves on the screen: the exercise, from `start` (the
        coach's clock), one movement in the time of one repetition."""
        return {"exercise": name, "mirror": bool(other), "start": start,
                "tempo": float(self.exercises[name].get("tempo", 2))}

    def _count(self, total, tempo, image, title, name, step, other=False):
        """One number per repetition (or second), on the clock - and on the
        music's bar line. The picture moves in the same time: one movement
        each number. A pause stops it; "continue" takes it up at the
        repetition it was on."""
        n = 1
        while True:
            try:
                first = n
                start = self._align(self._clock(), "bar")
                self.until(start, counting=True)
                self.show(image, title, name, countdown=(total - first + 1) * tempo, step=step,
                          motion=self._motion(name, other, start))
                for k in range(first, total + 1):
                    self.until(start + (k - first) * tempo, counting=True)
                    n = k
                    self.status["done"] = k - 1
                    self._face_at(name, k, total, tempo)
                    if self.count_aloud:
                        last = k == total and total >= 5 and tempo >= 2
                        # "now!" on the first movement, then "two, three ..."
                        word = self.phrase("now") if k == first else \
                            self.phrase("last_rep") if last else self._number(k)
                        self.say(word, counting=True)
                        if total >= 8 and tempo >= 3 and k == total // 2:
                            self.say(self.phrase("halfway"), counting=True)
                self.until(start + (total - first + 1) * tempo, counting=True)
                self.status["done"] = total
                return
            except Paused:
                self._end()
                self._show(image, title, name, step=step, paused=True)
                self.wait_for_resume()
                self._ready(image, title, name, step, other)
                self._lead_in(self._begin(tempo), tempo, named=False)

    #: the hard part: the face pants from this many seconds before the end
    HARD_PART = 10

    def _face_at(self, name, k, total, tempo):
        """The face at repetition (or second) `k`: a look up or down where
        the exercise says so (exercises.json "look"), on the first; panting
        as the last ten seconds start - only in an exercise long enough to
        have a hard part."""
        look = self.exercises[name].get("look")
        if k == 1 and look:
            self._face(f"look-{look}", 3)
        left = (total - k + 1) * tempo
        if total * tempo >= 2 * self.HARD_PART and left <= self.HARD_PART < left + tempo:
            self._face("panting", 4)

    def _begin(self, tempo=None):
        """The music, with an intro long enough for its name and "three, two,
        one" in the time of a repetition (`tempo`)."""
        self._playing = self._music_begin(tempo) if tempo else self._music_begin()
        return self._playing

    def _end(self):
        self._playing = None
        self._music_end()

    def _ready(self, image, title, name, step, other=False):
        """The picture in the starting position, still: the movement starts
        on the first count (it was shown moving while it was explained)."""
        now = self._clock()
        self.show(image, title, name, step=step, motion=dict(self._motion(name, other, now), frozen=now))

    def _lead_in(self, music, tempo, named=True):
        """Before the first movement: what the music is ("get ready - the
        music is Can-can, as reggae"), while the band plays its intro; then
        "three, two, one" in the exercise's own time - a number each
        repetition's time - so "now!", the first movement, comes as the next
        one, on the bar the counting starts on, and "two" after it the same.
        Without music the same, on the clock. A pause here stops the music;
        it starts again after."""
        while True:
            try:
                if music and named and music.get("title"):
                    if music.get("style"):
                        words = self.phrase("music_intro_style", name=music["title"], style=music["style"])
                    else:
                        words = self.phrase("music_intro", name=music["title"])
                    self.say(words, counting=True)
                step = float(tempo)
                start = self._clock() + 3 * step
                if music:
                    start = self._align(start, "bar")
                for i in (3, 2, 1):
                    self.until(start - i * step, counting=True)
                    if self.count_aloud:
                        self.say(self._number(i), counting=True)
                self.until(start, counting=True)
                return
            except Paused:
                self._end()
                self.wait_for_resume()
                music, named = self._begin(tempo), False

    def _breathing(self, routine, words):
        title = words["name"]
        self.show("breathe_rest.svg", title)
        self.say(words["intro"])
        self.say(self.phrase("breathing_start"))
        rounds = scaled(routine.get("rounds", 4), self.level)
        pattern = routine["breathing"]
        done = 0
        self._begin()
        try:
            while done < rounds:
                self.status = {"breathing": True, "done": done, "total": rounds}
                try:
                    self._breath_round(pattern, title, (done + 1, rounds))
                    done += 1
                except Paused:
                    self._end()
                    self._show("breathe_rest.svg", title, paused=True)
                    self.wait_for_resume()
                    self._begin()
                except Again:
                    continue
                except Skipped:
                    break
        finally:
            self._end()
        self.status = {}
        self.show("breathe_rest.svg", title)
        self.say(words["outro"])

    def _breath_round(self, pattern, title, step):
        for phase, seconds in pattern:
            image = (f"breathe_{phase}_{seconds:g}.svg" if phase in ("in", "out")
                     else f"breathe_{phase}.svg")
            start = self._align(self._clock(), "beat")
            self.until(start, counting=True)
            self.show(image, title, step=step,
                      motion={"breath": phase, "seconds": float(seconds), "start": start})
            self.say(self.phrase({"in": "breathe_in", "out": "breathe_out"}.get(phase, phase)),
                     counting=True)
            for n in range(2, int(seconds) + 1):
                self.until(start + n - 1, counting=True)
                if self.count_aloud:
                    self.say(self._number(n), counting=True)
            self.until(start + seconds, counting=True)

    # -- "how many are left?" ---------------------------------------------

    def left(self):
        """What to say when asked how much is left."""
        s = self.status
        if not s:
            return ""
        if s.get("breathing"):
            return self.phrase("left_breaths", count=self._number(max(1, s["total"] - s["done"])))
        reps = (s["total"] - s["done"]) + (s["sides"] - s["side"]) * s["total"]
        parts = [self.phrase("left_reps", count=self._number(max(0, reps)))]
        after = s["of"] - s["index"] - 1
        parts.append(self.phrase("left_exercises", count=self._number(after)) if after
                     else self.phrase("left_last"))
        return " ".join(parts)
