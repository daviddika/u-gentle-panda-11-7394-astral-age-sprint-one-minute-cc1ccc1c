"""make.fun entrypoint: hand in the video's still sheet.

Copies keyframes.jpg (the 8-still sheet of video.mp4) to
$MAKEFUN_OUTPUT_DIR/entry.png and prints that path. Standard library only,
no network, no writes outside the output directory.
"""

import os
import shutil

OUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
os.makedirs(OUT_DIR, exist_ok=True)
out = os.path.join(OUT_DIR, "entry.png")
shutil.copyfile(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "keyframes.jpg"),
    out,
)
print(out)
