# ADR-0030: A Grant to Create Projects, Signed at the Start of a Session

Status: accepted, 30 Dec 2026, Mazen Khamis, with RC-026. Adds to [ADR-0009](ADR-0009-owner-changes.md) (owner changes) and [ADR-0022](ADR-0022-session-at-server-start.md) (the session); replaces point 2 of [ADR-0029](ADR-0029-project-creation-and-operations-manager.md). Follows the [architecture principles](../principles.md).

## Requirements served

SR-058, FR-200, FR-199; vision 1.4, section 8 (J1) and rule R9.

## Context

1. The owner wants to create a project in the browser, from a proposal of the General Manager, with one click and without copying a command.
2. The frame of a project (confidentiality, allowed models, approvers) is the root of its trust. The core accepts a frame only when it is signed with the human key (ADR-0009). The human key never leaves the owner's terminal and is never held unlocked (ADR-0005).
3. The session key, unlocked at the start of the server (ADR-0022), signs only the kinds a signed policy lists, for projects that already have a frame. It cannot sign a frame: a frame signed with it would be refused by the core, and allowing it would let whoever holds the session sign the root of trust of any new project.
4. The same problem was solved for plans: what the session may do is signed with the human key when the session starts.

## Options considered

| | (a) Terminal only | (b) The session key signs the frame | (c) A grant signed at the start |
| --- | --- | --- | --- |
| In the browser | no | yes | yes |
| Root of trust | human key | session key | human key |
| What a stolen session could do | nothing new | create projects with any frame | create at most N `open` projects with the frame the owner signed, until the session ends |

## Decision

Option (c).

1. **The grant.** `factory serve --session --projects N` (N from 1 to 5; the owner's configuration may set a default, `project_grant = 2`) asks, after the passphrase of the session, for the human key once more and signs with it a record `project-grant` on the factory's own state: the session it belongs to, N, the end of the session, and the **frame template** in full (confidentiality `open`, the allowed roles and models, the approvers, the policy of the new project or none). The template is shown before it is signed. Without `--projects` there is no grant.
2. **Creating a project under the grant.** The dialog of `project-create` (ADR-0029) needs a grant with a count left; the confidentiality must be `open`. The core creates the repository, writes the frame **as the template, byte for byte**, adds a binding signed with the session key (project name, repository, grant id, the hash of the template) and counts the use in the grant. Every other step is as ADR-0029, point 3.
3. **What the core accepts as a frame.** Either a frame signed with the human key, as before, or a frame equal to the template of a `project-grant` signed with the human key, together with a binding signed with the session key of that grant's session, made before the grant ended and within its count. Anything else is refused as today.
4. **What does not change.** A frame of a project that is not `open`, any frame other than the template, and every later owner change of a frame need the human key in the terminal. The grant gives the session no other right. A manager may only prepare the action; it never sees the grant.
5. **The terminal path stays.** Without a grant, or when the count is used up, the dialog shows the command `factory project create …` with the values filled in.

## Consequences

- J1 works in the browser for `open` projects with one click, and the root of trust of every project still rests on the human key.
- The start of a session asks for the human key one more time when `--projects` is given.
- A record kind `project-grant` and a binding are added; the gate of a project is not affected, because a project's own records start after its frame.

## Open

1. Whether the template may name a GitHub organisation instead of the owner's account. Not in the first version.

## Accepted by

Mazen Khamis, 30 Dec 2026, with RC-026
