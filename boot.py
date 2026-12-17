"""Start-up setup needed by the .exe version. Must be imported first."""
import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)

if FROZEN:  # use the FFmpeg and Deno shipped with the app
    os.environ["PATH"] = str(Path(sys.executable).parent / "bin") + os.pathsep + os.environ["PATH"]

# The .exe also works as gallery-dl when photos.py asks for it
if len(sys.argv) > 1 and sys.argv[1] == "--gallery-dl":
    if sys.stdout is None:
        sys.stdout = sys.stderr = open(1, "w", errors="replace", buffering=1)
    import gallery_dl
    sys.argv = ["gallery-dl"] + sys.argv[2:]
    sys.exit(gallery_dl.main())

# A windowed .exe has no terminal; give libraries somewhere to print
if sys.stdout is None:
    sys.stdout = sys.stderr = open(os.devnull, "w")