"""Command center v0: a local, read-only view of the factory (proposal: RC-003 Draft 5, contract factory/command-center/0).

    resources   what a reading command answered, as a resource of the contract (pure functions)
    adapters    where the answers come from: the fixtures of the contract, or the command line
    server      `factory serve`: HTTP on 127.0.0.1, GET only, with the static frontend

The server never signs, never writes a record and never calls GitHub. It
computes no status: a field the core does not deliver is left out, and the
frontend shows it as "not available".
"""
