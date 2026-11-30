#!/usr/bin/env bash
# Checks the development environment (development workflow, sections 1 and 6).
# Exits non-zero and says why if a credential of the host is reachable or a
# tool has the wrong version. Otherwise prints the versions of the tools.
set -u

GH_MINIMUM="2.102.0"
GITLEAKS_EXPECTED="8.30.1"
ACTIONLINT_EXPECTED="1.7.12"

problems=()
warnings=()

if [ -n "${SSH_AUTH_SOCK:-}" ] && [ -S "${SSH_AUTH_SOCK}" ]; then
  problems+=("SSH_AUTH_SOCK points to an existing socket (${SSH_AUTH_SOCK}): an SSH agent is forwarded into this environment.")
fi

# An agent can also be reachable through a socket that SSH_AUTH_SOCK does not
# name, for example the one VS Code forwards. ssh-add -l exits with 0 or 1 if
# an agent answers and with 2 if none does.
for socket in /tmp/vscode-ssh-auth-*.sock /tmp/ssh-*/agent.*; do
  [ -S "${socket}" ] || continue
  if ! command -v ssh-add >/dev/null 2>&1; then
    problems+=("The socket ${socket} exists, and ssh-add is missing, so it cannot be checked whether an SSH agent answers on it.")
    continue
  fi
  SSH_AUTH_SOCK="${socket}" ssh-add -l >/dev/null 2>&1
  status=$?
  if [ "${status}" -eq 0 ] || [ "${status}" -eq 1 ]; then
    problems+=("An SSH agent answers on the socket ${socket}.")
  fi
done

helpers="$(git config --get-all credential.helper 2>/dev/null || true)"
if [ -n "${helpers}" ]; then
  message="A Git credential helper is configured: $(printf '%s' "${helpers}" | tr '\n' ' ')"
  if [ "${CODESPACES:-}" = "true" ]; then
    # Decision of the owner: GitHub Codespaces configures its own helper, with
    # a token limited to this repository.
    warnings+=("${message} (accepted in a codespace)")
  else
    problems+=("${message}")
  fi
fi

gh_version=""
if command -v gh >/dev/null 2>&1; then
  gh_version="$(gh --version 2>/dev/null | sed -n '1s/^gh version \([0-9][0-9.]*\).*/\1/p')"
fi
if [ -z "${gh_version}" ]; then
  problems+=("GitHub CLI (gh) is not installed or does not report its version.")
elif [ "$(printf '%s\n%s\n' "${GH_MINIMUM}" "${gh_version}" | sort -V | head -n 1)" != "${GH_MINIMUM}" ]; then
  problems+=("GitHub CLI is ${gh_version}; at least ${GH_MINIMUM} is required.")
fi

gitleaks_version=""
if command -v gitleaks >/dev/null 2>&1; then
  gitleaks_version="$(gitleaks version 2>/dev/null | head -n 1 | sed 's/^v//')"
fi
if [ -z "${gitleaks_version}" ]; then
  problems+=("Gitleaks is not installed or does not report its version.")
elif [ "${gitleaks_version}" != "${GITLEAKS_EXPECTED}" ]; then
  problems+=("Gitleaks is ${gitleaks_version}; exactly ${GITLEAKS_EXPECTED} is required.")
fi

actionlint_version=""
if command -v actionlint >/dev/null 2>&1; then
  actionlint_version="$(actionlint -version 2>/dev/null | head -n 1 | sed 's/^v//')"
fi
if [ -z "${actionlint_version}" ]; then
  problems+=("actionlint is not installed or does not report its version.")
elif [ "${actionlint_version}" != "${ACTIONLINT_EXPECTED}" ]; then
  problems+=("actionlint is ${actionlint_version}; exactly ${ACTIONLINT_EXPECTED} is required.")
fi

# The packages of pyproject.toml, with the development packages. A container
# made before a dependency was added does not have it until the project is
# installed again.
packages="$(python "$(dirname "$0")/check_packages.py" 2>&1)"
if [ "$?" -ne 0 ]; then
  problems+=("The Python environment does not have the packages of pyproject.toml; run: python -m pip install -e \".[dev]\"
${packages}")
fi

for warning in ${warnings[@]+"${warnings[@]}"}; do
  echo "check_devcontainer: warning: ${warning}" >&2
done

if [ "${#problems[@]}" -gt 0 ]; then
  echo "check_devcontainer: the environment does not meet the development workflow:" >&2
  for problem in "${problems[@]}"; do
    echo "  - ${problem}" >&2
  done
  exit 1
fi

echo "Python:   $(python --version 2>&1)"
echo "Git:      $(git --version)"
echo "gh:       ${gh_version}"
echo "Gitleaks: ${gitleaks_version}"
echo "actionlint: ${actionlint_version}"
