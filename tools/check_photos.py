"""Check the robot photos in images/robots/ and the pictures the guides use in documentation/images/ by their pixels.

The files can differ in their bytes (a program that re-saves a PNG adds metadata) while the picture is the same, so a checksum of the file
cannot tell; this compares the decoded pixels instead. Run it from the project folder:  python tools/check_photos.py
Prints OK / DIFFERENT / MISSING for each picture; the exit status is 0 when all are as delivered with 0.8.19. A MISSING picture means the file
has not been copied into that folder yet (the help and the guides show "[picture: ...]" in its place, and simulation/test_help.py fails).
"""
import hashlib
import os
import sys

from PIL import Image

# (path under the project folder, expected size, a fingerprint of the decoded pixels)
PICTURES = [
    ("images/robots/torso_arm.png", (300, 420), "ffb4ad3ef9dc21dc"),
    ("images/robots/a2_biped.png", (300, 420), "a4362ec084efb46f"),
    ("images/robots/a2_5_wheelbase.png", (300, 420), "e742a08dd043cb05"),
    ("images/robots/a3.png", (300, 420), "1d542dc0e64ad84f"),
    ("images/robots/a3_wheelbase.png", (300, 420), "8809ea7e56c320d2"),
    ("documentation/images/topbar_connection.png", (1030, 404), "cbe39a7ef5c96589"),
]


def main():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    bad = 0
    for rel, size, want in PICTURES:
        path = os.path.join(here, *rel.split("/"))
        if not os.path.exists(path):
            print("MISSING    %s" % path)
            bad += 1
            continue
        im = Image.open(path)
        got = hashlib.sha256(im.convert("RGB").tobytes()).hexdigest()[:16]
        ok = got == want and im.size == size
        print("%-10s %s%s" % ("OK" if ok else "DIFFERENT", path, "" if ok else "   (size %dx%d, pixels %s; expected %s)" % (im.size + (got, want))))
        bad += 0 if ok else 1
    print("all %d pictures are as delivered" % len(PICTURES) if not bad else "%d picture(s) missing or different: copy them again, or they are your own pictures" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
