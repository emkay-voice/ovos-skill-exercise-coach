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

Chair exercises, an exercise band, balance by a chair and breathing, with a
moving picture of every exercise on the screen. Made for Emkay, works on
any OpenVoiceOS. See README.md.
"""
import base64
import json
import threading
from pathlib import Path

from ovos_bus_client.message import Message
from ovos_utils import classproperty
from ovos_utils.process_utils import RuntimeRequirements
from ovos_workshop.decorators import intent_handler
from ovos_workshop.intents import IntentBuilder
from ovos_workshop.skills import OVOSSkill

from .coach import Coach, Stopped, find_routine, join_list

HERE = Path(__file__).resolve().parent
IMAGES = HERE / "images"
STEP_MSG = "ovos.exercise_coach.step"
ENDED_MSG = "ovos.exercise_coach.ended"
WORKOUTS = ("chair", "band", "balance")
BREATHING = ("calm_breathing", "box_breathing", "sleep_breathing")
DEFAULTS = {
    "level": "normal",
    "rest_seconds": 5,
    "count_aloud": True,
    "show_pictures": True,
    "safety_note": True,
}


def _load(name):
    data = json.loads((HERE / name).read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


class ExerciseCoachSkill(OVOSSkill):

    @classproperty
    def runtime_requirements(self):
        # everything is on the device: no network needed at any time
        return RuntimeRequirements(
            internet_before_load=False, network_before_load=False,
            requires_internet=False, requires_network=False,
            no_internet_fallback=True, no_network_fallback=True)

    def initialize(self):
        self.exercises = _load("exercises.json")
        self.routines = _load("routines.json")
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._running = None
        self._gui_shown = False
        self._shown = 0

    # -- settings and language --------------------------------------------

    def _setting(self, key):
        return self.settings.get(key, DEFAULTS[key])

    def _flag(self, key):
        value = self._setting(key)
        if isinstance(value, str):
            return value.strip().lower() not in ("false", "0", "no", "off", "")
        return bool(value)

    def _rest_seconds(self):
        try:
            return max(0.0, min(60.0, float(self._setting("rest_seconds"))))
        except (TypeError, ValueError):
            return DEFAULTS["rest_seconds"]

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

    def _show(self, image, title, exercise=None):
        """Send the step on the bus and show the picture on the screen.

        The picture goes to the screen as an SVG data URI, as the system
        image page takes it. A small comment makes every one new, so the
        screen starts its movement from the beginning."""
        self.bus.emit(Message(STEP_MSG, {"routine": self._running, "exercise": exercise,
                                         "image": image, "title": title}))
        if not self._flag("show_pictures"):
            return
        self._shown += 1
        svg = (IMAGES / image).read_text(encoding="utf-8")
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

    def _end_screen(self):
        self.bus.emit(Message(ENDED_MSG, {"routine": self._running}))
        if self._gui_shown:
            self._gui_shown = False
            self.gui.release()

    # -- running a routine ---------------------------------------------------

    def _start(self, routine_id):
        texts = self._texts()
        with self._lock:
            if self._running:
                self.speak(texts["say"]["busy"])
                return
            self._running = routine_id
            self._stop_event.clear()
        coach = Coach(texts, self.exercises, self.routines,
                      say=self._say, show=self._show, number=self._number,
                      stop_event=self._stop_event,
                      level=str(self._setting("level")),
                      rest_seconds=self._rest_seconds(),
                      count_aloud=self._flag("count_aloud"),
                      safety_note=self._flag("safety_note"))
        try:
            coach.run(routine_id)
        except Stopped:
            pass
        finally:
            self._end_screen()
            with self._lock:
                self._running = None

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

    # -- stop ----------------------------------------------------------------

    def can_stop(self, message):
        return self._running is not None

    def stop(self):
        if self._running is None:
            return False
        self._stop_event.set()
        try:
            self.speak(self._texts()["say"]["stopped"])
        except Exception:
            pass
        return True
