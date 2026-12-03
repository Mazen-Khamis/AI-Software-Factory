# C. Product Ideas

Status: **research, not reviewed; proposals for the optimization backlog.** 3 Dec 2026. None of these is decided or required. Each idea names the smallest test that would prove it and the stage it belongs to. "A.1" means the scope given for this scouting, which is wider than the draft of RC-003 on `main`; see the [executive summary](executive-summary.md). Facts about tools are in [B-ranking.md](B-ranking.md) and [A-landscape.md](A-landscape.md) with their sources; what is written here is proposal and therefore assumption.

| No. | Idea | Stage |
| --- | --- | --- |
| 1 | The inbox as the first screen | A.1 |
| 2 | Every colour shows its rule | A.1 |
| 3 | The chain of records as a graph one can walk | A.1 |
| 4 | The project graph behind an adapter | A.1 |
| 5 | Proposals as a kind of their own | A.1 |
| 6 | The assistant as a text field first | A.1 |
| 7 | Push-to-talk with visible states of an utterance | A.1 |
| 8 | Policy card before the session key | A.1 |
| 9 | Cost per change as an estimate with its label | A.1 |
| 10 | Public view as a one-way export | A.1 |
| 11 | One command to install, with a printed fingerprint | A.1 |
| 12 | Daily digest | B |
| 13 | Lessons file per project | B |
| 14 | Canary across the barrier between roles | B |
| 15 | Outliers by median, not by feeling | later |

## 1. The inbox as the first screen

The command center opens on what waits for a human decision, across projects, each item with its reason and the exact command that resolves it. `factory inbox --json` already returns this for one project.

- **Benefit:** management by exception from the first day; the same content as the terminal, so nothing new has to be believed.
- **Risk:** a second place that shows state may differ from the first. The view must be a projection of the same call, never its own computation.
- **Smallest test:** for one project with three open items, the screen and `factory inbox --json` list the same items in the same order; a new record appears on the screen without a reload.

## 2. Every colour shows its rule

A traffic light per project and per run, and next to each colour the rule that produced it ("approval of the change waits since 3 days", "run ended at its turn limit"). No colour is ever set by a person or by an agent.

- **Benefit:** avoids a status that is green outside and red inside; a colour can be traced to records.
- **Risk:** too many rules make everything yellow. Start with four: a decision waits; a limit was hit; a check failed; a signature or a state does not match.
- **Smallest test:** for a fixture set of records, each rule fires on exactly the cases written down beforehand, and a project without any open item is green with the text "nothing waits".

## 3. The chain of records as a graph one can walk

Requirement, task, approved states, work order, run, evidence, approval, merge commit as a layered graph. A click on a node shows the record, who signed it and whether the signature was checked.

- **Benefit:** the strongest property of the factory, traceability, becomes visible; O-25 of the findings of stage A (value not visible).
- **Risk:** showing "signed" without verifying misleads. The node must say "verified by the core" or "not verified here".
- **Smallest test:** for the chain of one merged requirement, the graph has the same nodes and links as `factory chain --json`, and a record with a broken signature is shown as such.

## 4. The project graph behind an adapter

The knowledge graph of the code from Graphify, drawn by the command center's own component from `graph.json`, read through an adapter that validates it against an own schema and refuses what does not conform.

- **Benefit:** a view of the code next to the view of the records; later a link from a task's allowed paths to the nodes they touch.
- **Risk:** the tool is before version 1.0 and changes fast; it picks a provider key from the environment unless told not to; its output holds labels derived from the source and must not go into the public view.
- **Smallest test:** experiment 3 of [E-experiments.md](E-experiments.md).

## 5. Proposals as a kind of their own

Everything the assistant or the interface wants to change is a proposal: an object with what, why, grounded in which records, and the command a human would run. A proposal is never a record of the factory and never evidence. The human runs the command in the terminal, where the key is.

- **Benefit:** "agents propose, the core decides" becomes a data type; nothing on the screen can approve.
- **Risk:** a proposal that looks like a button invites a click that signs. In A.1 a proposal ends in a command to copy, not in an action.
- **Smallest test:** no endpoint of the local server writes under `approvals/`, `rejections/` or `decisions/`; a test of the contract asserts it.

## 6. The assistant as a text field first

The same closed tool set (read, summarise, navigate, propose) behind a text field, before any audio. Voice is then a second input to the same thing.

- **Benefit:** separates the question "is the assistant useful" from "does speech recognition work"; testable without a microphone.
- **Risk:** text from records and from repositories reaches the model and may carry instructions. With no writing tool the damage is a wrong summary or a wrong proposal, which a human still reads.
- **Smallest test:** experiment 4.

## 7. Push-to-talk with visible states of an utterance

A key held while speaking; the transcript appears as provisional, may be corrected or abandoned, and is committed on release. Only a committed utterance reaches the model. The states are shown, so the human sees what was understood before anything happens.

- **Benefit:** no wake word, no open microphone, no turn detection; the four states of the planned extension exist from the start.
- **Risk:** latency of a local recogniser (an estimate of two to three seconds to the first spoken word, not measured); German quality unknown.
- **Smallest test:** experiment 5.

## 8. Policy card before the session key

Before the human key is unlocked for a session, the terminal shows the policy that will be in force: its hash, who signed it, what it allows (for example "approve the states of a task whose tests did not change") and what always needs a passphrase. The command center shows the same card, read-only, and whether a session is open and until when.

- **Benefit:** the human sees what an unlocked key can do before unlocking it; every approval names the policy it was made under.
- **Risk:** the whole idea rests on a key that other processes of the same user cannot use; see experiment 1.
- **Smallest test:** an approval made in a session carries the hash of the policy, and an approval outside what the policy allows is refused by the core with the rule named.

## 9. Cost per change as an estimate with its label

Per merged change: tokens per model, the estimate at list price, the number of attempts, minutes of the jobs. Always labelled "estimate, not billed" while the access is a subscription.

- **Benefit:** the first number for stage D (factory against agent alone) without any new access.
- **Risk:** a dollar figure reads like a bill. The label and the word "estimate" belong to the field, not to the screen.
- **Smallest test:** for three runs, the sum per change equals the sum of the run records of its attempts; a run without reported usage is counted as "not reported", not as zero.

## 10. Public view as a one-way export

One command writes static pages from a projection with an allow-list of fields: project name, counts, states of chains, dates. No paths, no account names beyond the repository, no text of tasks unless marked public, no graph of the code. The pages say when they were made and from which commit of the records branch.

- **Benefit:** "shown in public, decided locally" with no server and no login.
- **Risk:** publishing by accident. A schema for the public projection with `additionalProperties: false` and a scan of the output before it is written.
- **Smallest test:** an export from a fixture that contains a path, a token-like string and a private project holds none of them, and a test fails if a field outside the allow-list is added.

## 11. One command to install, with a printed fingerprint

`uv tool install` (or `pipx`) of a pinned version, then `factory doctor`, which prints the version, the hash of the shipped files and what is missing.

- **Benefit:** the setup hour of stage A shrinks; the fingerprint ties a project to the release it runs.
- **Risk:** hash checking for a tool installation was not found in the documentation of `uv` (not verified); a one-line installer that pipes a script into a shell would be worse than the manual steps.
- **Smallest test:** experiment 2.

## 12. Daily digest

One generated text per day across all projects: what was merged, what waits and since when, what hit a limit, what was used. The same projection as the inbox, written to a file.

- **Benefit:** one moment of attention per day instead of interruptions.
- **Risk:** a digest nobody reads; it should be short enough to be read aloud by the assistant in under a minute.
- **Smallest test:** the digest of a fixture day lists exactly the records of that day, in a fixed order.

## 13. Lessons file per project

One file in the repository with dated lessons of the agents ("do this instead"), capped per category, changed only by pull request, named in the central agent definition. The auto memory of the coding agent is switched off for runs of the factory or declared a personal convenience.

- **Benefit:** memory that is versioned, reviewable and the same in every job.
- **Risk:** an agent writing instructions for later agents is a path for injected text; hence the pull request.
- **Smallest test:** two runs of the same task, one with and one without the file, with a lesson that prevents a known mistake; the difference is recorded.

## 14. Canary across the barrier between roles

A random string planted in what one role may see and another may not (for example the acceptance tests for the implementing agent). The gate searches the transcript and the diff of the other role for it.

- **Benefit:** the information barrier is tested, not assumed.
- **Risk:** a canary proves a leak, not its absence; an agent could transform the string.
- **Smallest test:** a deliberately leaking setup is caught; the normal setup is not.

## 15. Outliers by median, not by feeling

Once about ten runs of a project exist, a run whose duration or estimated cost lies far from the median (modified z-score above 3.5, as a statistics handbook gives it) is yellow with the numbers shown. Before that, fixed limits only.

- **Benefit:** anomaly detection that needs no library and explains itself.
- **Risk:** with few runs every run is an outlier; the rule must stay silent below its minimum.
- **Smallest test:** on a recorded series with one planted outlier, the rule marks that run and no other.
