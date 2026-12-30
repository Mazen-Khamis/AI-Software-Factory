"""Write the list of actions of the page from the action catalog (FR-196, ADR-0025).

Run:    python tools/make_page_actions.py            writes src/factory/center/next/src/actions.ts
        python tools/make_page_actions.py --check    exit code 1 if the file differs

The file is committed, so that the page builds without Python; edit the catalog
(src/factory/application/actions.py) or the frame below, not the file. After a
change build the page again (`npm run build` in src/factory/center/next).
"""
import json
import sys
from pathlib import Path

from factory.application import actions, project_create

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "src" / "factory" / "center" / "next" / "src" / "actions.ts"

FRAME = """\
// Written by tools/make_page_actions.py from the action catalog, src/factory/application/actions.py (FR-196). Do not edit it here.
// The operations the page may start (IR-028, IR-035): the route of each, its one typed field, whether it needs the owner's
// authority (a session, FR-192), its class and effect, and the equivalent terminal command, shown in the dialog (FR-174) and never sent.
// The page sends identifiers in the path and the typed field in the body; the core checks everything again.

export type Ids = {project?:string, task?:string, run?:string, plan?:string, blocker?:string, head?:string, prepared?:string, name?:string, confidentiality?:string}
export type Field = 'text'|'reason'|'note'|'question'|'description'
type Class = 'read_only'|'pre_authorised'|'approval_required'
type Entry = {label:string, class:Class, effect:string, route:string, typed:string, signed_by:string,
  field?:Field, owner?:boolean, kinds?:string[]}             // kinds: what the policy of an open session must list for it (ADR-0022 b)
export type Operation = Omit<Entry,'route'|'typed'> & {path:(ids:Ids) => string, command:(ids:Ids) => string}

export const LONGEST:Record<Field,number> = %(longest)s   // characters
export const CLASS_LABEL:Record<Class,string> = {read_only:'Read-only', pre_authorised:'Pre-authorised', approval_required:'Approval required'}

const table = {
%(entries)s
} satisfies Record<string,Entry>

export type Op = keyof typeof table
// {name} in a route or a command stands for the identifier of that name.
const fill = (text:string, ids:Ids, form:(value:string) => string) => text.replace(/\\{(\\w+)\\}/g, (_,name) => form(ids[name as keyof Ids] ?? ''))
// An identifier is data: one that holds a sign a shell reads never gets into a command to copy (issue #154).
const plain = (value:string) => /^[\\w./-]*$/.test(value) ? value : '?'
export const operations = Object.fromEntries(Object.entries(table as Record<Op,Entry>).map(([op,{route,typed,...entry}]) =>
  [op, {...entry, path:(ids:Ids) => fill(route,ids,encodeURIComponent), command:(ids:Ids) => fill(typed,ids,plain)}])) as Record<Op,Operation>
export const OPEN_SESSION = 'factory serve --session'       // what opens a session: only in the owner's terminal (ADR-0022)
// A new project (FR-200): the form of its name, and the steps of the command that creates it.
export const PROJECT_NAME = %(project_name)s
export const CREATE_STEPS:Record<string,string> = %(steps)s
export const FIELD_LABEL:Record<Field,string> = {text:'Text', reason:'Reason', note:'Note', question:'Question', description:'Description'}
"""


def entries() -> dict[str, dict]:
    """The operations of the page by name: every action with a route and a command, one per decision where it takes one."""
    found = {}
    for action in actions.CATALOG:
        if not (action.route and action.typed):
            continue
        entry = {"class": action.action_class, "effect": action.effect, "route": action.route.removeprefix("/v0/"),
                 "typed": f"factory {action.typed}", "signed_by": action.signed_by}
        entry |= {"field": given.name for given in action.inputs if given.longest}
        if action.owner:
            entry["owner"] = True
        if action.owner or action.signed_by == actions.RECORDING_AT_WORD:      # a pause needs no session, but an open one must list it
            entry["kinds"] = list(action.policy_kinds)
        chosen = next((given for given in action.inputs if given == actions.DECISION), None)
        for choice in chosen.choices if chosen else ():
            words = {name: entry[name].replace(f"{{{chosen.name}}}", choice) for name in ("route", "typed")}
            found[action.id + choice.capitalize()] = {"label": choice.capitalize(), **entry, **words}
        if not chosen:
            found[action.id] = {"label": action.title, **entry}
    return found


def generated() -> str:
    longest = {given.name: given.longest for action in actions.CATALOG for given in action.inputs if given.longest}
    lines = [f"  {json.dumps(name)}: {json.dumps(entry, ensure_ascii=False)}" for name, entry in entries().items()]
    return FRAME % {"longest": json.dumps(longest), "entries": ",\n".join(lines),
                    "project_name": json.dumps(actions.NEW_PROJECT.pattern), "steps": json.dumps(project_create.STEPS)}


def main(argv: list[str]) -> int:
    text = generated().encode("utf-8")
    name = PAGE.relative_to(ROOT).as_posix()
    if "--check" in argv:
        if PAGE.read_bytes() != text:
            print(f"{name} differs from the action catalog; run tools/make_page_actions.py")
            return 1
        print("ok")
        return 0
    PAGE.write_bytes(text)
    print(f"wrote {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
