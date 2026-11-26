"""Write the gate script that the factory ships to a project, from the module factory.merge_rule.

Specification: docs/03-architecture/spec/github-and-ci.md, section 6.2, "One rule, one implementation".

Run:    python tools/make_gate_script.py            writes the copy
        python tools/make_gate_script.py --check    exit code 1 if the copy differs

The copy is the text of src/factory/merge_rule.py, unchanged, under a header
that says where it comes from. It is committed; edit the module, not the copy.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "factory" / "merge_rule.py"
COPY = ROOT / "src" / "factory" / "project_files" / ".factory" / "gate" / "approval_gate.py"

HEADER = """\
# Shipped by the AI Software Factory. Protected content of the project: it changes
# only through a change to the default branch that is itself verified and approved.
#
# This file is a copy of the module factory.merge_rule of the factory, written by
# tools/make_gate_script.py. The job `approval-gate` runs it; the core runs the
# module. Do not edit it here.
#
"""


def generated() -> str:
    """The text of the copy, with LF line endings whatever the checkout of the source has."""
    return HEADER + SOURCE.read_text(encoding="utf-8")


def main(argv: list[str]) -> int:
    text = generated()
    if "--check" in argv:
        current = COPY.read_text(encoding="utf-8") if COPY.is_file() else None
        if current != text:
            print(f"{COPY.relative_to(ROOT)} differs from {SOURCE.relative_to(ROOT)}; run tools/make_gate_script.py")
            return 1
        print("ok")
        return 0
    COPY.parent.mkdir(parents=True, exist_ok=True)
    with open(COPY, "w", encoding="utf-8", newline="\n") as file:
        file.write(text)
    print(f"wrote {COPY.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
