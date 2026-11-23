# Interface Requirements (IR)

Status: Draft 1, 23 Nov 2026. Structure, rules, and stages are described in the [overview](README.md). Sources refer to the [vision](../01-vision/vision.md).

This file states which interfaces must exist and what they provide. What they look like in detail is defined by the specifications under `docs/03-architecture/spec/`.

## 1. Coding Agent

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| IR-001 | Coding agents must be connected through a standardised adapter interface. | G6, N1 | A | The core calls the agent only through this interface. |
| IR-002 | There must be conformance tests for the adapter interface. An agent counts as supported when its adapter passes them. | G6 | MVP | The conformance tests run against every existing adapter. |
| IR-003 | There must be an adapter for OpenCode that starts OpenCode automatically in a cloud environment. | G6, C2 | A | The walking skeleton runs with OpenCode without any manual step on the agent. |
| IR-004 | There must be a test adapter that passes the same conformance tests as the OpenCode adapter. | G6 | MVP | Both adapters pass the same test suite. |

## 2. Operation

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| IR-020 | The factory must be fully operable through the command line. | G8, section 2 | A | In stage A the walking skeleton runs, and in stage B J1 to J9 run, through the command line only. |
| IR-021 | Everything the dashboard can do must also be available through the command line. | G8, section 2 | C | For every action in the dashboard there is a command with the same result. |
| IR-022 | The dashboard must be a web interface that is reachable at a public address in the hosted operating mode. | G8, C1 | C | An invited person reaches the dashboard in the browser without installing anything. |
| IR-023 | Coding agents must be able to reach the functions of the factory through an interface. | G6, section 2 | later | Open: the vision names the interface, the MVP does not schedule it. |

## 3. External Services

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| IR-040 | Models must be accessed through OpenRouter as the first model provider. | C2 | A | The walking skeleton runs with a model through OpenRouter. |
| IR-041 | Project repositories must be hosted on GitHub. Branches, merges, and verification runs go through GitHub. | C2, P5 | A | The walking skeleton creates branch, verification run, and merge on GitHub. |
| IR-042 | The independent verification must run in CI. | G3, P5 | A | The evidence refers to a CI run. |
| IR-043 | The repository of the factory must have a devcontainer and be runnable in Codespaces. | C2, G2 | MVP | A fresh codespace builds and passes the tests without manual work. |
