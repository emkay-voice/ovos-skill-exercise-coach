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

"""Write the exercise pictures (SVG) the skill's drawing.py draws.

    python tools/draw.py            # writes images/*.svg
    python tools/draw.py --sheet    # also docs/exercises.svg, all of them

To add an exercise: add its poses to EXERCISES in drawing.py and run this
script. A test checks that the files in images/ match it.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from drawing import EXERCISES, all_images, sheet  # noqa: E402


def main(out=ROOT / "images", with_sheet=False):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    images = all_images()
    for name, text in images.items():
        (out / name).write_text(text)
    if with_sheet:
        names = [f"{n}.svg" for n in EXERCISES] + ["breathe_in_4.svg"]
        (ROOT / "docs").mkdir(exist_ok=True)
        (ROOT / "docs" / "exercises.svg").write_text(sheet(images, names))
    return images


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--sheet"]
    made = main(args[0] if args else ROOT / "images", with_sheet="--sheet" in sys.argv)
    print(len(made), "pictures")
