"""The application functions of the factory: one layer that the command line and the command center both call (FR-195, RC-018).

Each operation takes typed arguments and returns a typed result, or raises an error of `errors`. It prints nothing,
parses no arguments and knows no output format: what a person reads while it runs goes to the `report` of its context,
which the command line gives as its output and the command center as nothing. Below this layer lies the core.
"""
