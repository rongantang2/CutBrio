"""Entry point for an editable source checkout and the Windows distribution."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cutbrio.cli import main

if __name__ == "__main__":
    sys.exit(main())
