# <img src='icon.png' card_color='#22a7f0' width='50' height='50' style='vertical-align:bottom'/> Exercise coach

Guided exercises at home, by voice and with moving pictures. Chair
exercises, an exercise band, balance by a chair, and calm breathing – no gym,
no mat, nothing more than a chair and maybe a band.

It is made for [Emkay](https://github.com/emkay-voice/emkay), OpenVoiceOS in
the browser, and works on any [OpenVoiceOS](https://openvoiceos.org). On a
device with a screen every exercise is shown as a small moving picture, in
time with the counting. Without a screen it is a voice coach.

[![Build](https://github.com/emkay-voice/ovos-skill-exercise-coach/actions/workflows/publish.yml/badge.svg)](https://github.com/emkay-voice/ovos-skill-exercise-coach/actions/workflows/publish.yml)
[![PyPI version](https://img.shields.io/pypi/v/ovos-skill-exercise-coach.svg)](https://pypi.org/project/ovos-skill-exercise-coach/)

<p align="center"><img src="docs/exercises.svg" width="760" alt="Stick figures with a round face doing the exercises: marching on a chair, arms up, shoulder shrugs, leg straightening, heels and toes, standing up from a chair, rowing and pulling with a green band, heel raises and leg raises holding on to a chair, and a breathing circle."></p>

## Install

```bash
pip install ovos-skill-exercise-coach
```

## What it can do

| Routine | What you need | Exercises |
|---|---|---|
| **Chair exercises** | a sturdy chair | marching, arms up, shoulder shrugs, leg straightening, heels and toes, standing up |
| **Band exercises** | a chair and an exercise band | rowing, pull apart, arm curls, side raises |
| **Balance exercises** | a chair to hold on to | heel raises, leg to the side, leg back, standing on one leg |
| **Calm breathing** | – | in for 4, out for 6 |
| **Box breathing** | – | in 4, hold 4, out 4, hold 4 |
| **4-7-8 breathing** | – | in 4, hold 7, out 8 – for falling asleep |

The coach says what to do, counts the repetitions on a steady beat and moves
on to the next exercise after a short rest. Exercises done one side at a time
are done on both. "Stop" ends a routine at once.

### What to say

- *"Let's do chair exercises"*, *"Start band exercises"*, *"Balance exercises"*
- *"Box breathing"*, *"Four seven eight breathing"*, *"Help me breathe"*
- *"Let's exercise"* – the coach asks which routine
- *"What exercises do you know?"*

## Settings

The settings are on the coach's own page in
[ovos-control-panel](https://github.com/OpenVoiceOS/ovos-control-panel)
(`controlpanel.json`), and in the skill's `settings.json`:

| Setting | Default | |
|---|---|---|
| `level` | `normal` | `easier`, `normal` or `harder`: fewer or more repetitions, seconds and breaths |
| `rest_seconds` | 5 | Rest between exercises |
| `count_aloud` | true | Count the repetitions (and the seconds of a breath) aloud |
| `show_pictures` | true | Show the moving pictures on the screen |
| `safety_note` | true | Say "move gently, and stop if anything hurts" at the start |

## The pictures

Every picture is a small animated SVG in `images/`, drawn by
[`tools/draw.py`](tools/draw.py): a stick figure with Emkay's face, white on
a dark screen, grey for the chair and the far arm and leg, green for the
band, blue for breathing. There is no text in them, so every language uses
the same pictures. A movement takes as long as one repetition (the `tempo` in
`exercises.json`), and the picture starts again right when the counting
starts, so the figure and the counting go together.

On the OVOS GUI the picture is shown on the system image page
(`SYSTEM_ImageFrame`) as an SVG data URI, so it works in a browser (Emkay) as
well as on a device. For any other screen, every step is also sent on the
message bus:

| Message | Data |
|---|---|
| `ovos.exercise_coach.step` | `routine`, `exercise` (none while breathing), `image` (file name in `images/`), `title` |
| `ovos.exercise_coach.ended` | `routine` |

## Adding exercises and routines

- **An exercise**: its poses in `EXERCISES` in `tools/draw.py`, its
  `tempo` (and `kind`, `sides`) in `exercises.json`, and its name and how-to
  in every `locale/<lang>/coach.json`. Run `python tools/draw.py --sheet`.
- **A routine**: its steps in `routines.json` – `[exercise, repetitions]`,
  or for breathing `[phase, seconds]` and `rounds` – and its words and the
  names people call it in `coach.json`. Add the names to `routine.voc` too.

The tests check that everything agrees: the pictures match the script,
every language has every text, and `routine.voc` lists every name.

## Languages

English and Danish. The routines, exercises and pictures are the same in
every language; only `locale/<lang>/` is translated: `coach.json` (what the
coach says), the intents, `routine.voc` and the control-panel strings. More
of Emkay's languages are on the way.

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

## Licence

Apache-2.0
