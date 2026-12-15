"""What has the form of a secret: tokens of GitHub and of the model provider, and the head of a private key (principle 4).

The one pattern the command line, the role runs and the General Manager scan with. It lies here, outside `factory.cli`,
so that the core (`factory.role_runs`) imports nothing of the command line.
"""

import re

SECRETS = re.compile(
    r"gh[pousr]_[A-Za-z0-9]{8,}|github_pat_[A-Za-z0-9_]{8,}|sk-[A-Za-z0-9_-]{8,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)")
