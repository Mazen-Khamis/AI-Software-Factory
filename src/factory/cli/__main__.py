"""`python -m factory.cli` is the same as the console script `factory`."""

import sys

from factory.cli.app import main

if __name__ == "__main__":
    sys.exit(main())
