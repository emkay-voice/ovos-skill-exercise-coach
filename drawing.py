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

"""The exercise pictures (SVG) in Emkay's style.

    python tools/draw.py            # writes images/*.svg
    python tools/draw.py --sheet    # also docs/exercises.svg, all of them

A picture is a stick figure with Emkay's face, drawn from the front or the
side, on a chair or standing by one. An exercise is two or more poses: the
figure moves between them (SMIL, which runs inside <img> and in every
browser), either over and over in the time of one repetition, or once into
a position it then holds. White lines on a dark screen, grey for the far
arm and leg and the chair, green for an exercise band, blue for breathing.
There is no text in the pictures, so every language uses the same files.

Not every screen plays SMIL: the Mark II's screens (ovos-gui-visage with
flutter_svg, the Qt GUI) draw an SVG as a still. So the coach does not
rely on it while you train: frame() and breath_frame() draw the picture at
one moment of the movement, and the skill sends a new frame a few times a
second, in time with the counting - on every screen alike. The files in
images/ (with SMIL) are for the control panel and other pages in a browser.

To add an exercise: add its poses to EXERCISES and run this script. A test
checks that the files in images/ match it.
"""
import json
import math
import sys
from pathlib import Path

WHITE, GREY, FAR, BLUE, BAND = "#fff", "#555", "#6f6f6f", "#22a7f0", "#7ee0a0"
ROOT = Path(__file__).resolve().parent

STYLE = (".blink{animation:blink 6s infinite;transform-box:fill-box;transform-origin:center}"
         "@keyframes blink{0%,90%,100%{transform:scaleY(1)}93%{transform:scaleY(.35)}"
         "96%{transform:scaleY(1)}}")


def svg(body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" fill="none" '
            f'stroke-linecap="round" stroke-linejoin="round"><style>{STYLE}</style>{body}</svg>\n')


def limb(start, a1, a2, l1, l2):
    """Two segments from `start`. Angles in degrees: 0 points straight
    down, 90 towards +x (right, or forward in the side view), 180 up."""
    x, y = start
    r1, r2 = math.radians(a1), math.radians(a2)
    mx, my = x + l1 * math.sin(r1), y + l1 * math.cos(r1)
    return [(x, y), (mx, my), (mx + l2 * math.sin(r2), my + l2 * math.cos(r2))]


def shift(points, dx, dy):
    return [(x + dx, y + dy) for x, y in points]


# ---------------------------------------------------------------------------
# Faces and furniture
# ---------------------------------------------------------------------------

def front_face(cx, cy, r=34):
    s = r / 46
    ex, ey, er = 17 * s, -4 * s, 9 * s
    eyes = "".join(
        f'<g class="blink"><circle cx="{x:.1f}" cy="{cy + ey:.1f}" r="{er:.1f}" stroke="{GREY}" '
        f'stroke-width="{5 * s:.1f}"/><path d="M{x - er:.1f} {cy + ey:.1f}a{er:.1f} {er:.1f} 0 0 1 '
        f'{2 * er:.1f} 0" stroke="{WHITE}" stroke-width="{5 * s:.1f}"/></g>'
        for x in (cx - ex, cx + ex))
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#000" stroke="{WHITE}" '
            f'stroke-width="{8 * s:.1f}"/>{eyes}'
            f'<path d="M{cx - 10 * s:.1f} {cy + 18 * s:.1f}q{10 * s:.1f} {7 * s:.1f} {20 * s:.1f} 0" '
            f'stroke="{WHITE}" stroke-width="{5 * s:.1f}"/>')


def side_face(cx, cy, r=32):
    ex, ey, er = cx + 13, cy - 4, 7
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#000" stroke="{WHITE}" stroke-width="6.5"/>'
            f'<g class="blink"><circle cx="{ex}" cy="{ey}" r="{er}" stroke="{GREY}" stroke-width="4.5"/>'
            f'<path d="M{ex - er} {ey}a{er} {er} 0 0 1 {2 * er} 0" stroke="{WHITE}" stroke-width="4.5"/></g>'
            f'<path d="M{cx + 11} {cy + 15}q8 3 14 -4" stroke="{WHITE}" stroke-width="4.5"/>')


def floor():
    return f'<path d="M60 378H340" stroke="#2a2a2a" stroke-width="4"/>'


CHAIRS = {
    # a chair seen from the front, the figure sitting on it
    "front": f'<g stroke="{GREY}" stroke-width="9"><path d="M140 296H260M150 296V376M250 296V376"/></g>',
    # seen from the side, the figure sitting on it facing right
    "side": f'<g stroke="{GREY}" stroke-width="9"><path d="M132 298H232M140 298V376M226 298V376M140 298V196"/></g>',
    # standing on the left of it, holding the back (side view)
    "hold_side": f'<g stroke="{GREY}" stroke-width="9"><path d="M292 212V376M292 296H360M354 296V376"/></g>',
    # standing in front of it, right hand on the back (front view)
    "hold_front": f'<g stroke="{GREY}" stroke-width="9"><path d="M276 210H316M296 210V376M276 296H316"/></g>',
    # a wall on the right (side view)
    "wall": f'<path d="M326 70V376" stroke="{GREY}" stroke-width="12"/>',
    "none": "",
}
DUMBBELL = "#9a9a9a"


# ---------------------------------------------------------------------------
# Poses. A pose is a dict of polylines (lists of points) plus "head". The
# same keys must keep the same number of points in every pose of an
# exercise, so the lines can morph from one pose to the next.
#   far_*   grey, drawn first (the arm and leg on the far side)
#   band*   the exercise band, green
#   arm*    arms; a hand is drawn at the end
#   others  white body lines
# ---------------------------------------------------------------------------

def seated_front(**change):
    p = {
        "spine": [(200, 168), (200, 282)],
        "shoulders": [(166, 176), (234, 176)],
        "hips": [(182, 284), (218, 284)],
        "leg_l": [(182, 284), (176, 304), (176, 368), (162, 370)],
        "leg_r": [(218, 284), (224, 304), (224, 368), (238, 370)],
        "arm_l": [(166, 176), (158, 230), (172, 284)],
        "arm_r": [(234, 176), (242, 230), (228, 284)],
        "head": (200, 130),
    }
    p.update(change)
    return p


def seated_side(**change):
    p = {
        "far_leg": [(182, 286), (256, 287), (256, 362), (280, 366)],
        "far_arm": [(181, 175), (190, 228), (228, 262)],
        "spine": [(185, 170), (185, 229), (185, 288)],
        "leg": [(185, 288), (262, 290), (262, 364), (288, 368)],
        "arm": [(185, 178), (196, 231), (234, 266)],
        "head": (192, 132),
    }
    p.update(change)
    return p


def standing_side(**change):
    p = {
        "far_leg": [(211, 220), (212, 292), (212, 362), (234, 366)],
        "far_arm": [(211, 111), (246, 163), (283, 210)],
        "spine": [(215, 105), (215, 162), (215, 222)],
        "leg": [(215, 222), (216, 294), (216, 364), (240, 368)],
        "arm": [(215, 113), (250, 165), (287, 212)],
        "head": (221, 70),
    }
    p.update(change)
    return p


def standing_front(**change):
    p = {
        "spine": [(200, 105), (200, 222)],
        "shoulders": [(168, 112), (232, 112)],
        "hips": [(184, 224), (216, 224)],
        "leg_l": [(184, 224), (182, 294), (180, 364), (166, 368)],
        "leg_r": [(216, 224), (218, 294), (220, 364), (234, 368)],
        "arm_l": [(168, 112), (160, 168), (158, 222)],
        "arm_r": [(232, 112), (262, 162), (284, 208)],
        "head": (200, 70),
    }
    p.update(change)
    return p


def moved(pose, dy, keep=()):
    """The whole pose moved up or down, except the parts in `keep`."""
    out = {}
    for key, value in pose.items():
        if key in keep:
            out[key] = value
        elif key == "head":
            out[key] = (value[0], value[1] + dy)
        else:
            out[key] = shift(value, 0, dy)
    return out


# Arms reaching forward at shoulder height, seated, side view
SEATED_REACH = {"arm": [(185, 178), (226, 180), (268, 182)],
                "far_arm": [(181, 175), (222, 177), (264, 179)]}


def _sit_to_stand():
    sit = seated_side(**SEATED_REACH,
                      leg=[(185, 288), (255, 290), (238, 364), (262, 368)],
                      far_leg=[(182, 286), (250, 287), (234, 362), (258, 366)])
    stand = {
        "far_leg": [(228, 212), (232, 288), (234, 362), (258, 366)],
        "far_arm": [(228, 104), (270, 106), (312, 108)],
        "spine": [(232, 100), (232, 157), (232, 214)],
        "leg": [(232, 214), (236, 290), (238, 364), (262, 368)],
        "arm": [(232, 108), (274, 110), (316, 112)],
        "head": (238, 64),
    }
    return [sit, stand]


def _band_row():
    legs = {"leg": [(185, 288), (260, 282), (328, 300), (338, 280)],
            "far_leg": [(182, 286), (254, 280), (322, 298), (332, 278)]}
    reach = seated_side(**legs, arm=[(185, 178), (233, 205), (276, 230)],
                        far_arm=[(181, 175), (229, 202), (272, 227)],
                        band=[(336, 284), (276, 230)])
    row = seated_side(**legs, arm=[(185, 178), (157, 226), (206, 235)],
                      far_arm=[(181, 175), (153, 223), (202, 232)],
                      band=[(336, 284), (206, 235)])
    return [reach, row]


def _band_front(arm_l_a, arm_l_b, anchor_feet=True):
    """A seated band exercise seen from the front, symmetrical arms."""
    def mirror(points):
        return [(400 - x, y) for x, y in points]

    def pose(arm_l):
        arm_r = mirror(arm_l)
        extra = {"arm_l": arm_l, "arm_r": arm_r}
        if anchor_feet:
            extra["band_l"] = [(170, 369), arm_l[-1]]
            extra["band_r"] = [(230, 369), arm_r[-1]]
        else:
            extra["band"] = [arm_l[-1], arm_r[-1]]
        return seated_front(**extra)
    return [pose(arm_l_a), pose(arm_l_b)]


def _heel_raise():
    stand = standing_side()
    up = moved(stand, -14, keep=("arm", "far_arm"))
    up["leg"] = [(215, 208), (216, 280), (216, 352), (240, 368)]
    up["far_leg"] = [(211, 206), (212, 278), (212, 350), (234, 366)]
    up["arm"] = [(215, 99), (252, 156), (287, 212)]
    up["far_arm"] = [(211, 97), (248, 154), (283, 210)]
    return [stand, up]


def standing_free(**change):
    """Standing on its own, arms down, seen from the front."""
    p = standing_front(arm_r=[(232, 112), (240, 168), (242, 222)])
    p.update(change)
    return p


def standing_side_free(**change):
    p = standing_side(arm=[(215, 113), (217, 168), (219, 222)], far_arm=[(211, 111), (213, 166), (215, 220)])
    p.update(change)
    return p


def _mirror(points):
    return [(400 - x, y) for x, y in points]


def _arms(arm_l):
    return {"arm_l": arm_l, "arm_r": _mirror(arm_l)}


def _hamstring():
    leg = [(185, 288), (255, 300), (322, 366), (332, 344)]
    upright = seated_side(leg=leg)
    lean = seated_side(leg=leg, spine=[(215, 180), (197, 232), (185, 288)],
                       arm=[(213, 188), (252, 240), (290, 290)], far_arm=[(209, 185), (248, 237), (286, 287)],
                       head=(228, 146))
    return [upright, lean]


def _calf():
    stand = standing_side()
    stretch = standing_side(leg=[(215, 222), (196, 292), (176, 362), (198, 368)],
                            far_leg=[(211, 220), (240, 285), (240, 362), (264, 366)],
                            spine=[(225, 108), (220, 165), (215, 222)], head=(232, 74),
                            arm=[(225, 116), (258, 165), (287, 212)], far_arm=[(221, 114), (254, 163), (283, 210)])
    return [stand, stretch]


def _squat():
    stand = standing_side_free()
    down = standing_side_free(
        spine=[(215, 168), (196, 220), (180, 272)], head=(226, 134),
        leg=[(180, 272), (226, 292), (216, 364), (240, 368)], far_leg=[(176, 270), (222, 290), (212, 362), (236, 366)],
        arm=[(215, 176), (258, 176), (300, 176)], far_arm=[(211, 174), (254, 174), (296, 174)])
    return [stand, down]


def _wall_pushup():
    out = {"far_leg": [(201, 362), (213, 294), (225, 226)], "leg": [(205, 364), (217, 296), (229, 228)],
           "spine": [(262, 118), (245, 172), (229, 228)], "head": (276, 86),
           "arm": [(262, 126), (291, 130), (318, 134)], "far_arm": [(258, 124), (287, 128), (314, 132)]}
    near = {"far_leg": [(201, 362), (218, 294), (236, 228)], "leg": [(205, 364), (222, 296), (240, 230)],
            "spine": [(282, 124), (262, 176), (240, 230)], "head": (297, 94),
            "arm": [(282, 132), (292, 162), (318, 134)], "far_arm": [(278, 130), (288, 160), (314, 132)]}
    return [out, near]


def _march_in_place():
    up_l = standing_free(leg_l=[(184, 224), (178, 276), (186, 330), (172, 332)],
                         arm_r=[(232, 112), (242, 160), (232, 196)])
    up_r = standing_free(leg_r=[(216, 224), (222, 276), (214, 330), (228, 332)],
                         arm_l=[(168, 112), (158, 160), (168, 196)])
    return [up_l, up_r]


def _side_bend():
    rest = standing_free()
    bend = standing_free(spine=[(222, 108), (200, 222)], shoulders=[(190, 104), (254, 120)],
                         arm_l=[(190, 104), (180, 54), (222, 20)], arm_r=[(254, 120), (258, 176), (252, 232)],
                         head=(232, 74), tilt=18)
    return [rest, bend]


EXERCISES = {
    # name: (view, chair, poses, mode) – mode "loop" repeats the movement in
    # the time of one repetition, "once" moves into a position and holds it
    "seated_march": ("front", "front", [
        seated_front(leg_l=[(182, 284), (178, 262), (178, 330), (164, 332)]),
        seated_front(leg_r=[(218, 284), (222, 262), (222, 330), (236, 332)]),
    ], "loop"),
    "arm_raise": ("front", "front", [
        seated_front(),
        seated_front(arm_l=limb((166, 176), 192, 186, 54, 50), arm_r=limb((234, 176), 168, 174, 54, 50)),
    ], "loop"),
    "shoulder_shrug": ("front", "front", [
        seated_front(),
        seated_front(shoulders=[(166, 160), (234, 160)],
                     arm_l=[(166, 160), (158, 216), (172, 278)], arm_r=[(234, 160), (242, 216), (228, 278)]),
    ], "loop"),
    "knee_extension": ("side", "side", [
        seated_side(),
        seated_side(leg=[(185, 288), (262, 290), (334, 286), (340, 262)]),
    ], "loop"),
    "heel_toe": ("side", "side", [
        seated_side(leg=[(185, 288), (262, 290), (262, 364), (284, 348)],
                    far_leg=[(182, 286), (256, 287), (256, 362), (278, 346)]),
        seated_side(leg=[(185, 288), (262, 284), (266, 350), (290, 368)],
                    far_leg=[(182, 286), (256, 281), (260, 348), (284, 366)]),
    ], "loop"),
    "sit_to_stand": ("side", "side", _sit_to_stand(), "loop"),
    "band_row": ("side", "side", _band_row(), "loop"),
    "band_pull_apart": ("front", "front", _band_front(
        [(166, 176), (174, 200), (192, 206)], [(166, 176), (128, 188), (92, 194)], anchor_feet=False), "loop"),
    "band_curl": ("front", "front", _band_front(
        [(166, 176), (162, 232), (170, 286)], [(166, 176), (162, 232), (170, 182)]), "loop"),
    "band_side_raise": ("front", "front", _band_front(
        [(166, 176), (158, 228), (156, 278)], [(166, 176), (114, 178), (64, 182)]), "loop"),
    "heel_raise": ("side", "hold_side", _heel_raise(), "loop"),
    "back_leg_raise": ("side", "hold_side", [
        standing_side(),
        standing_side(leg=[(215, 222), (186, 288), (158, 352), (170, 372)]),
    ], "loop"),
    "side_leg_raise": ("front", "hold_front", [
        standing_front(),
        standing_front(leg_l=[(184, 224), (158, 290), (134, 354), (120, 358)]),
    ], "loop"),
    "one_leg_stand": ("front", "hold_front", [
        standing_front(),
        standing_front(leg_l=[(184, 224), (176, 272), (186, 332), (172, 334)]),
    ], "once"),
    # light dumbbells, or two bottles of water
    "db_curl": ("front", "front", [
        seated_front(**_arms([(166, 176), (162, 232), (170, 286)])),
        seated_front(**_arms([(166, 176), (162, 232), (170, 182)])),
    ], "loop"),
    "db_press": ("front", "front", [
        seated_front(**_arms([(166, 176), (138, 198), (144, 150)])),
        seated_front(**_arms([(166, 176), (150, 124), (160, 72)])),
    ], "loop"),
    "db_side_raise": ("front", "front", [
        seated_front(**_arms([(166, 176), (158, 228), (156, 278)])),
        seated_front(**_arms([(166, 176), (114, 178), (64, 182)])),
    ], "loop"),
    "db_front_raise": ("side", "side", [
        seated_side(arm=[(185, 178), (186, 232), (190, 284)], far_arm=[(181, 175), (182, 229), (186, 281)]),
        seated_side(arm=[(185, 178), (237, 180), (289, 182)], far_arm=[(181, 175), (233, 177), (285, 179)]),
    ], "loop"),
    # stretching: move into the position, and hold it
    "neck_stretch": ("front", "front", [seated_front(), seated_front(head=(205, 131), tilt=24)], "once"),
    "shoulder_stretch": ("front", "front", [
        seated_front(),
        seated_front(arm_r=[(234, 176), (200, 196), (150, 192)], arm_l=[(166, 176), (176, 226), (204, 200)]),
    ], "once"),
    "overhead_reach": ("front", "front", [
        seated_front(),
        seated_front(arm_l=[(166, 176), (176, 124), (196, 76)], arm_r=[(234, 176), (224, 124), (204, 76)]),
    ], "once"),
    "hamstring_stretch": ("side", "side", _hamstring(), "once"),
    "calf_stretch": ("side", "hold_side", _calf(), "once"),
    # standing, no chair
    "march_in_place": ("front", "none", _march_in_place(), "loop"),
    "reach_up": ("front", "none", [
        standing_free(),
        standing_free(arm_l=[(168, 112), (174, 62), (186, 16)], arm_r=[(232, 112), (226, 62), (214, 16)]),
    ], "loop"),
    "side_bend": ("front", "none", _side_bend(), "loop"),
    "squat": ("side", "none", _squat(), "loop"),
    "wall_pushup": ("side", "wall", _wall_pushup(), "loop"),
}

# ---------------------------------------------------------------------------
# Drawing a pose sequence
# ---------------------------------------------------------------------------

def _d(points):
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)


def _anim(attr, values, dur, mode):
    """SMIL animation over `values`; nothing if they are all the same."""
    if len(set(values)) == 1:
        return ""
    if mode == "loop":
        values = values + values[:1]
        repeat = 'repeatCount="indefinite"'
    else:
        repeat = 'fill="freeze"'
    n = len(values) - 1
    times = ";".join(f"{i / n:.3f}".rstrip("0").rstrip(".") or "0" for i in range(n + 1))
    splines = ";".join([".45 0 .55 1"] * n)
    return (f'<animate attributeName="{attr}" values="{";".join(values)}" dur="{dur}s" '
            f'keyTimes="{times}" calcMode="spline" keySplines="{splines}" {repeat}/>')


def figure(view, poses, mode="loop", dur=2.0, weights=False):
    """`weights`: a dumbbell in each hand. A pose may tilt the head with
    "tilt" (degrees, positive towards the right of the picture)."""
    poses = [dict(p) for p in poses]
    for pose in poses:
        pose.setdefault("tilt", 0)
    first = poses[0]
    keys = [k for k in first if k not in ("head", "tilt")]
    for pose in poses:
        assert set(pose) == set(first), "every pose needs the same parts"
        for key in keys:
            assert len(pose[key]) == len(first[key]), key
    order = ([k for k in keys if k.startswith("far_")] + [k for k in keys if k.startswith("band")]
             + [k for k in keys if not k.startswith(("far_", "band", "arm"))]
             + [k for k in keys if k.startswith("arm")])
    body = ""
    for key in order:
        if key.startswith("far_"):
            colour, width = FAR, 10
        elif key.startswith("band"):
            colour, width = BAND, 5
        else:
            colour, width = WHITE, 13 if key == "spine" else 11
        values = [_d(pose[key]) for pose in poses]
        body += (f'<path d="{values[0]}" stroke="{colour}" stroke-width="{width}">'
                 f'{_anim("d", values, dur, mode)}</path>')
        if key.startswith(("arm", "far_arm")):
            hx = [f"{pose[key][-1][0]:.1f}" for pose in poses]
            hy = [f"{pose[key][-1][1]:.1f}" for pose in poses]
            fill = FAR if key.startswith("far_") else WHITE
            body += (f'<circle cx="{hx[0]}" cy="{hy[0]}" r="7" fill="{fill}">'
                     f'{_anim("cx", hx, dur, mode)}{_anim("cy", hy, dur, mode)}</circle>')
            if weights:
                bars = [_d([(pose[key][-1][0] - 13, pose[key][-1][1]), (pose[key][-1][0] + 13, pose[key][-1][1])])
                        for pose in poses]
                colour = FAR if key.startswith("far_") else DUMBBELL
                body += (f'<path d="{bars[0]}" stroke="{colour}" stroke-width="13">'
                         f'{_anim("d", bars, dur, mode)}</path>')
    hx0, hy0 = first["head"]
    moves = [f"{pose['head'][0] - hx0:.1f} {pose['head'][1] - hy0:.1f}" for pose in poses]
    head_move = _anim("transform", moves, dur, mode).replace(
        "<animate ", '<animateTransform type="translate" ')
    face = front_face(hx0, hy0) if view == "front" else side_face(hx0, hy0)
    tilts = [f"{pose['tilt']:g} {hx0} {hy0 + 34}" for pose in poses]
    tilt = _anim("transform", tilts, dur, mode).replace("<animate ", '<animateTransform type="rotate" ')
    if tilt or first["tilt"]:
        face = f'<g transform="rotate({tilts[0]})">{face}{tilt}</g>'
    # the spine and neck go behind the head
    return body + f"<g>{face}{head_move}</g>"


def exercise_svg(name, dur=2.0, mirror=False):
    view, chair, poses, mode = EXERCISES[name]
    inner = floor() + CHAIRS[chair] + figure(view, poses, mode, dur, weights=name.startswith("db_"))
    if mirror:
        inner = f'<g transform="translate(400 0) scale(-1 1)">{inner}</g>'
    return svg(inner)


# ---------------------------------------------------------------------------
# Breathing: Emkay's face in a disc that grows when you breathe in, shrinks
# when you breathe out, and stays while you hold your breath.
# ---------------------------------------------------------------------------

SMALL, BIG = 0.62, 1.0


def breathing(state, seconds=0):
    guide = (f'<circle cx="200" cy="200" r="176" stroke="#333" stroke-width="3" '
             f'stroke-dasharray="4 10"/>')
    disc = (f'<circle cx="200" cy="200" r="176" fill="{BLUE}" fill-opacity=".16" '
            f'stroke="{BLUE}" stroke-width="6"/>')
    if state in ("in", "out"):
        a, b = (SMALL, BIG) if state == "in" else (BIG, SMALL)
        motion = (f'<animateTransform attributeName="transform" type="scale" values="{a};{b}" '
                  f'dur="{seconds}s" fill="freeze" calcMode="spline" keyTimes="0;1" '
                  f'keySplines=".45 0 .55 1"/>')
        disc = (f'<g transform="translate(200 200)"><g transform="scale({a})">'
                f'<g transform="translate(-200 -200)">{disc}</g>{motion}</g></g>')
    else:
        scale = {"hold_full": BIG, "hold_empty": SMALL, "rest": SMALL}[state]
        ring = ""
        if state.startswith("hold"):
            # a slow, quiet pulse of the edge: the breath is held, not gone
            ring = (f'<circle cx="200" cy="200" r="{176 * scale + 10:.0f}" stroke="{BLUE}" '
                    f'stroke-width="3" opacity=".5"><animate attributeName="opacity" '
                    f'values=".15;.6;.15" dur="2s" repeatCount="indefinite"/></circle>')
        disc = (f'<g transform="translate(200 200) scale({scale}) translate(-200 -200)">'
                f'{disc}</g>{ring}')
    return svg(guide + disc + front_face(200, 200, 74))


def breath_image(phase, seconds):
    """The picture of one breathing phase, as the skill names it."""
    if phase in ("in", "out"):
        return f"breathe_{phase}_{seconds:g}.svg"
    return f"breathe_{phase}.svg"


def well_done():
    """The end of a workout: Emkay's face in a ring, and confetti falling."""
    import random as _random
    rng = _random.Random(7)
    confetti = ""
    for k in range(26):
        x = rng.randrange(30, 370)
        colour = (BLUE, BAND, WHITE, "#9cd3f5")[k % 4]
        dur = rng.uniform(2.2, 3.6)
        begin = rng.uniform(0, 2)
        spin = rng.choice((-1, 1)) * rng.randrange(180, 540)
        confetti += (f'<rect x="{x}" y="-12" width="9" height="15" rx="2" fill="{colour}" opacity=".9">'
                     f'<animateTransform attributeName="transform" type="translate" values="0 0;'
                     f'{rng.randrange(-30, 30)} 420" dur="{dur:.2f}s" begin="{begin:.2f}s" repeatCount="indefinite"/>'
                     f'</rect>')
    ring = (f'<circle cx="200" cy="205" r="120" fill="{BLUE}" fill-opacity=".16" stroke="{BLUE}" stroke-width="6"/>'
            f'<circle cx="200" cy="205" r="138" stroke="{BAND}" stroke-width="3" stroke-dasharray="6 12">'
            f'<animateTransform attributeName="transform" type="rotate" values="0 200 205;360 200 205" '
            f'dur="12s" repeatCount="indefinite"/></circle>')
    return svg(ring + front_face(200, 205, 80) + confetti)


def all_images():
    """Every picture the skill uses, from exercises.json and routines.json:
    the tempo of each exercise sets how fast its picture moves."""
    exercises = json.loads((ROOT / "exercises.json").read_text())
    routines = json.loads((ROOT / "routines.json").read_text())
    images = {}
    for name in EXERCISES:
        info = exercises[name]
        dur = info.get("tempo", 2)
        images[f"{name}.svg"] = exercise_svg(name, dur)
        if info.get("sides"):
            images[f"{name}_other.svg"] = exercise_svg(name, dur, mirror=True)
    images["breathe_rest.svg"] = breathing("rest")
    images["well_done.svg"] = well_done()
    for routine in routines.values():
        if not isinstance(routine, dict):
            continue
        for phase, seconds in routine.get("breathing", []):
            images[breath_image(phase, seconds)] = breathing(phase, seconds)
    return images


def sheet(images, names, size=200, per_row=5):
    rows = math.ceil(len(names) / per_row)
    parts = "".join(
        images[n].replace("<svg ", f'<svg x="{(i % per_row) * size}" y="{(i // per_row) * size}" '
                                   f'width="{size}" height="{size}" ', 1)
        for i, n in enumerate(names))
    w, h = per_row * size, rows * size
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            f'<rect width="{w}" height="{h}" rx="16" fill="#000"/>{parts}</svg>\n')


# ---------------------------------------------------------------------------
# Frames: the picture at one moment, for screens without SMIL
# ---------------------------------------------------------------------------

def _ease(t):
    """Slow at both ends, as the keySplines of the SMIL pictures."""
    return t * t * (3 - 2 * t)


def _mix(a, b, f):
    """The pose a part of the way (f, 0-1) from pose a to pose b."""
    out = {}
    for key, value in a.items():
        other = b[key]
        if key == "tilt":
            out[key] = value + (other - value) * f
        elif key == "head":
            out[key] = (value[0] + (other[0] - value[0]) * f, value[1] + (other[1] - value[1]) * f)
        else:
            out[key] = [(x + (u - x) * f, y + (v - y) * f) for (x, y), (u, v) in zip(value, other)]
    return out


def pose_at(name, t):
    """The pose of an exercise at t: for a movement that repeats ("loop"),
    t is how far into one repetition (0-1, then again); for one that moves
    into a position and holds it ("once"), how far into getting there
    (1 and more: held)."""
    _view, _chair, poses, mode = EXERCISES[name]
    poses = [dict(p) for p in poses]
    for pose in poses:
        pose.setdefault("tilt", 0)
    if mode == "loop":
        poses = poses + poses[:1]
        t = t % 1.0
    else:
        t = min(1.0, max(0.0, t))
    n = len(poses) - 1
    x = t * n
    i = min(int(x), n - 1)
    return _mix(poses[i], poses[i + 1], _ease(x - i))


def frame(name, t, mirror=False):
    """The exercise's picture at t (see pose_at), without SMIL."""
    view, chair, _poses, mode = EXERCISES[name]
    inner = floor() + CHAIRS[chair] + figure(view, [pose_at(name, t)], mode, weights=name.startswith("db_"))
    if mirror:
        inner = f'<g transform="translate(400 0) scale(-1 1)">{inner}</g>'
    return svg(inner)


def is_loop(name):
    return EXERCISES[name][3] == "loop"


def breath_frame(state, progress, seconds=0.0):
    """The breathing picture `progress` (0-1) into a phase that lasts
    `seconds`, without SMIL: the disc grows or shrinks with the breath; a
    held breath's edge pulses slowly."""
    guide = (f'<circle cx="200" cy="200" r="176" stroke="#333" stroke-width="3" '
             f'stroke-dasharray="4 10"/>')
    disc = (f'<circle cx="200" cy="200" r="176" fill="{BLUE}" fill-opacity=".16" '
            f'stroke="{BLUE}" stroke-width="6"/>')
    progress = min(1.0, max(0.0, progress))
    ring = ""
    if state in ("in", "out"):
        a, b = (SMALL, BIG) if state == "in" else (BIG, SMALL)
        scale = a + (b - a) * _ease(progress)
    else:
        scale = {"hold_full": BIG, "hold_empty": SMALL}.get(state, SMALL)
        if state.startswith("hold"):
            pulse = .15 + .45 * (.5 - .5 * math.cos(math.pi * progress * seconds))
            ring = (f'<circle cx="200" cy="200" r="{176 * scale + 10:.0f}" stroke="{BLUE}" '
                    f'stroke-width="3" opacity="{pulse:.2f}"/>')
    disc = (f'<g transform="translate(200 200) scale({scale:.3f}) translate(-200 -200)">'
            f'{disc}</g>{ring}')
    return svg(guide + disc + front_face(200, 200, 74))
