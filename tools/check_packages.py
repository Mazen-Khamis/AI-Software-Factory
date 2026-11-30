"""Check that this Python environment has the packages pyproject.toml names, with the development packages.

Development workflow, section 6. Finding of stage A: a devcontainer made before
a dependency was added kept its old packages, because the project is installed
when the container is created and not when it starts. Four tests of the command
line then failed with "No module named 'rich'" and nothing said why.

Run:    python tools/check_packages.py      exit code 1 and one line per problem, else "ok"

The devcontainer installs the project with `python -m pip install -e ".[dev]"`
at every start and then runs this check (tools/check_devcontainer.sh). CI builds
the same devcontainer. On the owner's machine the same command installs the
same packages; this check says whether it has to be run again.
"""
import sys
import tomllib
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "pyproject.toml"
INSTALL = 'python -m pip install -e ".[dev]"'


def named(pyproject: Path = PROJECT) -> tuple[str, list[str]]:
    """The name of the project and its requirements with those of the extra `dev`, as pyproject.toml writes them."""
    project = tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]
    return project["name"], list(project.get("dependencies", [])) + list(project.get("optional-dependencies", {}).get("dev", []))


def problems(pyproject: Path = PROJECT) -> list[str]:
    """What this environment lacks of the packages pyproject.toml names; empty if it has them all."""
    try:
        from packaging.requirements import Requirement
    except ImportError:
        return ["the package `packaging` is missing, so no version can be compared; it comes with pytest"]
    name, requirements = named(pyproject)
    found = []
    for text in requirements:
        requirement = Requirement(text)
        if requirement.marker is not None and not requirement.marker.evaluate():
            continue
        try:
            version = metadata.version(requirement.name)
        except metadata.PackageNotFoundError:
            found.append(f"{requirement.name} is not installed; pyproject.toml names {text}")
            continue
        if not requirement.specifier.contains(version, prereleases=True):
            found.append(f"{requirement.name} is {version}; pyproject.toml names {text}")

    def same(text: str) -> tuple[str, str]:
        requirement = Requirement(text)
        return requirement.name.lower().replace("_", "-"), str(requirement.specifier)

    # An editable installation keeps the requirements it was made with; pip does not see a later change of pyproject.toml.
    try:
        installed = {same(text) for text in metadata.requires(name) or []}
    except metadata.PackageNotFoundError:
        found.append(f"the project {name} is not installed in this environment")
    else:
        later = [text for text in requirements if same(text) not in installed]
        if later:
            found.append(f"the project {name} was installed before pyproject.toml named {', '.join(later)}")
    return found


def main() -> int:
    found = problems()
    if found:
        print("check_packages: this environment does not have the packages of pyproject.toml:", file=sys.stderr)
        for problem in found:
            print(f"  - {problem}", file=sys.stderr)
        print(f"  run: {INSTALL}", file=sys.stderr)
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
