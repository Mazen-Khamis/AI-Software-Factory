"""What each subcommand of `factory` does (command-line.md, section 4), one module per group of subcommands.

Two layers. The functions of the first layer take a project folder, a key
path and what else they need, call the core, and return what the core
returned; the scripts of `tools/owner` call the same functions. The
functions of the second layer, one per subcommand, add what the command line
adds: the answer to a repeated command (principle 2), what is shown before a
signature, and the next step (section 5).

No function checks less than the core. The core is asked every time; what a
command adds, it adds before the core is asked, and it never writes a record
the core would not write.
"""

import factory.adapters  # noqa: F401  `commands.factory.adapters`, which a test replaces

from factory.application import registry  # noqa: F401  `commands.registry`, which app.py reads
from factory.cli.commands._shared import (  # noqa: F401
    _role_adapter,
    _with_key,
    approve_change,
    approve_states,
    controller_of,
    github_of,
    interrupted,
    merge_change,
    merge_owner_change,
    new_clock,
    package_scanner,
    READING,
    records_of,
    registry_line,
    resolve,
    Result,
    Session,
    sleep,
    spans_registry,
    stdin_is_terminal,
    unpushed,
)
from factory.cli.commands.setup import (  # noqa: F401
    API_BILLING_KEY_VARIABLE,
    ASSISTANT_KEY_VARIABLE,
    confirm,
    doctor,
    init,
    shipped,
    shipped_checks,
    shipped_lines,
    tool_version,
)
from factory.cli.commands.projects import (  # noqa: F401
    projects_add,
    projects_list,
    projects_remove,
)
from factory.cli.commands.intent import (  # noqa: F401
    draft_platform,
    intent,
)
from factory.cli.commands.task import (  # noqa: F401
    _approving_key,
    approve_change_command,
    approve_task,
    decide,
    decide_blocker,
    DECISIONS,
    follow_agent,
    follow_verification,
    merge,
    reject,
    reject_change,
    resume,
    run,
    step_lines,
    verify,
)
from factory.cli.commands.plan import (  # noqa: F401
    approve_plan,
    plan_list,
    plan_pause,
    plan_resume,
    plan_run,
    plan_status,
)
from factory.cli.commands.session import (  # noqa: F401
    session_close,
    session_open,
    session_status,
)
from factory.cli.commands.read import (  # noqa: F401
    chain,
    collect,
    export,
    graph,
    inbox,
    overview,
    portfolio,
    roles_catalog,
    serve,
    status,
    STATUS_ROWS,
    use,
    use_rows,
    workflow,
)
from factory.cli.commands.gm import (  # noqa: F401
    gm_dismiss,
    gm_proposals,
    gm_run,
)
