# wp/c1e-public-pages, 24 Dec 2026

- **Date:** 24 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.5 (claude-opus-5-5)
- **Task:** Work package C.1e-2 of RC-018: the public read-only view of an open project (FR-194), a shipped workflow `public-view.yml` that installs the factory from one full commit of its public repository, runs `factory export --public` and publishes the folder with GitHub Pages; its row in the event policy of section 7.3, in the rights document and in the specification; a guide for the owner; delivered as a bundle, not pushed (AGENTS.md, rule 5).
- **Result and affected files:** src/factory/project_files/.github/workflows/public-view.yml (new), src/factory/project_setup.py (EVENT_POLICY); docs/03-architecture/spec/github-and-ci.md (7.3, section 15 new), docs/04-engineering-process/rights-and-credentials.md (section 2), docs/04-engineering-process/public-view-setup.md (new), docs/README.md; tests: tests/unit/test_public_view.py (new); tests/helpers/fake_github.py, tests/unit/test_project_setup.py, tests/unit/test_init.py, tests/unit/test_init_github.py, tests/unit/test_integration_project.py, tests/unit/test_draft_job.py, tests/security/test_rights.py adjusted to the fifth shipped workflow; the report and the handover README in docs/05-evaluation/reports/2026-12-24-c1e-public-pages/.
- **Human review:** Open.
