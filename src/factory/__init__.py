"""The AI Software Factory."""

import os

# Windows then looks for a program named without a folder in PATH only, not in the current folder first. For what does not
# go through `factory.programs`: what the programs start that the factory starts (issue #184).
os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"
