"""A clone of a repository on GitHub that is no project yet, for the tests of `factory init` (RC-010).

One commit on main, a bare repository as origin (reached through an insteadOf
rewrite of the GitHub address), two throwaway keys, the fake of GitHub with the
settings of a repository the owner has configured but not protected, and
`factory` called in the clone. The confirmations are answered from a list.
"""

import re
import subprocess

import factory.verification
from factory.cli import app, commands
from factory.application import guard, seams
from helpers.cli_project import REPO, Answer
from helpers.fake_github import FakeGitHub
from helpers.records_project import keygen, public


def git(folder, *args, check=True):
    done = subprocess.run(["git", "-C", str(folder), "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                           "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args], capture_output=True, text=True)
    assert done.returncode == 0 or not check, done.stderr
    return done.stdout.strip()


class Fresh:
    """A clone of a repository on GitHub that is no project yet: one commit on main, a remote, two keys, the fake of GitHub."""

    MUTATING = FakeGitHub.WRITES

    def __init__(self, tmp_path, monkeypatch, capsys):
        self.tmp, self.capsys, self.monkeypatch = tmp_path, capsys, monkeypatch
        self.repo = tmp_path / "clone"
        self.repo.mkdir()
        git(tmp_path, "init", "-q", "-b", "main", str(self.repo))
        (self.repo / "README.md").write_bytes(b"a project\n")
        git(self.repo, "add", "README.md")
        git(self.repo, "commit", "-q", "-m", "first")
        self.remote = tmp_path / "origin.git"
        git(tmp_path, "init", "-q", "--bare", "-b", "main", str(self.remote))
        git(self.repo, "remote", "add", "origin", "https://github.com/owner/trusscalc.git")
        git(self.repo, "remote", "set-url", "--push", "origin", str(self.remote))
        git(self.repo, "config", "url." + str(self.remote).replace("\\", "/") + ".insteadOf", "https://github.com/owner/trusscalc.git")
        git(self.repo, "push", "-q", "origin", "main")
        self.human, self.recording = keygen(tmp_path, "human"), keygen(tmp_path, "recording")
        self.github = FakeGitHub()
        self.github.set_up(public(self.human))
        self.github.protection = None                 # a repository that is no project yet has no rule of main
        self.answers, self.questions = [], []
        monkeypatch.setattr(factory.verification, "GhCli", lambda name, *more: self.github)
        monkeypatch.setattr(guard, "problem", lambda folder=None: None)
        monkeypatch.setattr(seams, "stdin_is_terminal", lambda: True)
        monkeypatch.setattr(commands, "confirm", self.confirm, raising=False)
        monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
        monkeypatch.setenv("FACTORY_HUMAN_KEY", str(self.human))
        for name in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"):           # the identity of the owner, for the signed commit
            monkeypatch.setenv(name, "owner")
        for name in ("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
            monkeypatch.setenv(name, "owner@example.invalid")
        monkeypatch.setenv("FACTORY_RECORDING_KEY", str(self.recording))
        for name in ("FACTORY_PROJECT", "FACTORY_GH", "NO_COLOR"):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.chdir(self.repo)

    def confirm(self, out, question):
        self.questions.append(question)
        return self.answers.pop(0)

    def factory(self, *arguments):
        """Call `factory` in the clone. `--repo` names the repository, as the CLI tests do: the remote is a local path here."""
        self.capsys.readouterr()
        code = app.main([str(a) for a in arguments] + ["--repo", REPO])
        shown = self.capsys.readouterr()
        return Answer(code, shown.out, shown.err, list(arguments))

    def refs(self):
        return git(self.repo, "for-each-ref", "--format=%(refname) %(objectname)") + "\n" + \
            git(self.remote, "for-each-ref", "--format=%(refname) %(objectname)")

    def tree(self):
        return sorted(str(p.relative_to(self.repo)).replace("\\", "/") for p in self.repo.rglob("*") if p.is_file() and ".git" not in p.parts)

    def staged(self):
        return git(self.repo, "diff", "--cached", "--name-only").split()


def steps_shown(answer):
    """id -> state, from the JSON or the text of an answer."""
    if answer.arguments and "--json" in answer.arguments:
        return {step["id"]: step["state"] for step in answer.json["data"]["plan"]}
    return {m.group(1): m.group(2) for m in re.finditer(r"^(\S[^\n]*?)\s{2,}(ok|to do|next run|waiting|owner|BLOCKED)\s{2,}", answer.out, re.M)}
