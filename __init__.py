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

"""Exercise coach: guided exercises at home, by voice, with pictures.

Chair exercises, an exercise band, dumbbells, balance by a chair,
stretching, a standing workout and breathing, with a moving picture of
every exercise on the screen and, if you like, the jam band playing along.
Made for Emkay, works on any OpenVoiceOS. See README.md.
"""
import base64
import json
import math
import threading
import time
from pathlib import Path

from ovos_bus_client.message import Message
from ovos_utils import classproperty
from ovos_utils.process_utils import RuntimeRequirements
from ovos_workshop.decorators import intent_handler
from ovos_workshop.intents import IntentBuilder

try:
    from ovos_workshop.skills.converse import ConversationalSkill
except ImportError:                                  # older ovos-workshop
    from ovos_workshop.skills import OVOSSkill as ConversationalSkill

from .coach import Coach, Controls, Stopped, find_routine, join_list

HERE = Path(__file__).resolve().parent
IMAGES = HERE / "images"
STEP_MSG = "ovos.exercise_coach.step"
ENDED_MSG = "ovos.exercise_coach.ended"
WORKOUTS = ("chair", "band", "dumbbells", "balance", "standing", "stretching", "office_break", "morning")
BREATHING = ("calm_breathing", "box_breathing", "sleep_breathing")
DEFAULTS = {
    "level": "normal",
    "rest_seconds": 5,
    "count_aloud": True,
    "show_pictures": True,
    "safety_note": True,
    "music": "off",
    "music_volume": 45,
}
#: the music to choose from: the jam band's style and who plays. Every
#: workout is counted at 120 beats a minute; breathing at 60, a beat a second.
MUSIC = {
    "piano": ("march", ["bass", "piano"]),                       # the old gymnastics piano on the radio
    "radio": ("pop", ["drums", "bass", "piano", "strings"]),     # radio gymnastics, a bit more modern
    "funk": ("funk", ["drums", "bass", "guitar", "piano", "brass"]),
    "jazz": ("swing", ["drums", "bass", "piano", "sax"]),
}
WORKOUT_TEMPO, BREATHING_TEMPO = 120, 60
BREATHING_MUSIC = ("pop", ["strings"])
CONTROLS = ("resume", "pause", "skip", "again", "left")


def _load(name):
    data = json.loads((HERE / name).read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def overlay(svg, countdown=None, step=None, paused=False):
    """The picture with what the screen adds on top, all without words: the
    exercise's number ("3/7"), the seconds left and a bar running out, and
    two bars for "paused"."""
    extra = ""
    if step:
        extra += (f'<text x="16" y="34" fill="#888" font-size="24" font-family="system-ui,sans-serif">'
                  f'{int(step[0])}/{int(step[1])}</text>')
    if countdown and not paused:
        total = int(math.ceil(countdown))
        extra += (f'<rect x="20" y="388" width="360" height="6" rx="3" fill="#22a7f0">'
                  f'<animate attributeName="width" values="360;0" dur="{countdown:g}s" fill="freeze"/></rect>')
        for s in range(total, 0, -1):
            start = total - s
            extra += (f'<text x="384" y="44" text-anchor="end" fill="#fff" font-size="38" '
                      f'font-family="system-ui,sans-serif" visibility="hidden">{s}'
                      f'<set attributeName="visibility" to="visible" begin="{start}s" dur="1s"/></text>')
    if paused:
        extra += ('<g fill="#fff" fill-opacity=".85" stroke="#000" stroke-width="6">'
                  '<rect x="160" y="140" width="30" height="110" rx="8"/>'
                  '<rect x="210" y="140" width="30" height="110" rx="8"/></g>')
    return svg.replace("</svg>", extra + "</svg>")


class ExerciseCoachSkill(ConversationalSkill):

    @classproperty
    def runtime_requirements(self):
        # everything is on the device: no network needed at any time
        return RuntimeRequirements(
            internet_before_load=False, network_before_load=False,
            requires_internet=False, requires_network=False,
            no_internet_fallback=True, no_network_fallback=True)

    def __init__(self, *args, **kwargs):
        # before OVOSSkill's own setup: OVOS may ask can_converse early
        self._running = None
        self._coach = None
        self._controls = Controls()
        self._lock = threading.Lock()
        self._gui_shown = False
        self._shown = 0
        self._clock = time.monotonic          # the coach's clock (the tests use their own)
        super().__init__(*args, **kwargs)

    def initialize(self):
        self.exercises = _load("exercises.json")
        self.routines = _load("routines.json")

    # -- settings and language --------------------------------------------

    def _setting(self, key):
        return self.settings.get(key, DEFAULTS[key])

    def _flag(self, key):
        value = self._setting(key)
        if isinstance(value, str):
            return value.strip().lower() not in ("false", "0", "no", "off", "")
        return bool(value)

    def _number_setting(self, key, low, high):
        try:
            return max(low, min(high, float(self._setting(key))))
        except (TypeError, ValueError):
            return DEFAULTS[key]

    def _texts(self):
        return self.resources.load_json_file("coach.json")

    def _number(self, n):
        try:
            from ovos_number_parser import pronounce_number
            return pronounce_number(n, lang=self.lang) or str(n)
        except Exception:
            return str(n)

    def _names(self, texts, ids):
        return [texts["routines"][i]["name"] for i in ids]

    # -- what the coach does through OVOS ----------------------------------

    def _say(self, text):
        self.speak(text, wait=True)

    def _show(self, image, title, exercise=None, countdown=None, step=None, paused=False):
        """Send the step on the bus and show the picture on the screen.

        The picture goes to the screen as an SVG data URI, as the system
        image page takes it. A small comment makes every one new, so the
        screen starts its movement from the beginning."""
        self.bus.emit(Message(STEP_MSG, {"routine": self._running, "exercise": exercise, "image": image,
                                         "title": title, "seconds": countdown,
                                         "step": list(step) if step else None, "paused": paused}))
        self._keep_active()
        if not self._flag("show_pictures"):
            return
        self._shown += 1
        svg = overlay((IMAGES / image).read_text(encoding="utf-8"), countdown, step, paused)
        svg = svg.replace("</svg>", f"<!--{self._shown}--></svg>")
        self.gui["image"] = "data:image/svg+xml;base64," + base64.b64encode(
            svg.encode("utf-8")).decode("ascii")
        self.gui["title"] = title
        self.gui["caption"] = ""
        self.gui["fill"] = "PreserveAspectFit"
        self.gui["background_color"] = "#000000"
        if not self._gui_shown:
            self.gui.show_page("SYSTEM_ImageFrame", override_idle=True)
            self._gui_shown = True

    def _keep_active(self):
        """What is said goes to the coach first (pause, skip, ...) while it runs."""
        activate = getattr(self, "activate", None)
        if activate:
            try:
                activate()
            except Exception:
                pass

    def _end_screen(self):
        self.bus.emit(Message(ENDED_MSG, {"routine": self._running}))
        if self._gui_shown:
            self._gui_shown = False
            self.gui.release()

    # -- music: the jam band plays along -----------------------------------

    def _music_start(self, routine_id, texts):
        """Ask the jam band for music under the routine; the function that
        puts a time on its beat, or None (no music)."""
        choice = str(self._setting("music")).lower()
        if choice not in MUSIC:
            return None
        breathing = "breathing" in self.routines[routine_id]
        style, parts = BREATHING_MUSIC if breathing else MUSIC[choice]
        answer = self.bus.wait_for_response(
            Message("ovos.jamband.background.start", {
                "style": style, "parts": parts,
                "tempo": BREATHING_TEMPO if breathing else WORKOUT_TEMPO,
                "volume": self._number_setting("music_volume", 0, 100) / 100,
                "source": self.skill_id}),
            "ovos.jamband.background.start.response", timeout=5)
        data = answer.data if answer else {}
        if not data.get("ok"):
            if data.get("error") != "busy":      # you are jamming: no need to say anything
                self.speak(texts["say"]["no_music"])
            return None
        beat = 60.0 / float(data["tempo"])
        bar = beat * int(data.get("beats_per_bar", 4))
        # the band's clock is the wall clock; the coach's is the monotonic one
        base = float(data["bar_start"]) - time.time() + time.monotonic()

        def align(t, unit):
            step = bar if unit == "bar" else beat
            if t <= base:
                return base
            return base + math.ceil((t - base) / step - 1e-9) * step
        return align

    def _music_stop(self, finish):
        self.bus.emit(Message("ovos.jamband.background.stop", {"finish": finish,
                                                               "source": self.skill_id}))

    # -- running a routine ---------------------------------------------------

    def _start(self, routine_id):
        texts = self._texts()
        with self._lock:
            if self._running:
                self.speak(texts["say"]["busy"])
                return
            self._running = routine_id
            self._controls = Controls()
        align = self._music_start(routine_id, texts)
        self._coach = Coach(texts, self.exercises, self.routines,
                            say=self._say, show=self._show, number=self._number,
                            controls=self._controls, align=align, clock=self._clock,
                            level=str(self._setting("level")),
                            rest_seconds=self._number_setting("rest_seconds", 0, 60),
                            count_aloud=self._flag("count_aloud"),
                            safety_note=self._flag("safety_note"))
        finished = False
        try:
            self._coach.run(routine_id)
            finished = True
        except Stopped:
            pass
        finally:
            if align:
                self._music_stop(finish=finished)
            self._end_screen()
            with self._lock:
                self._running = None
                self._coach = None

    def _ask(self, texts, ids, key):
        """Ask which routine, out of `ids`. None if no answer matched."""
        names = join_list(self._names(texts, ids), texts["say"]["or"])
        self.speak(texts["say"][key].format(list=names), wait=True)
        answer = self.get_response()
        return find_routine(answer, texts, among=ids) if answer else None

    def _start_from(self, message, ids, key):
        texts = self._texts()
        utterance = message.data.get("utterance", "")
        routine_id = find_routine(utterance, texts, among=ids) or self._ask(texts, ids, key)
        if routine_id is None:
            self.speak(texts["say"]["unknown"])
            return
        self._start(routine_id)

    # -- intents -------------------------------------------------------------

    @intent_handler(IntentBuilder("ExerciseCoachRoutine").require("routine"))
    def handle_routine(self, message):
        self._start_from(message, list(self.routines), "which")

    @intent_handler("exercise.intent")
    def handle_exercise(self, message):
        self._start_from(message, WORKOUTS, "which")

    @intent_handler("breathing.intent")
    def handle_breathing(self, message):
        self._start_from(message, BREATHING, "which_breathing")

    @intent_handler("list.intent")
    def handle_list(self, message):
        texts = self._texts()
        names = join_list(self._names(texts, list(self.routines)), texts["say"]["and"])
        self.speak(texts["say"]["list"].format(list=names))

    # -- while a routine runs: pause, continue, skip, once more, how much is left

    def _control_word(self, utterance):
        for name in CONTROLS:
            if self.voc_match(utterance, name):
                return name
        return None

    def can_converse(self, message=None):
        if self._running is None or message is None:
            return False
        return any(self._control_word(u) for u in message.data.get("utterances") or [])

    def converse(self, message=None):
        if self._running is None or message is None:
            return False
        for utterance in message.data.get("utterances") or []:
            word = self._control_word(utterance)
            if not word:
                continue
            c = self._controls
            if word == "pause":
                c.pause()
            elif word == "resume":
                c.resume()
            elif word == "skip":
                c.skip_exercise()
            elif word == "again":
                c.do_again()
            elif word == "left" and self._coach:
                self.speak(self._coach.left())
            return True
        return False

    # -- stop ----------------------------------------------------------------

    def can_stop(self, message):
        return self._running is not None

    def stop(self):
        if self._running is None:
            return False
        self._controls.stop()
        try:
            self.speak(self._texts()["say"]["stopped"])
        except Exception:
            pass
        return True
