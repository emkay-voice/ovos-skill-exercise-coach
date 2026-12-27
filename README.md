# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-exercise-coach/main/icon.png' card_color='#22a7f0' width='50' height='50' style='vertical-align:bottom'/> Exercise coach

Guided exercises at home, by voice and with moving pictures. Chair
exercises, an exercise band, light dumbbells, balance by a chair, stretching,
a standing workout, an office break, morning exercises and calm breathing –
no gym, no mat, nothing more than a chair and maybe a band. If you like, the
[jam band](https://github.com/emkay-voice/ovos-skill-jamband) plays along,
and the coach counts in time with the music.

It is made for [Emkay](https://github.com/emkay-voice/emkay), OpenVoiceOS in
the browser, and works on any [OpenVoiceOS](https://openvoiceos.org). On a
device with a screen every exercise is shown as a small moving picture, in
time with the counting. Without a screen it is a voice coach.

[![Build](https://github.com/emkay-voice/ovos-skill-exercise-coach/actions/workflows/publish.yml/badge.svg)](https://github.com/emkay-voice/ovos-skill-exercise-coach/actions/workflows/publish.yml)
[![PyPI version](https://img.shields.io/pypi/v/ovos-skill-exercise-coach.svg)](https://pypi.org/project/ovos-skill-exercise-coach/)

<p align="center"><img src="https://raw.githubusercontent.com/emkay-voice/ovos-skill-exercise-coach/main/docs/exercises.svg" width="760" alt="Stick figures with a round face doing the exercises: marching on a chair, arms up, shoulder shrugs, leg straightening, heels and toes, standing up from a chair, rowing and pulling with a green band, heel raises and leg raises holding on to a chair, and a breathing circle."></p>

## Install

```bash
pip install ovos-skill-exercise-coach
```

## What it can do

| Routine | What you need | Exercises |
|---|---|---|
| **Chair exercises** | a sturdy chair | marching, arms up, shoulder shrugs, leg straightening, heels and toes, standing up |
| **Band exercises** | a chair and an exercise band | rowing, pull apart, arm curls, side raises |
| **Dumbbell exercises** | a chair and two light dumbbells (or bottles of water) | arm curls, press up, side raises, front raises |
| **Balance exercises** | a chair to hold on to | heel raises, leg to the side, leg back, standing on one leg |
| **Standing workout** | a little room and a free wall | marching on the spot, squats, wall push-ups, side bends, reach for the sky |
| **Stretching** | a chair | reach up, neck, shoulder, back of the leg, calf |
| **Office break** | your desk chair | shoulder shrugs, neck and shoulder stretches, reach up, heels and toes |
| **Morning exercises** | a little room | marching on the spot, reach for the sky, side bends, squats |
| **Calm breathing** | – | in for 4, out for 6 |
| **Box breathing** | – | in 4, hold 4, out 4, hold 4 |
| **4-7-8 breathing** | – | in 4, hold 7, out 8 – for falling asleep |

The coach says what to do, counts the repetitions on a steady beat and moves
on to the next exercise after a short rest. Exercises done one side at a time
are done on both, and a stretch is held while the seconds are counted.

On the screen, the moving picture shows how; in the corners, which exercise
of how many ("3/7") and the seconds left, with a bar running out along the
bottom – no words, so it reads the same in every language.

The face cheers you on, with [ovos-gui-web](https://github.com/emkay-voice/ovos-gui-web): happy as an
exercise starts and when it is done, panting in the last ten seconds of a long one, looking up or down
in a stretch that goes that way (`look` in exercises.json), waiting while you pause, and proud when the
routine is finished. Stopping early gets a smile – never a sad face. While the picture fills the screen
the face is the corner badge, and the expression shows there. Each is an `ovos.face.expression` message
for a few seconds; a GUI without faces ignores it.

While a routine runs you can say:

| | |
|---|---|
| *"Pause"* / *"Wait"* | The coach waits; *"continue"* takes it up again at the repetition it was on |
| *"Skip"* / *"Next exercise"* | On to the next one |
| *"Once more"* / *"Again"* | This exercise again from the start (in the rest: the one just done) |
| *"How many left?"* | Repetitions left of this one, and exercises after it |
| *"Music on"* / *"Play some funk"* / *"No music"* | Music on, another style, or off |
| *"Louder"* / *"Quieter"* | The music's volume |
| *"Stop"* | Ends the routine at once |

After a workout the coach offers a minute of calm breathing to come down,
shows a picture with confetti, and says how your week is going – your first
workout this week, or the third, and how many days in a row.

### What to say

- *"Let's do chair exercises"*, *"Start band exercises"*, *"Office break"*, *"Morning exercises"*
- *"Box breathing"*, *"Four seven eight breathing"*, *"Help me breathe"*
- *"Let's exercise"* – the coach asks which routine
- *"Chair exercises with funk"*, *"Morning exercises without music"*
- *"Surprise me with a workout"* – the coach picks one that needs nothing but you (and a chair)
- *"How much have I exercised this week?"*
- *"What workouts can we do?"* – a tour: each workout with its picture
  moving and what it is, the music with a few bars of some of the styles,
  how to change it all (by voice or in the control panel) – and then "which
  one would you like to do?", and the one you name starts.
- *"Which music styles are there?"* – just the music part of the tour.

## Settings

On the coach's own page in [ovos-control-panel](https://github.com/OpenVoiceOS/ovos-control-panel),
or in the file below.

The questions are answered without the wake word – the listener's hybrid mode, through
[ovos-patient-listening](https://github.com/emkay-voice/ovos-patient-listening) – but never while the
music plays; then the wake word is the way in.

## Without the control panel

The settings are in `~/.config/mycroft/skills/ovos-skill-exercise-coach.emkay-voice/settings.json`:

| Setting | Default | What it does |
|---|---|---|
| `level` | `"normal"` | `"easier"`, `"normal"` or `"harder"`: fewer or more repetitions, seconds and breaths |
| `rest_seconds` | `5` | Rest between exercises, 0–60 seconds |
| `music` | `"auto"` | `"auto"` (the coach chooses, if the jam band is installed), `"off"`, `"piano"` (the old gymnastics piano on the radio), `"radio"` (radio gymnastics, a bit more modern), `"funk"`, `"jazz"`, `"march"` (a brass band), `"rock"`, `"reggae"`, `"disco"`, `"blues"`, `"bossa"`, `"tango"`, `"waltz"`, `"viennese_waltz"`, `"polka"`, `"chacha"`, `"salsa"`, `"rumba"`, `"country"` or `"quadrille"` |
| `music_volume` | `30` | How loud the music is, 10–100; it stays at this level while the coach speaks |
| `count_aloud` | `true` | Count the repetitions (and the seconds of a breath) aloud |
| `show_pictures` | `true` | Show the moving pictures on the screen |
| `safety_note` | `true` | Say "move gently, and stop if anything hurts" at the start |
| `cool_down` | `true` | Offer a minute of calm breathing after a workout |
| `reminder_time` | `""` | A time like `"10:00"`: every day then, the coach suggests a routine. `""`: no reminder |
| `reminder_routine` | `"morning"` | What it suggests: `"any"` for something different each day, or `"chair"`, `"band"`, `"dumbbells"`, `"balance"`, `"standing"`, `"stretching"`, `"office_break"`, `"morning"` |
| `break_minutes` | `0` | A short break while you work: every so many minutes the coach offers the office break. 45 is a good start; `0` for none |
| `break_from` | `"08:00"` | The breaks come on weekdays, from this time |
| `break_to` | `"16:00"` | … until this time |
| `answer_seconds` | `30` | How long it waits for an answer before a kind reminder, 10–300 seconds |
| `break_seconds` | `600` | After "I need a break": how long it listens for "ready" before it wants the wake word |
| `calm` | not set | `true` gives half as long again to answer. Not set, it follows the learner in [ovos-teacher-core](https://github.com/emkay-voice/ovos-teacher-core), if you have it |

For example, a break every 45 minutes while you work, and jazz to the exercises:

```json
{
  "break_minutes": 45,
  "music": "jazz"
}
```

OpenVoiceOS makes the file the first time the skill runs: add your lines inside its `{ }` and keep
the rest. Changes work from the next workout.

## Breaks while you work

With `break_minutes` set, the coach offers the office break every so often on
weekdays, between `break_from` and `break_to`. It asks by voice, and it also
sends `ovos.attention` on the bus, so a device that can show it does – Emkay
shows a notification with *Start* and *In 10 minutes* when it is behind
other windows, and comes to the front when you tap *Start*
([emkay-voice/emkay#173](https://github.com/emkay-voice/emkay/issues/173)).
Tap or say yes, and the break starts; *In 10 minutes* asks again then.

No break when you are away: if the device has a presence sensor
(`presence_user_active`, e.g. [ovos-phal-plugin-browser](https://github.com/emkay-voice/ovos-phal-plugin-browser)'s,
turned on in its settings), the coach asks it first.

## The control panel's page

The coach's page in the control panel shows your week (workouts, minutes,
days in a row, all in all, last time), every routine with its picture and
about how long it takes – with a button that starts it on the device – your
latest workouts, and the settings.

## Music

When [ovos-skill-jamband](https://github.com/emkay-voice/ovos-skill-jamband)
is installed, the coach puts on music by itself, chosen to fit the workout -
nobody is asked, since which music is hard to say before you have heard it.
You can say it right away ("morning exercises with piano", "chair exercises
with jazz", "... without music"), change it while you exercise ("play some
funk", "louder", "no music"), or set it once and for all in the settings:
the old gymnastics piano, radio gymnastics, funk, jazz, a brass band's
march, rock, reggae, disco, blues, bossa nova or tango ("morning exercises
with rock") – or one of the dances the jam band plays for the dance teacher:
waltz, Viennese waltz, polka, cha-cha, salsa, rumba, country or quadrille
("chair exercises with a waltz"; ovos-skill-jamband 0.3.0 or newer). They
are all played at the workout's tempo, a waltz with three beats in the bar.

The music plays for the exercise itself. While the coach explains an
exercise and while you rest it is quiet. After "here we go" the band plays
a four-bar intro and builds up in it, one instrument after another; the
coach says what the music is ("get ready – the music is Can-can, as
reggae"; the style is left out for the coach's own themes in a style they
were written for), then counts down "three, two, one" in the exercise's own
time, and on the first bar with the whole band says "now!" – the first
movement, as simply the next number – and counts on from "two". The intro is
as long as that takes.
Without music the countdown is the same, on the clock. When the exercise is done the band ends on a last chord. Every exercise gets another
tune within the style, so it does not sound the same every time: about half
the time one of the coach's own themes (in `tunes/`, written for it, in the
jam band's tune format - "The Emkay march", "Up and hop", "Stretch out",
"Come on", "Three, two, one", "Slow and steady"), which it brings along to
the band, and otherwise a well-known melody from the jam band's library (its
own themes, the build-up and the name need ovos-skill-jamband 0.3.0). Every workout is at 120 beats a
minute and every exercise's tempo is a whole number of beats, so the
counting, the moving picture and the music go together. Breathing gets soft
strings at 60, a beat a second.

The music stays low, and it stays at the same level when the coach speaks
(`ovos.jamband.background.start` with `steady`; ovos-phal-plugin-midi
0.3.0 or newer leaves it alone). The level is the `music_volume` setting.

Without the jam band (or while you are jamming yourself) the coach simply
works without music. Playing along this way needs ovos-skill-jamband
0.3.0 or newer; an older one does not answer, and when you asked for
music the coach says so.

## The pictures

Every picture is drawn by [`drawing.py`](https://github.com/emkay-voice/ovos-skill-exercise-coach/blob/main/drawing.py): a stick figure with
Emkay's face, white on a dark screen, grey for the chair and the far arm and
leg, green for the band, blue for breathing. There is no text in them, so
every language uses the same pictures. A movement takes as long as one
repetition (the `tempo` in `exercises.json`).

On the OVOS GUI the picture is shown on the system image page
(`SYSTEM_ImageFrame`) as an SVG data URI. Not every screen plays an animated
SVG - the Mark II's screens (ovos-gui-visage, which Emkay uses too, and the
Qt GUI) show it as a still - so while you exercise the coach sends the
picture as frames: a new still four times a second, the arms a little higher
each time, starting on the first number. While the coach explains an
exercise the figure shows the movement; from "here we go" it stands still in
its starting position, through the music's intro and "three, two, one",
until "now!". When the last one is done, it goes back to its starting
position (also after a stretch that is held). That way the figure, the counting
and the music go together on every screen, and the seconds left and the bar
in the corner count down with it. A pause keeps the frame it was on.

The same pictures as animated SVGs (SMIL) are in `images/`, written by
[`tools/draw.py`](https://github.com/emkay-voice/ovos-skill-exercise-coach/blob/main/tools/draw.py), for pages in a browser such as the control
panel. For any other screen, every step is also sent on the
message bus:

| Message | Data |
|---|---|
| `ovos.exercise_coach.step` | `routine`, `exercise` (none while breathing), `image` (file name in `images/`), `title`, `seconds` (left of the exercise, when its counting starts), `step` ([number, of how many]), `paused` |
| `ovos.exercise_coach.ended` | `routine` |

For the control panel (each answered with `.response`): `ovos.exercise_coach.stats`,
`.history`, `.routines`, `.start` (`id`) and `.stop`.

The log of your workouts is kept on the device only, in the skill's data
folder (`history.json`).

## Adding exercises and routines

- **An exercise**: its poses in `EXERCISES` in `tools/draw.py`, its
  `tempo` (and `kind`, `sides`) in `exercises.json`, and its name and how-to
  in every `locale/<lang>/coach.json`. Run `python tools/draw.py --sheet`.
- **A routine**: its steps in `routines.json` – `[exercise, repetitions]`,
  or for breathing `[phase, seconds]` and `rounds` – and its words and the
  names people call it in `coach.json`. Add the names to `routine.voc` too.

The tests check that everything agrees: the pictures match the script,
every language has every text, `routine.voc` lists every name, and every
tempo fits the music's beat.

## Languages

All of Emkay's languages: English, Danish, German, Spanish, French, Italian,
Dutch, Portuguese (Portugal and Brazil), Catalan, Galician, Basque, Swedish and
Norwegian Bokmål. English
and Danish are written by hand; the others are machine translations to begin
with – corrections from people who speak them are very welcome.

The routines, exercises and pictures are the same in every language; only
`locale/<lang>/` is translated: `coach.json` (what the coach says, and the
names people use for each routine), the intents, the `.voc` files and the
control-panel strings. The tests check that every language has every text,
with the same `{name}`, `{count}` and `{list}` fields, and that every name
finds its own routine.

## Where the exercises come from

The routines are written for this skill, built on the advice in the
U.S. National Institute on Aging's
[Go4Life](https://www.nia.nih.gov/health/exercise-and-physical-activity)
guide *Exercise & Physical Activity: Your Everyday Guide*: everyday
exercises that are safe to do at home without special equipment, on or
by a chair. The texts and the drawings are this project's own.

## Take care

The coach gives general exercise guidance. It is not a doctor or a
physiotherapist, and it cannot see you. Move gently, and stop if anything
hurts or you feel dizzy. If you have a health condition or are unsure which
exercises suit you, ask your doctor first.

## Questions and ideas

Ask, share an idea or show what you made in [Store & Skills](https://github.com/orgs/emkay-voice/discussions/categories/store-skills) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-skill-exercise-coach/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.
