"""Writes repo.json, the file Dalamud reads when someone adds this repository.

Written by Claude, Anthropic's AI model. See README.md.

It joins the repo.json files of all plugins listed in plugins.txt. Each plugin's own
repository keeps its version, download links and testing version up to date there.
The download count is always counted here, so every plugin has one, also new ones.
Needs the `gh` command.
"""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def count_downloads(repo, plugin):
    """Every install and every update downloads the zip once. GitHub counts that per release."""
    zip_name = plugin["DownloadLinkInstall"].rsplit("/", 1)[-1]
    counts = subprocess.check_output(
        ["gh", "api", "--paginate", f"repos/{repo}/releases?per_page=100",
         "--jq", ".[].assets[] | [.name, .download_count] | @tsv"],
        text=True, encoding="utf-8",
    )
    assets = (line.split("\t") for line in counts.splitlines())
    return sum(int(count) for name, count in assets if name == zip_name)


plugins = []
for repo in (ROOT / "plugins.txt").read_text(encoding="utf-8").split():
    # Asks GitHub's API, because raw.githubusercontent.com can be some minutes behind.
    text = subprocess.check_output(
        ["gh", "api", f"repos/{repo}/contents/repo.json",
         "-H", "Accept: application/vnd.github.raw"],
        text=True, encoding="utf-8",
    )
    for plugin in json.loads(text):
        plugin["DownloadCount"] = count_downloads(repo, plugin)
        plugins.append(plugin)

(ROOT / "repo.json").write_text(
    json.dumps(plugins, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)

for plugin in plugins:
    print(plugin["Name"], plugin["AssemblyVersion"], "testing:", plugin.get("TestingAssemblyVersion", "none"),
          "downloads:", plugin["DownloadCount"])
