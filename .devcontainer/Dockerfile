# Development environment of the factory (IR-043, development workflow, section 6).
#
# Base: official devcontainer image for Python 3.12, tag 3.12-bookworm, pinned by digest.
# Git comes with the base image.
FROM mcr.microsoft.com/devcontainers/python:3.12-bookworm@sha256:810cf704128b9d4fa64dc14576335655340871e7a2c046bb08f7952549cb92c5

# GitHub CLI, from https://github.com/cli/cli/releases/tag/v2.102.0
# Checksums from gh_2.102.0_checksums.txt of that release.
ARG GH_VERSION=2.102.0
ARG GH_SHA256_AMD64=bb766f710eef8ede859c18578c72c327597cd4c8a85b06001b1f3843c6019386
ARG GH_SHA256_ARM64=7862c86c72f43df3a2d93ddde6f473285b4e2af61b494849846827e513ef6484

# Gitleaks, from https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1
# Checksums from gitleaks_8.30.1_checksums.txt of that release.
ARG GITLEAKS_VERSION=8.30.1
ARG GITLEAKS_SHA256_X64=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
ARG GITLEAKS_SHA256_ARM64=e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080

# actionlint, from https://github.com/rhysd/actionlint/releases/tag/v1.7.12
# Checksums from actionlint_1.7.12_checksums.txt of that release. It checks the
# workflows that the factory ships to a project.
ARG ACTIONLINT_VERSION=1.7.12
ARG ACTIONLINT_SHA256_AMD64=8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8
ARG ACTIONLINT_SHA256_ARM64=325e971b6ba9bfa504672e29be93c24981eeb1c07576d730e9f7c8805afff0c6

# The build fails if an archive does not have the expected checksum.
RUN set -eu; \
    arch="$(dpkg --print-architecture)"; \
    case "$arch" in \
      amd64) gh_arch=amd64; gh_sha="$GH_SHA256_AMD64"; gl_arch=x64; gl_sha="$GITLEAKS_SHA256_X64"; al_sha="$ACTIONLINT_SHA256_AMD64" ;; \
      arm64) gh_arch=arm64; gh_sha="$GH_SHA256_ARM64"; gl_arch=arm64; gl_sha="$GITLEAKS_SHA256_ARM64"; al_sha="$ACTIONLINT_SHA256_ARM64" ;; \
      *) echo "unsupported architecture: $arch" >&2; exit 1 ;; \
    esac; \
    tmp="$(mktemp -d)"; \
    curl -fsSL -o "$tmp/gh.tar.gz" \
      "https://github.com/cli/cli/releases/download/v${GH_VERSION}/gh_${GH_VERSION}_linux_${gh_arch}.tar.gz"; \
    echo "${gh_sha}  $tmp/gh.tar.gz" | sha256sum -c -; \
    tar -xzf "$tmp/gh.tar.gz" -C "$tmp"; \
    install -m 0755 "$tmp/gh_${GH_VERSION}_linux_${gh_arch}/bin/gh" /usr/local/bin/gh; \
    curl -fsSL -o "$tmp/gitleaks.tar.gz" \
      "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_linux_${gl_arch}.tar.gz"; \
    echo "${gl_sha}  $tmp/gitleaks.tar.gz" | sha256sum -c -; \
    tar -xzf "$tmp/gitleaks.tar.gz" -C "$tmp" gitleaks; \
    install -m 0755 "$tmp/gitleaks" /usr/local/bin/gitleaks; \
    curl -fsSL -o "$tmp/actionlint.tar.gz" \
      "https://github.com/rhysd/actionlint/releases/download/v${ACTIONLINT_VERSION}/actionlint_${ACTIONLINT_VERSION}_linux_${gh_arch}.tar.gz"; \
    echo "${al_sha}  $tmp/actionlint.tar.gz" | sha256sum -c -; \
    tar -xzf "$tmp/actionlint.tar.gz" -C "$tmp" actionlint; \
    install -m 0755 "$tmp/actionlint" /usr/local/bin/actionlint; \
    rm -rf "$tmp"; \
    git --version; gh --version; gitleaks version; actionlint -version

# Node LTS for ADR-0017. Checksums from nodejs.org/dist/v24.14.0/SHASUMS256.txt
ARG NODE_VERSION=24.14.0
ARG NODE_SHA256_AMD64=dbf5b8665dec15e59e6359a517fefb47b23fdb9152d8def975b9bca3dfc6d355
ARG NODE_SHA256_ARM64=f44740cd218de8127f1c44c41510a3a740fa5c9c8d1cdce1c3bedada79f3cde7
RUN set -eu; \
    case "$(dpkg --print-architecture)" in \
      amd64) arch=x64; checksum="$NODE_SHA256_AMD64" ;; \
      arm64) arch=arm64; checksum="$NODE_SHA256_ARM64" ;; \
      *) exit 1 ;; \
    esac; \
    archive="$(mktemp)"; \
    curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-${arch}.tar.gz" -o "$archive"; \
    echo "$checksum  $archive" | sha256sum -c -; \
    tar -xzf "$archive" -C /usr/local --strip-components=1; \
    rm "$archive"; node --version; npm --version
