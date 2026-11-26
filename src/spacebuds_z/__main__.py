"""Allow running via `python -m spacebuds_z`."""

import sys
from .cli import main

if __name__ == "__main__":
    sys.exit(main())
