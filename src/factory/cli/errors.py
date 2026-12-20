"""The exit code of `factory` for each outcome of an operation (command-line.md, section 5)."""

from __future__ import annotations

# outcome -> exit code. `done` and `nothing_to_do` are the two ways a command ends well.
EXIT_CODES = {"done": 0, "nothing_to_do": 0, "refused": 1, "usage": 2, "environment": 3, "platform": 4,
              "interrupted": 130}
