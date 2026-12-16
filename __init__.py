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
It keeps a log, so it can tell you how your week is going, and it can remind
you to move every day, or take a short break every so often while you work.
Made for Emkay, works on any OpenVoiceOS.
See README.md.
"""
import base64
import datetime
import json
import math
import random
import threading
import time
from pathlib import Path

from ovos_bus_client.message import Message
from ovos_patient_listening import PatientListening
from ovos_utils import classproperty
from ovos_utils.process_utils import RuntimeRequirements
from ovos_workshop.decorators import intent_handler
from ovos_workshop.intents import IntentBuilder

try:
    from ovos_workshop.skills.converse import ConversationalSkill
except ImportError:                                  # older ovos-workshop
    from ovos_workshop.skills import OVOSSkill as ConversationalSkill

from .coach import Coach, Controls, Stopped, find_routine, join_list
from .drawing import breath_frame, frame, is_loop

HERE = Path(__file__).resolve().parent
IMAGES = HERE / "images"
BUS = "ovos.exercise_coach."
STEP_MSG = BUS + "step"
#: the face's expressions (ovos-gui-web draws them; other GUIs ignore the message)
FACE = "ovos.face.expression"
#: how often a moving picture gets a new frame (seconds)
FRAME_SECONDS = 0.25
ENDED_MSG = BUS + "ended"
WORKOUTS = ("chair", "band", "dumbbells", "balance", "standing", "stretching", "office_break", "morning")
BREATHING = ("calm_breathing", "box_breathing", "sleep_breathing")
#: what "surprise me" picks from: nothing that needs a band or weights
SURPRISES = ("chair", "standing", "stretching", "office_break", "morning")
#: after these, the coach offers a minute of calm breathing
COOL_DOWN_AFTER = ("chair", "band", "dumbbells", "balance", "standing", "morning")
DEFAULTS = {
    "level": "normal",
    "rest_seconds": 5,
    "count_aloud": True,
    "show_pictures": True,
    "safety_note": True,
    "music": "auto",
    "music_volume": 30,
    "cool_down": True,
    "reminder_time": "",
    "reminder_routine": "morning",
    "break_minutes": 0,
    "break_from": "08:00",
    "break_to": "16:00",
}
#: the break while you work: what it does, and when "In 10 minutes" comes back
BREAK_ROUTINE = "office_break"
BREAK_ID = "exercise_coach.break"
LATER_MINUTES = 10
#: the music to choose from: the jam band's style and who plays. Every
#: workout is counted at 120 beats a minute; breathing at 60, a beat a second.
MUSIC = {
    "piano": ("march", ["piano", "bass"]),                       # the old gymnastics piano on the radio
    "radio": ("pop", ["drums", "bass", "piano", "strings"]),     # radio gymnastics, a bit more modern
    "funk": ("funk", ["drums", "bass", "guitar", "piano", "brass"]),
    "jazz": ("swing", ["drums", "bass", "piano", "sax"]),
    "march": ("march", ["drums", "bass", "piano", "brass"]),    # a brass band
    "rock": ("rock", ["drums", "bass", "guitar", "organ"]),
    "reggae": ("reggae", ["drums", "bass", "guitar", "organ"]),
    "disco": ("disco", ["drums", "bass", "strings", "guitar", "brass"]),
    "blues": ("blues", ["drums", "bass", "piano", "guitar", "organ"]),
    "bossa": ("bossa", ["drums", "bass", "guitar", "piano", "sax"]),
    "tango": ("tango", ["bandoneon", "bass", "piano", "strings"]),
    # the dances (ovos-skill-jamband 0.3.0a9): played at the workout's tempo like the rest;
    # the Viennese waltz before the waltz, so "a Viennese waltz" is not taken for a waltz
    "viennese_waltz": ("viennese_waltz", ["piano", "bass", "strings", "brass", "drums"]),
    "waltz": ("waltz", ["piano", "bass", "strings", "drums", "sax"]),
    "polka": ("polka", ["drums", "bass", "bandoneon", "brass", "sax"]),
    "chacha": ("chacha", ["drums", "bass", "piano", "sax", "strings"]),
    "salsa": ("salsa", ["drums", "piano", "bass", "brass", "sax"]),
    "rumba": ("rumba", ["drums", "guitar", "bass", "strings", "piano"]),
    "country": ("country", ["drums", "bass", "guitar", "piano", "strings"]),
    "quadrille": ("quadrille", ["piano", "bass", "strings", "sax", "drums"]),
}
#: beats in a bar, where it is not four
BEATS_PER_BAR = {"viennese_waltz": 3, "waltz": 3, "polka": 2, "quadrille": 2}
DEFAULT_MUSIC = "piano"
#: the tour plays a few bars of these styles
TOUR_SAMPLES = ("piano", "funk", "reggae")
SAMPLE_SECONDS = 6.0
RING_SECONDS = 1.5

#: with the setting "auto" the coach chooses: one of these for the routine
ROUTINE_MUSIC = {
    "chair": ("piano", "jazz", "march", "bossa", "waltz", "polka"),
    "morning": ("radio", "piano", "rock", "march", "polka", "country"),
    "standing": ("radio", "funk", "rock", "disco", "salsa", "chacha"),
    "band": ("funk", "disco", "rock", "country", "salsa"),
    "dumbbells": ("funk", "rock", "disco", "salsa"),
    "balance": ("piano", "jazz", "bossa", "tango", "waltz", "rumba"),
    "stretching": ("jazz", "bossa", "blues", "reggae", "rumba", "waltz"),
    "office_break": ("jazz", "funk", "reggae", "bossa", "chacha", "quadrille"),
}
WORKOUT_TEMPO, BREATHING_TEMPO = 120, 60
BREATHING_MUSIC = ("pop", ["strings"])
#: bars of music before the first count of an exercise
INTRO_BARS = 4               # at least; the band builds up in it: a part comes in each bar
#: seconds the coach takes to say what the music is, before "three, two, one"
NAMING_SECONDS = 4.0
#: the coach's own themes (tunes/*.json, as the jam band's tune files),
#: played about this often; the rest of the time a tune of the band's library
OWN_SHARE = 0.5
BREATHING_INTRO_BARS = 1
CONTROLS = ("resume", "pause", "skip", "again", "left")
HISTORY_KEEP = 1000


class _TourStopped(Exception):
    """"Stop" during the tour."""


def _own_tunes():
    """The coach's own themes, for the jam band ("own" in background.start)."""
    tunes = {}
    for path in sorted((HERE / "tunes").glob("*.json")):
        tune = json.loads(path.read_text(encoding="utf-8"))
        tune["id"] = f"coach:{path.stem}"
        tunes[tune["id"]] = tune
    return tunes


OWN_TUNES = _own_tunes()


def _load(name):
    data = json.loads((HERE / name).read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def overlay(svg, left=None, total=None, step=None, paused=False):
    """The picture with what the screen adds on top, all without words: the
    exercise's number ("3/7"), the seconds left (`left` of `total`) and a
    bar running out, and two bars for "paused". Drawn anew for every frame,
    so it needs no animation from the screen."""
    extra = ""
    if step:
        extra += (f'<text x="16" y="34" fill="#888" font-size="24" font-family="system-ui,sans-serif">'
                  f'{int(step[0])}/{int(step[1])}</text>')
    if left is not None and total and not paused:
        left = min(max(left, 0.0), total)
        extra += f'<rect x="20" y="388" width="{360 * left / total:.1f}" height="6" rx="3" fill="#22a7f0"/>'
        if left > 0:
            extra += (f'<text x="384" y="44" text-anchor="end" fill="#fff" font-size="38" '
                      f'font-family="system-ui,sans-serif">{int(math.ceil(left - 1e-6))}</text>')
    if paused:
        extra += ('<g fill="#fff" fill-opacity=".85" stroke="#000" stroke-width="6">'
                  '<rect x="160" y="140" width="30" height="110" rx="8"/>'
                  '<rect x="210" y="140" width="30" height="110" rx="8"/></g>')
    return svg.replace("</svg>", extra + "</svg>")


def still(motion, now):
    """The picture of a movement (see Coach._motion) at `now`, as an SVG
    without SMIL - or None when there is nothing to move."""
    if not motion:
        return None
    t = max(0.0, now - motion["start"])
    if "exercise" in motion:
        return frame(motion["exercise"], t / max(motion["tempo"], 0.1), motion.get("mirror", False))
    seconds = max(motion["seconds"], 0.1)
    return breath_frame(motion["breath"], t / seconds, seconds)


def moves_at(motion, now):
    """Does the picture still change after `now`?"""
    if not motion:
        return False
    t = now - motion["start"]
    if "exercise" in motion:
        return is_loop(motion["exercise"]) or t < motion["tempo"]
    return motion["breath"].startswith("hold") or t < motion["seconds"]


def week_stats(history, now=None):
    """This week's workouts (Monday first), their minutes, the days in a row
    up to today (or yesterday) with one, and all of them."""
    now = now or datetime.datetime.now().astimezone()
    monday = (now - datetime.timedelta(days=now.weekday())).date()
    done = [h for h in history if h.get("completed")]
    days = {datetime.datetime.fromtimestamp(h["when"]).astimezone().date() for h in done}
    this_week = [h for h in done if datetime.datetime.fromtimestamp(h["when"]).astimezone().date() >= monday]
    streak, day = 0, now.date()
    if day not in days:
        day -= datetime.timedelta(days=1)
    while day in days:
        streak += 1
        day -= datetime.timedelta(days=1)
    return {"week_count": len(this_week),
            "week_minutes": round(sum(h.get("seconds", 0) for h in this_week) / 60),
            "streak": streak, "total": len(done),
            "last": max((h["when"] for h in done), default=None)}


class ExerciseCoachSkill(PatientListening, ConversationalSkill):
    answer_seconds = 30            # quiet seconds before a reminder (ovos-patient-listening)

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
        self._film = None            # the picture on the screen, and how it moves
        self._film_id = 0
        self._film_lock = threading.Lock()
        self._last_frame = None
        self._shown_frames = 0
        self._clock = time.monotonic          # the coach's clock (the tests use their own)
        self._music = None                    # what plays: {"choice", "base", "top", "beat", "bar"}
        self._choice = None                   # the routine's music (a key of MUSIC), or None
        self._choice_asked = False            # asked for (said or set), not chosen by the coach
        self._volume_now = 0.3
        self._tunes = []                      # the tunes played, the last ones not again
        self._touring = False                 # the tour of the workouts is on
        self._tour_stop = threading.Event()
        self._break_open = False              # a break was offered and not answered yet
        super().__init__(*args, **kwargs)

    def initialize(self):
        self.exercises = _load("exercises.json")
        self.routines = _load("routines.json")
        for msg_type, handler in (("stats", self.handle_panel_stats),
                                  ("history", self.handle_panel_history),
                                  ("routines", self.handle_panel_routines),
                                  ("start", self.handle_panel_start),
                                  ("stop", self.handle_panel_stop)):
            self.add_event(BUS + msg_type, handler)
        self.add_event("ovos.attention.action", self.handle_attention_action)
        self.settings_change_callback = self._schedule_reminder
        self._schedule_reminder()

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

    def _say_text(self, texts, key, **values):
        text = texts["say"][key]
        if isinstance(text, list):
            text = random.choice(text)
        return text.format(**values)

    def _number(self, n):
        try:
            from ovos_number_parser import pronounce_number
            return pronounce_number(n, lang=self.lang) or str(n)
        except Exception:
            return str(n)

    def _names(self, texts, ids):
        return [texts["routines"][i]["name"] for i in ids]

    def _yes(self, texts, question):
        """Ask a yes/no question: True, False, or None (no answer)."""
        self.speak(question, wait=True)
        answer = self.ask_patiently(reminders=0)   # heard without the wake word (never during the music)
        if not answer:
            return None
        if self.voc_match(answer, "no"):
            return False
        if self.voc_match(answer, "yes"):
            return True
        return None

    # -- what the coach does through OVOS ----------------------------------

    def _say(self, text):
        self.speak(text, wait=True)

    def _face(self, name, seconds=3):
        """The face for a moment: cheering, panting, proud of you. While the
        coach's own picture fills the screen, the face is the corner badge -
        the expression shows there too."""
        self.bus.emit(Message(FACE, {"name": name, "seconds": seconds}))

    def _show(self, image, title, exercise=None, countdown=None, step=None, paused=False, motion=None):
        """Send the step on the bus and show the picture on the screen.

        The picture goes to the screen as an SVG data URI, as the system
        image page takes it. Not every screen plays an animated SVG (the
        Mark II's do not), so a picture that moves is sent as frames: a
        still, a few times a second (_film), in time with the counting -
        the same on every screen. A pause keeps the frame it was on."""
        self.bus.emit(Message(STEP_MSG, {"routine": self._running, "exercise": exercise, "image": image,
                                         "title": title, "seconds": countdown,
                                         "step": list(step) if step else None, "paused": paused}))
        self._keep_active()
        if not self._flag("show_pictures"):
            return
        now = self._clock()
        with self._film_lock:
            last = self._film
            if paused and last and last.get("motion") and motion is None:
                motion = dict(last["motion"], frozen=now)
            self._film_id += 1
            self._film = {"id": self._film_id, "image": image, "motion": motion, "step": step,
                          "paused": paused, "total": countdown,
                          "until": now + countdown if countdown else None}
        self.gui["title"] = title
        self.gui["caption"] = ""
        self.gui["fill"] = "PreserveAspectFit"
        self.gui["background_color"] = "#000000"
        self._next_frame(self._film_id)
        if not self._gui_shown:
            self.gui.show_page("SYSTEM_ImageFrame", override_idle=True)
            self._gui_shown = True

    def _next_frame(self, film_id):
        """Draw the film's frame for now, and ask for the next one while it
        moves. A newer picture (another film) ends this one."""
        with self._film_lock:
            film = self._film
            if not film or film["id"] != film_id:
                return
            now = self._clock()
            motion = film["motion"]
            at = motion.get("frozen", now) if motion else now
            left = film["until"] - now if film["until"] is not None else None
            if motion and "exercise" in motion and left is not None and left <= 0:
                at = motion["start"]           # done: back in the starting position
            svg = still(motion, at) or (IMAGES / film["image"]).read_text(encoding="utf-8")
            svg = overlay(svg, left, film["total"], film["step"], film["paused"])
            data = "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")
            more = (not film["paused"] and motion is not None and "frozen" not in motion
                    and (moves_at(motion, now) or (left is not None and left > 0)))
            if more and film["until"] is not None and left <= 0:
                more = False
        if data != self._last_frame:
            self._last_frame = data
            self._shown_frames += 1
            self.gui["image"] = data
        if more:
            self._later(FRAME_SECONDS, self._next_frame, film_id)

    def _later(self, seconds, fn, *args):
        """fn(*args) in `seconds`, beside the coach (on Emkay, on the
        browser's event loop)."""
        timer = threading.Timer(seconds, fn, args)
        timer.daemon = True
        timer.start()

    def _end_film(self):
        with self._film_lock:
            self._film_id += 1
            self._film = None

    def _keep_active(self):
        """What is said goes to the coach first (pause, skip, music...) while it runs."""
        activate = getattr(self, "activate", None)
        if activate:
            try:
                activate()
            except Exception:
                pass

    def _end_screen(self, routine_id):
        self.bus.emit(Message(ENDED_MSG, {"routine": routine_id}))
        self._end_film()
        if self._gui_shown:
            self._gui_shown = False
            self._last_frame = None
            self.gui.release()

    # -- music: the jam band plays along -----------------------------------

    def _band_here(self):
        """Is the jam band installed? It answers its status at once."""
        answer = self.bus.wait_for_response(Message("ovos.jamband.background.status"),
                                            "ovos.jamband.background.status.response", timeout=1.5)
        return answer is not None

    def _style_in(self, utterance):
        for choice in MUSIC:
            if self.voc_match(utterance or "", f"style_{choice}"):
                return choice
        return None

    def _music_choice(self, routine_id, utterance):
        """The music for this routine: (a choice in MUSIC or None, whether
        it was asked for). What was said ("... with funk", "... without
        music") wins over the setting; with the setting "auto" (or the old
        "ask") the coach chooses - when the jam band is here. Nobody is
        asked: which music is hard to answer before you have heard it."""
        utterance = utterance or ""
        if self.voc_match(utterance, "music_off"):
            return None, False
        said = self._style_in(utterance)
        if said:
            return said, True
        setting = str(self._setting("music")).lower()
        wants = bool(self.voc_match(utterance, "music_on"))
        if setting in MUSIC:
            return setting, True
        if setting == "off" and not wants:
            return None, False
        if not wants and not self._band_here():
            return None, False
        return random.choice(ROUTINE_MUSIC.get(routine_id, tuple(MUSIC))), wants

    def _music_begin(self, tempo=None):
        """The music for one exercise (or a breathing session): from its
        intro; the counting starts on the bar after it (_align). Called by
        the coach after "here we go"."""
        choice = self._choice
        if not choice or not self._running:
            return None
        texts = self._texts()
        breathing = "breathing" in self.routines.get(self._running, {})
        style, parts = BREATHING_MUSIC if breathing else MUSIC[choice]
        volume = self._volume_now
        data = {"style": style, "parts": parts, "volume": volume, "source": self.skill_id,
                "tempo": BREATHING_TEMPO if breathing else WORKOUT_TEMPO,
                "intro": BREATHING_INTRO_BARS if breathing else self._intro_bars(tempo, BEATS_PER_BAR.get(choice, 4)),
                "steady": True,
                "lang": self.lang}
        if not breathing:
            data.update(self._tune_wish())
        answer = self.bus.wait_for_response(Message("ovos.jamband.background.start", data),
                                            "ovos.jamband.background.start.response", timeout=5)
        data = answer.data if answer else {}
        if not data.get("ok"):
            error = data.get("error")
            if self._choice_asked and error != "busy":     # busy: you are jamming yourself
                # no_midi: the band is there, its instrument is not; no answer:
                # no jam band, or one from before it could play along (0.3.0a6)
                self.speak(self._say_text(texts, "no_instrument" if error == "no_midi" else "no_music"))
            self._choice = None                  # not again for every exercise
            self._music = None
            return None
        if data.get("tune"):
            self._tunes.append(data["tune"])
        beat = 60.0 / float(data["tempo"])
        bar = beat * int(data.get("beats_per_bar", 4))
        # the band's clock is the wall clock; the coach's is the monotonic one
        base = float(data["bar_start"]) - time.time() + self._clock()
        top = base + (float(data["top_start"]) - float(data["bar_start"]) if "top_start" in data
                      else 0.0)
        self._music = {"choice": choice, "beat": beat, "bar": bar, "base": base, "top": top}
        # the style is named with the tune ("Can-can, as reggae"), unless it is
        # the coach's own theme in a style it was written for
        tune = str(data.get("tune") or "")
        at_home = choice in OWN_TUNES.get(tune, {}).get("styles", [])
        style = "" if breathing or at_home else texts["music"].get(choice, "")
        return {"top": top, "beat": beat, "title": str(data.get("title") or ""), "style": style}

    @staticmethod
    def _intro_bars(tempo, beats=4):
        """Bars of intro: room to name the music and count "three, two, one"
        in the time of a repetition - so "now!" comes with the whole band
        (bars of `beats` beats: three in a waltz)."""
        bar = beats * 60.0 / WORKOUT_TEMPO
        need = NAMING_SECONDS + 3 * float(tempo or 1.0)
        return max(INTRO_BARS, math.ceil(need / bar))

    def _tune_wish(self):
        """Which tune: one of the coach's own themes about half the time,
        else any of the band's library - not one heard just now."""
        recent = self._tunes[-3:]
        own = [t for t in OWN_TUNES if t not in recent]
        if own and random.random() < OWN_SHARE:
            tune = random.choice(own)
            return {"tune": tune, "own": [OWN_TUNES[tune]]}
        return {"tune": "any", "not": [t for t in recent if not t.startswith("coach:")]}

    def _music_end(self, finish=True):
        """The exercise is over: the band ends on a last chord (or at once)."""
        if self._music:
            self.bus.emit(Message("ovos.jamband.background.stop", {"finish": finish,
                                                                   "source": self.skill_id}))
        self._music = None

    def _align(self, t, unit):
        """The coach's clock on the music's next bar (or beat) - not before
        the intro is over; t without music."""
        m = self._music
        if not m:
            return t
        step = m["bar"] if unit == "bar" else m["beat"]
        if t <= m["top"]:
            return m["top"]
        return m["base"] + math.ceil((t - m["base"]) / step - 1e-9) * step

    def _music_volume(self, change, texts):
        """Louder or quieter: now, and for the rest of the routine."""
        self._volume_now = max(0.1, min(1.0, self._volume_now + change))
        if self._music:
            self.bus.emit(Message("ovos.jamband.background.volume", {"volume": self._volume_now}))
        self.speak(self._say_text(texts, "music_louder" if change > 0 else "music_quieter"))

    # -- the log -------------------------------------------------------------

    def _history_path(self):
        return Path(self.file_system.path) / "history.json"

    def _history(self):
        try:
            data = json.loads(self._history_path().read_text(encoding="utf-8"))
            return [h for h in data if isinstance(h, dict) and "when" in h]
        except Exception:
            return []

    def _log(self, routine_id, seconds, completed):
        history = self._history()
        history.append({"when": time.time(), "routine": routine_id,
                        "seconds": round(seconds), "completed": bool(completed)})
        try:
            self._history_path().write_text(json.dumps(history[-HISTORY_KEEP:]), encoding="utf-8")
        except Exception:
            self.log.exception("Exercise coach: could not write the log")
        return history

    def _praise(self, texts, history):
        """A word on the week, after a finished routine."""
        stats = week_stats(history)
        words = []
        if stats["week_count"] == 1:
            words.append(self._say_text(texts, "week_first"))
        elif stats["week_count"] > 1:
            words.append(self._say_text(texts, "week_count", count=self._number(stats["week_count"])))
        if stats["streak"] >= 2:
            words.append(self._say_text(texts, "streak", count=self._number(stats["streak"])))
        return " ".join(words)

    # -- running a routine ---------------------------------------------------

    def _start(self, routine_id, utterance=""):
        texts = self._texts()
        with self._lock:
            if self._running:
                self.speak(self._say_text(texts, "busy"))
                return
            self._running = routine_id
            self._controls = Controls()
        try:
            choice, asked = self._music_choice(routine_id, utterance)
            completed = self._run(routine_id, texts, choice, asked)
            if (completed and routine_id in COOL_DOWN_AFTER and self._flag("cool_down")
                    and not self._controls.stopped):
                if self._yes(texts, self._say_text(texts, "cooldown_ask")):
                    with self._lock:
                        self._running = "calm_breathing"
                    self._run("calm_breathing", texts, self._choice, False)
        finally:
            with self._lock:
                self._running = None
                self._coach = None

    def _run(self, routine_id, texts, choice, asked=False):
        """One routine, with or without music. True if it ran to the end."""
        with self._lock:
            self._running = routine_id
        self._choice, self._choice_asked = choice, asked
        self._volume_now = self._number_setting("music_volume", 0, 100) / 100
        self._coach = Coach(texts, self.exercises, self.routines,
                            say=self._say, show=self._show, number=self._number,
                            controls=self._controls, align=self._align, clock=self._clock,
                            music=(self._music_begin, self._music_end),
                            level=str(self._setting("level")),
                            rest_seconds=self._number_setting("rest_seconds", 0, 60),
                            count_aloud=self._flag("count_aloud"),
                            safety_note=self._flag("safety_note"),
                            face=self._face)
        began = time.time()
        completed = False
        try:
            self._coach.run(routine_id)
            completed = True
        except Stopped:
            pass
        finally:
            self._music_end(finish=completed)
            self._end_screen(routine_id)
        history = self._log(routine_id, time.time() - began, completed)
        if completed:
            praise = self._praise(texts, history)
            if praise:
                self.speak(praise)
        return completed

    def _ask(self, texts, ids, key):
        """Ask which routine, out of `ids`. None if no answer matched."""
        names = join_list(self._names(texts, ids), texts["say"]["or"])
        self.speak(self._say_text(texts, key, list=names), wait=True)
        answer = self.ask_patiently(reminders=1)
        return find_routine(answer, texts, among=ids) if answer else None

    def _start_from(self, message, ids, key):
        texts = self._texts()
        utterance = message.data.get("utterance", "")
        routine_id = find_routine(utterance, texts, among=ids) or self._ask(texts, ids, key)
        if routine_id is None:
            self.speak(self._say_text(texts, "unknown"))
            return
        self._start(routine_id, utterance)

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

    @intent_handler("surprise.intent")
    def handle_surprise(self, message):
        texts = self._texts()
        routine_id = random.choice(SURPRISES)
        self.speak(self._say_text(texts, "surprise", name=texts["routines"][routine_id]["name"]), wait=True)
        self._start(routine_id, message.data.get("utterance", ""))

    @intent_handler("list.intent")
    def handle_list(self, message):
        """A tour: every workout with its picture and what it is, the music
        (with a few bars of some styles), how to change it all - and then
        which one you would like to do."""
        self._guided(self._tour)

    @intent_handler("music.intent")
    def handle_music_info(self, message):
        """The music part of the tour."""
        self._guided(self._tour_music)

    # -- the tour --------------------------------------------------------------

    def _guided(self, part):
        texts = self._texts()
        with self._lock:
            if self._running or self._touring:
                self.speak(self._say_text(texts, "busy"))
                return
            self._touring = True
            self._tour_stop.clear()
        try:
            part(texts)
        except _TourStopped:
            pass
        finally:
            self._tour_stop.set()
            self._end_tour_screen()
            with self._lock:
                self._touring = False

    def _end_tour_screen(self):
        self._end_film()
        if self._gui_shown:
            self._gui_shown = False
            self._last_frame = None
            self.gui.release()

    def _tsay(self, text):
        if self._tour_stop.is_set():
            raise _TourStopped()
        self.speak(text, wait=True)
        if self._tour_stop.is_set():
            raise _TourStopped()

    def _tour(self, texts):
        self._tsay(self._say_text(texts, "tour_start"))
        said_breathing = False
        for routine_id, routine in self.routines.items():
            words = texts["routines"][routine_id]
            if "breathing" in routine:
                if not said_breathing:
                    self._tsay(self._say_text(texts, "tour_breathing"))
                    said_breathing = True
                phase, seconds = routine["breathing"][0]
                self._show("breathe_rest.svg", words["name"].capitalize(),
                           motion={"breath": phase, "seconds": float(seconds), "start": self._clock()})
            else:
                first = routine["steps"][0][0]
                tempo = float(self.exercises[first].get("tempo", 2))
                self._show(f"{first}.svg", words["name"].capitalize(), first,
                           motion={"exercise": first, "mirror": False, "start": self._clock(), "tempo": tempo})
            self._tsay(f"{words['name'].capitalize()}: {words['intro']}")
        self._end_tour_screen()             # the face again, to tell about the music
        self._tour_music(texts, tour=True)
        answer = self.ask_patiently(self._say_text(texts, "tour_ask"), reminders=1)
        routine_id = find_routine(answer or "", texts) if answer else None
        if routine_id:
            self._tour_stop.set()
            self._end_tour_screen()
            with self._lock:
                self._touring = False
            self._start(routine_id, answer)

    def _tour_music(self, texts, tour=False):
        """The music, and a few bars of some of the styles; then how to
        change it all (by voice, or in the control panel)."""
        names = [texts["music"][k] for k in MUSIC]
        if self._band_here():
            self._tsay(self._say_text(texts, "tour_music", list=join_list(names, texts["say"]["and"])))
            for choice in TOUR_SAMPLES:
                self._sample(texts, choice)
        else:
            self._tsay(self._say_text(texts, "tour_no_band"))
        example = self._say_text(texts, "tour_example", morning=texts["routines"]["morning"]["name"],
                                 rock=texts["music"]["rock"])
        self._tsay(self._say_text(texts, "tour_change", example=example))

    def _sample(self, texts, choice):
        """A few bars of one style, named while it plays."""
        style, parts = MUSIC[choice]
        data = {"style": style, "parts": parts, "tempo": WORKOUT_TEMPO, "tune": "any", "steady": True,
                "volume": self._number_setting("music_volume", 0, 100) / 100, "source": self.skill_id}
        answer = self.bus.wait_for_response(Message("ovos.jamband.background.start", data),
                                            "ovos.jamband.background.start.response", timeout=5)
        if not answer or not answer.data.get("ok"):
            return
        until = time.monotonic() + SAMPLE_SECONDS
        try:
            self._tsay(texts["music"][choice].capitalize() + ".")
            self._tour_stop.wait(max(0.0, until - time.monotonic()))
        finally:
            self.bus.emit(Message("ovos.jamband.background.stop", {"finish": True, "source": self.skill_id}))
        self._tour_stop.wait(RING_SECONDS)         # the last chord rings

    @intent_handler("stats.intent")
    def handle_stats(self, message):
        texts = self._texts()
        stats = week_stats(self._history())
        if not stats["week_count"]:
            words = [self._say_text(texts, "stats_none")]
        else:
            words = [self._say_text(texts, "stats", count=self._number(stats["week_count"]),
                                    minutes=self._number(max(1, stats["week_minutes"])))]
        if stats["streak"] >= 2:
            words.append(self._say_text(texts, "streak", count=self._number(stats["streak"])))
        if stats["total"] > stats["week_count"]:
            words.append(self._say_text(texts, "stats_total", count=self._number(stats["total"])))
        self.speak(" ".join(words))

    # -- while a routine runs ------------------------------------------------
    # pause, continue, skip, once more, how many are left - and the music

    def _command(self, utterance):
        if self.voc_match(utterance, "music_off"):
            return "music_off"
        for name in CONTROLS:
            if self.voc_match(utterance, name):
                return name
        if self._style_in(utterance):
            return "music_style"
        for name in ("music_on", "louder", "quieter"):
            if self.voc_match(utterance, name):
                return name
        return None

    def can_converse(self, message=None):
        if self._running is None or message is None:
            return False
        return any(self._command(u) for u in message.data.get("utterances") or [])

    def converse(self, message=None):
        if self._running is None or message is None:
            return False
        for utterance in message.data.get("utterances") or []:
            command = self._command(utterance)
            if command:
                self._do(command, utterance)
                return True
        return False

    def _do(self, command, utterance):
        c, texts = self._controls, self._texts()
        if command == "pause":
            c.pause()
        elif command == "resume":
            c.resume()
        elif command == "skip":
            c.skip_exercise()
        elif command == "again":
            c.do_again()
        elif command == "left" and self._coach:
            self.speak(self._coach.left())
        elif command == "music_off":
            self._choice = None
            self._music_end(finish=False)
            self.speak(self._say_text(texts, "music_off"))
        elif command in ("music_on", "music_style"):
            # from the next exercise: the counting now keeps its own time
            self._choice = self._style_in(utterance) or self._choice or DEFAULT_MUSIC
            self._choice_asked = True
            self.speak(self._say_text(texts, "music_on", name=texts["music"].get(self._choice, self._choice)))
        elif command in ("louder", "quieter"):
            self._music_volume(0.15 if command == "louder" else -0.15, texts)

    # -- a daily reminder ----------------------------------------------------

    def _schedule_reminder(self):
        """Every day at reminder_time ("HH:MM"), if set."""
        try:
            self.cancel_scheduled_event("exercise_reminder")
        except Exception:
            pass
        self._schedule_breaks()
        when = str(self._setting("reminder_time") or "").strip()
        try:
            hour, minute = (int(x) for x in when.split(":"))
            now = datetime.datetime.now().astimezone()
            first = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        except (ValueError, TypeError):
            return
        if first <= now:
            first += datetime.timedelta(days=1)
        try:
            self.schedule_repeating_event(self.handle_reminder, first, 24 * 3600, name="exercise_reminder")
        except Exception:
            self.log.exception("Exercise coach: could not schedule the reminder")

    def handle_reminder(self, message=None):
        if self._running:
            return
        texts = self._texts()
        routine_id = str(self._setting("reminder_routine"))
        if routine_id not in self.routines:
            routine_id = random.choice(SURPRISES)
        name = texts["routines"][routine_id]["name"]
        answer = self._yes(texts, self._say_text(texts, "reminder", name=name))
        if answer:
            self._start(routine_id)
        elif answer is False:
            self.speak(self._say_text(texts, "ok_later"))

    # -- a break while you work --------------------------------------------
    #
    # Every break_minutes (0: off) on weekdays between break_from and
    # break_to, the coach offers the office break. Not when you're away: the
    # device's presence sensor (ovos-phal-plugin-browser's Idle Detection, or
    # any PHAL plugin with presence_user_active) says so, if there is one.
    # The coach asks by voice as always, and sends ovos.attention too, so a
    # device can show it when the assistant is behind other windows (a
    # notification with "Start" and "In 10 minutes" in Emkay, #173).

    def _schedule_breaks(self):
        for name in ("exercise_break", "exercise_break_later"):
            try:
                self.cancel_scheduled_event(name)
            except Exception:
                pass
        minutes = self._number_setting("break_minutes", 0, 600)
        if minutes < 5:
            return
        first = datetime.datetime.now().astimezone() + datetime.timedelta(minutes=minutes)
        try:
            self.schedule_repeating_event(self.handle_break, first, minutes * 60, name="exercise_break")
        except Exception:
            self.log.exception("Exercise coach: could not schedule the breaks")

    @staticmethod
    def _clock_time(text, default):
        try:
            hour, minute = (int(x) for x in str(text).strip().split(":"))
            return datetime.time(hour, minute)
        except (ValueError, TypeError):
            return default

    def _work_time(self, now=None):
        """A weekday between break_from and break_to."""
        now = now or datetime.datetime.now()
        if now.weekday() >= 5:
            return False
        start = self._clock_time(self._setting("break_from"), datetime.time(8, 0))
        end = self._clock_time(self._setting("break_to"), datetime.time(16, 0))
        return start <= now.time() <= end

    def _away(self):
        """True only when the device's presence sensor says nobody is there."""
        try:
            reply = self.bus.wait_for_response(
                Message("ovos.phal.sensor.get", {"sensor_ids": ["presence_user_active"]}),
                "ovos.phal.sensor.get.response", timeout=2)
        except Exception:
            return False
        state = ((reply.data.get("sensors") or {}).get("presence_user_active") or {}).get("state") \
            if reply else None
        return state in (False, "off", "idle", "false")

    def _claim_break(self):
        """The first answer to a break wins (voice or a tap), the rest are ignored."""
        with self._lock:
            open_, self._break_open = self._break_open, False
        return open_

    def handle_break(self, message=None, any_time=False):
        if self._running:
            return
        if not any_time and not self._work_time():
            return
        if self._away():
            return
        if self._claim_break():                  # the last one was never answered: this one replaces it
            self.bus.emit(Message("ovos.attention.clear", {"id": BREAK_ID}))
        texts = self._texts()
        name = texts["routines"][BREAK_ROUTINE]["name"]
        question = self._say_text(texts, "reminder", name=name)
        self._break_open = True
        self.bus.emit(Message("ovos.attention", {
            "id": BREAK_ID, "title": self._say_text(texts, "break_title"), "text": question,
            "actions": [{"id": "start", "label": self._say_text(texts, "break_start")},
                        {"id": "later", "label": self._say_text(texts, "break_later"), "focus": False}]}))
        answer = self._yes(texts, question)
        if answer is None or not self._claim_break():
            return                               # no answer: the notification still waits for a tap
        self.bus.emit(Message("ovos.attention.clear", {"id": BREAK_ID}))
        if answer:
            self._start(BREAK_ROUTINE)
        else:
            self.speak(self._say_text(texts, "ok_later"))

    def handle_attention_action(self, message):
        if message.data.get("id") != BREAK_ID or not self._claim_break():
            return
        if message.data.get("action") == "later":
            when = datetime.datetime.now().astimezone() + datetime.timedelta(minutes=LATER_MINUTES)
            self.schedule_event(lambda _=None: self.handle_break(any_time=True), when,
                                name="exercise_break_later")
            return
        self._start(BREAK_ROUTINE)                # "start", or the notification itself

    # -- the control panel's page ------------------------------------------

    def handle_panel_stats(self, message):
        self.bus.emit(message.response(week_stats(self._history())))

    def handle_panel_history(self, message):
        texts = self._texts()
        items = []
        for k, h in enumerate(reversed(self._history()[-50:])):
            words = texts["routines"].get(h.get("routine"), {})
            items.append({"id": str(k), "name": words.get("name", h.get("routine", "")),
                          "when": h["when"], "minutes": max(1, round(h.get("seconds", 0) / 60)),
                          "completed": bool(h.get("completed"))})
        self.bus.emit(message.response({"items": items}))

    def handle_panel_routines(self, message):
        texts = self._texts()
        items = []
        for routine_id, routine in self.routines.items():
            words = texts["routines"][routine_id]
            picture = (f"{routine['steps'][0][0]}.svg" if "steps" in routine else "breathe_in_4.svg")
            minutes = self._routine_minutes(routine)
            items.append({"id": routine_id, "name": words["name"], "text": words["intro"],
                          "needs": words.get("needs", ""), "picture": picture, "minutes": minutes})
        self.bus.emit(message.response({"items": items, "running": self._running or ""}))

    def _routine_minutes(self, routine):
        """About how long a routine takes, speech included."""
        if "breathing" in routine:
            seconds = routine.get("rounds", 4) * sum(s for _, s in routine["breathing"]) + 20
        else:
            seconds = 0
            for name, amount in routine["steps"]:
                ex = self.exercises[name]
                one = amount * (1 if ex.get("kind") == "hold" else ex.get("tempo", 2))
                seconds += one * (2 if ex.get("sides") else 1) + 15 + DEFAULTS["rest_seconds"]
        return max(1, round(seconds / 60))

    def handle_panel_start(self, message):
        routine_id = (message.data or {}).get("id")
        if routine_id not in self.routines:
            self.bus.emit(message.response({"error": "unknown routine"}))
            return
        if self._running:
            self.bus.emit(message.response({"error": "busy"}))
            return
        threading.Thread(target=self._start, args=(routine_id,), daemon=True).start()
        self.bus.emit(message.response({"started": routine_id}))

    def handle_panel_stop(self, message):
        self.bus.emit(message.response({"stopped": self.stop()}))

    # -- stop ----------------------------------------------------------------

    def can_stop(self, message):
        return self._running is not None or self._touring

    def stop(self):
        if self._touring and self._running is None:
            self._tour_stop.set()
            return True
        if self._running is None:
            return False
        self._controls.stop()
        self._face("happy", 3)            # never sad at someone for stopping
        try:
            self.speak(self._say_text(self._texts(), "stopped"))
        except Exception:
            pass
        return True
