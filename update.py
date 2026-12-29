"""Writes repo.json, the file Dalamud reads when someone adds this repository.

AI declaration: Copilot. Claude (Anthropic) writes, FrUct1s plans, reviews and tests. See README.md.

For every plugin in plugins.txt, it combines <Name>/<Name>.json (name, description, icon and
so on) from the plugin's own repository with the GitHub releases there: the newest release for
everyone, and the newest pre-release for people who chose testing versions in the installer.
Needs the `gh` command.
"""

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ZIP = "latest.zip"


def github(path, *options):
    return subprocess.check_output(["gh", "api", f"repos/{path}", *options], text=True, encoding="utf-8")


def file(repo, path, ref):
    return github(f"{repo}/contents/{path}?ref={ref}", "-H", "Accept: application/vnd.github.raw")


def version(release):
    return tuple(int(n) for n in release["tag_name"].removeprefix("v").split("."))


def link(release):
    return next(a["browser_download_url"] for a in release["assets"] if a["name"] == ZIP)


def api_level(repo, name, release):
    """The Dalamud API level is the major version of the SDK that the project is built with."""
    project = file(repo, f"{name}/{name}.csproj", release["tag_name"])
    return int(re.search(r"Dalamud\.NET\.Sdk/(\d+)", project).group(1))


def entry(repo):
    name = repo.split("/")[1]
    releases = [
        r for r in json.loads(github(f"{repo}/releases?per_page=100"))
        if not r["draft"] and any(a["name"] == ZIP for a in r["assets"])
    ]
    stable = max((r for r in releases if not r["prerelease"]), key=version, default=None)
    if stable is None:
        raise SystemExit(f"{repo} has no release with a {ZIP} yet, so it can't be listed.")

    # A pre-release is only a testing version as long as it is newer than the release.
    testing = max(releases, key=version)
    if not testing["prerelease"]:
        testing = None

    published = datetime.fromisoformat(stable["published_at"].replace("Z", "+00:00"))
    plugin = json.loads(file(repo, f"{name}/{name}.json", "main")) | {
        "AssemblyVersion": stable["tag_name"].removeprefix("v"),
        "DalamudApiLevel": api_level(repo, name, stable),
        "Changelog": stable["body"] or "",
        # Every install and every update downloads the zip once. GitHub counts that for us.
        "DownloadCount": sum(
            a["download_count"] for r in releases for a in r["assets"] if a["name"] == ZIP
        ),
        "LastUpdate": int(published.timestamp()),
        "DownloadLinkInstall": link(stable),
        "DownloadLinkUpdate": link(stable),
        "DownloadLinkTesting": link(testing or stable),
        "IsHide": False,
        "IsTestingExclusive": False,
    }
    if testing:
        plugin |= {
            "TestingAssemblyVersion": testing["tag_name"].removeprefix("v"),
            "TestingDalamudApiLevel": api_level(repo, name, testing),
            "TestingChangelog": testing["body"] or "",
        }
    return plugin


plugins = [entry(repo) for repo in (ROOT / "plugins.txt").read_text(encoding="utf-8").split()]

(ROOT / "repo.json").write_text(
    json.dumps(plugins, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)

for plugin in plugins:
    print(plugin["Name"], plugin["AssemblyVersion"], "testing:", plugin.get("TestingAssemblyVersion", "none"),
          "downloads:", plugin["DownloadCount"])
