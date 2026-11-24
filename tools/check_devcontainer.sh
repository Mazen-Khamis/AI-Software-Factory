#!/usr/bin/env bash
# Checks the development environment (development workflow, sections 1 and 6).
# Exits non-zero and says why if a credential of the host is reachable or a
# tool has the wrong version. Otherwise prints the versions of the tools.
set -u

GH_MINIMUM="2.102.0"
GITLEAKS_EXPECTED="8.30.1"

problems=()

if [ -n "${SSH_AUTH_SOCK:-}" ] && [ -S "${SSH_AUTH_SOCK}" ]; then
  problems+=("SSH_AUTH_SOCK points to an existing socket (${SSH_AUTH_SOCK}): an SSH agent is forwarded into this environment.")
fi

helpers="$(git config --get-all credential.helper 2>/dev/null || true)"
if [ -n "${helpers}" ]; then
  problems+=("A Git credential helper is configured: $(printf '%s' "${helpers}" | tr '\n' ' ')")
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
