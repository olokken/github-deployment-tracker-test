"""Update one app/environment path in the shared GitHub Pages site."""

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path


APPS = ("app-one", "app-two")
ENVIRONMENTS = ("test", "production")


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout


def prepare(site, app, environment, tag):
    if app not in APPS or environment not in ENVIRONMENTS:
        raise ValueError("Unknown app or environment")
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError("Expected a release tag such as v1.0.0")

    state_file = site / "deployments.json"
    state = json.loads(state_file.read_text()) if state_file.exists() else {"tested": {}}
    tested = state.setdefault("tested", {}).setdefault(app, [])
    if environment == "production" and tag not in tested:
        raise ValueError(f"Deploy {app} {tag} to test successfully before production")

    source = f"apps/{app}/"
    paths = git("ls-tree", "-r", "--name-only", "-z", tag, "--", source).decode().strip("\0").split("\0")
    if not paths or paths == [""]:
        raise ValueError(f"No files for {app} in {tag}")

    destination = site / app / environment
    if destination.exists():
        shutil.rmtree(destination)
    for path in paths:
        relative = Path(path.removeprefix(source))
        if not path.startswith(source) or relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"Unexpected path in release: {path}")
        output = destination / relative
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(git("show", f"{tag}:{path}"))

    if environment == "test" and tag not in tested:
        tested.append(tag)
    state_file.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")
    (site / ".nojekyll").touch()
    (site / "index.html").write_text(
        "<!doctype html><html lang=\"en\"><meta charset=\"utf-8\">"
        "<title>Demo apps</title><h1>Demo apps</h1><ul>"
        + "".join(
            f'<li><a href="{app}/{environment}/">{app} · {environment}</a></li>'
            for app in APPS
            for environment in ENVIRONMENTS
        )
        + "</ul>\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, required=True)
    parser.add_argument("--app", choices=APPS, required=True)
    parser.add_argument("--environment", choices=ENVIRONMENTS, required=True)
    parser.add_argument("--tag", required=True)
    arguments = parser.parse_args()
    prepare(arguments.site, arguments.app, arguments.environment, arguments.tag)
