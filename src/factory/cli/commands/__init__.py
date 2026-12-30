"""What each subcommand of `factory` does (command-line.md, section 4), one module per group of subcommands.

Each subcommand parses nothing itself: `app.py` parses the arguments, the function of the group calls the operation of
`factory.application` with them, and prints what the operation answers (FR-195). The command center calls the same
operations. The scripts of `tools/owner` call the functions of the first layer, which this package names as well.

No function checks less than the core. The core is asked every time; what a
command adds, it adds before the core is asked, and it never writes a record
the core would not write.
"""

import factory.adapters  # noqa: F401  `commands.factory.adapters`, which a test replaces

from factory.application import registry  # noqa: F401  `commands.registry`, which app.py reads
from factory.application.answer import interrupted  # noqa: F401
from factory.application.change import DECISIONS, decide_blocker, reject_change  # noqa: F401
from factory.application.context import resolve  # noqa: F401
from factory.application.read import collect, use_rows  # noqa: F401
from factory.application.seams import github_of  # noqa: F401  for tools/owner; the operations look it up on application.seams
from factory.application.recording import (  # noqa: F401
    approve_change,
    approve_states,
    controller_of,
    merge_change,
    merge_owner_change,
    records_of,
    unpushed,
)
from factory.application.setup import (  # noqa: F401
    API_BILLING_KEY_VARIABLE,
    ASSISTANT_KEY_VARIABLE,
    shipped_checks,
    shipped_lines,
)
from factory.application.task import follow_agent, follow_verification, step_lines  # noqa: F401
from factory.cli.commands._shared import (  # noqa: F401
    READING,
    registry_line,
    Result,
    Session,
    spans_registry,
)
from factory.cli.commands.center import export, serve  # noqa: F401
from factory.cli.commands.gm import gm_dismiss, gm_proposals, gm_run  # noqa: F401
from factory.cli.commands.intent import intent  # noqa: F401
from factory.cli.commands.managers import gm_ask, gm_new, gm_show, ops_ask, ops_dismiss, ops_new, ops_show  # noqa: F401
from factory.cli.commands.plan import approve_plan, plan_list, plan_pause, plan_resume, plan_run, plan_status  # noqa: F401
from factory.cli.commands.projects import project_create, projects_add, projects_list, projects_remove  # noqa: F401
from factory.cli.commands.read import (  # noqa: F401
    chain,
    graph,
    inbox,
    look,
    overview,
    portfolio,
    roles_catalog,
    status,
    use,
    workflow,
)
from factory.cli.commands.session import session_close, session_open, session_status  # noqa: F401
from factory.cli.commands.setup import confirm, doctor, init, ship, shipped  # noqa: F401
from factory.cli.commands.task import (  # noqa: F401
    approve_change_command,
    approve_task,
    decide,
    merge,
    pull,
    reject,
    resume,
    run,
    verify,
)
