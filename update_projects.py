import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

username = os.environ.get("GITHUB_USERNAME", "").strip()
token = os.environ.get("GITHUB_TOKEN", "").strip()
readme = Path("README.md")
start_marker = "<!-- AUTO-PROJECTS:START -->"
end_marker = "<!-- AUTO-PROJECTS:END -->"

if not username or not readme.exists():
    sys.exit("Missing GITHUB_USERNAME or README.md.")

def get_json(url):
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "github-profile-auto-projects",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)

repos = []
for page in range(1, 11):
    query = urllib.parse.urlencode({
        "type": "owner", "sort": "created", "direction": "desc",
        "per_page": 100, "page": page,
    })
    batch = get_json(
        f"https://api.github.com/users/{urllib.parse.quote(username)}/repos?{query}"
    )
    repos.extend(batch)
    if len(batch) < 100:
        break

repos = [
    r for r in repos
    if not r.get("private") and not r.get("fork")
    and r.get("name", "").lower() != username.lower()
]
repos.sort(key=lambda r: r.get("created_at", ""), reverse=True)

def clean(s):
    return re.sub(r"\s+", " ", (s or "").replace("|", r"\|").strip())

lines = [
    "## 🚀 Projects", "",
    f"<sub>Automatically synced from "
    f"[{username}'s GitHub](https://github.com/{username}). "
    f"Last checked: {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}.</sub>", ""
]
for r in repos:
    name = clean(r.get("name")) or "Repository"
    desc = clean(r.get("description")) or "Source code and project files."
    url = r.get("html_url", f"https://github.com/{username}/{r.get('name', '')}")
    lang = clean(r.get("language")) or "Language not specified"
    topics = [clean(t) for t in r.get("topics", [])[:5]]
    tags = f"`{lang}`"
    if topics:
        tags += " · " + " · ".join(f"`{t}`" for t in topics)
    if r.get("archived"):
        tags += " · `Archived`"
    lines += [f"### [{name}]({url})", "", desc, "", tags, ""]

if not repos:
    lines += ["_No public repositories found yet._", ""]

generated = "\n".join(lines).rstrip()
content = readme.read_text(encoding="utf-8")
if content.count(start_marker) != 1 or content.count(end_marker) != 1:
    sys.exit(
        "Add exactly one pair of AUTO-PROJECTS markers around the Projects section."
    )
a = content.index(start_marker) + len(start_marker)
b = content.index(end_marker)
if b < a:
    sys.exit("Projects markers are in the wrong order.")
updated = content[:a] + "\n\n" + generated + "\n\n" + content[b:]
if updated != content:
    readme.write_text(updated, encoding="utf-8")
    print(f"Updated Projects section with {len(repos)} public repositories.")
else:
    print("Projects section already up to date.")
