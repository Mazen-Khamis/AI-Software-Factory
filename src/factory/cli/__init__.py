"""The command line `factory` (docs/03-architecture/spec/command-line.md).

One command through which the owner does everything stage A needs. It adds no
rule of the factory: every subcommand calls the core, and every check of the
core still applies.

    app         arguments, exit codes, the JSON form (section 5)
    commands    what each subcommand does; the scripts of tools/owner call the same functions
    views       inbox, chain and the table of runs, derived from records
    output      text for a terminal, plain text, JSON
    config      where the project, the keys and gh are (section 3)
    guard       the check of the factory checkout before a key is used (principle 5)
"""

from factory.cli.app import main

__all__ = ["main"]
