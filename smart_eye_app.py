import sys

import mediapipe  # noqa: F401  (must load before PyQt5 on Windows)

from ui.main import main

if __name__ == "__main__":
    sys.exit(main())