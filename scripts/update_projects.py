#!/usr/bin/env python3
"""Refresh the profile README's project cards from public GitHub repositories."""

from datetime import datetime, timezone
from html import escape
import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
START_MARKER = "<!-- PROJECTS:START -->"
END_MARKER = "<!-- PROJECTS:END -->"
API_URL = "https://api.github.com"
PAGE_SIZE = 100


def fetch_repositories(owner: str, token: str) -> list[dict]:
    """Fetch every public repository owned by the profile account."""
    repositories = []
    page = 1
    while True:
        url = (
            f"{API_URL}/users/{quote(owner, safe='')}/repos"
            f"?type=owner&sort=updated&per_page={PAGE_SIZE}&page={page}"
        )
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "profile-projects-updater",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"

        request = Request(url, headers=headers)
        try:
            with urlopen(request, timeout=30) as response:
                data = json.load(response)
        except (HTTPError, URLError) as error:
            raise RuntimeError(f"GitHub API request failed: {error}") from error

        if not isinstance(data, list):
            raise RuntimeError("GitHub API returned an unexpected repository response.")
        if not data:
            break
        repositories.extend(data)
        if len(data) < PAGE_SIZE:
            break
        page += 1

    return repositories


def render_projects(repositories: list[dict], owner: str, profile_repo: str) -> str:
    """Render repositories as escaped two-column HTML project cards."""
    cards = []
    for repository in repositories:
        if repository.get("private"):
            continue
        full_name = repository.get("full_name")
        name = repository.get("name")
        updated_at = repository.get("updated_at")
        if not isinstance(full_name, str) or not isinstance(name, str):
            raise RuntimeError("GitHub API returned a repository without a valid name.")
        if full_name.casefold() == profile_repo.casefold():
            continue
        if full_name.casefold().split("/", 1)[0] != owner.casefold():
            raise RuntimeError(f"Unexpected repository owner in API response: {full_name}")

        url = f"https://github.com/{quote(owner, safe='')}/{quote(name, safe='')}"
        description = repository.get("description") or "No description provided."
        language = repository.get("language") or "Not specified"
        topics = repository.get("topics") or []
        if not isinstance(topics, list) or not all(isinstance(topic, str) for topic in topics):
            raise RuntimeError(f"GitHub API returned invalid topics for {full_name}.")
        if not isinstance(updated_at, str):
            raise RuntimeError(f"GitHub API returned no update date for {full_name}.")
        try:
            updated_date = datetime.fromisoformat(
                updated_at.replace("Z", "+00:00")
            ).astimezone(timezone.utc).strftime("%b %d, %Y")
        except ValueError as error:
            raise RuntimeError(f"GitHub API returned an invalid update date for {full_name}.") from error

        topic_text = " · ".join(escape(topic) for topic in topics) or "Not specified"
        cards.append(
            "\n".join(
                [
                    '<td width="50%" valign="top">',
                    "",
                    f'<h3><a href="{escape(url, quote=True)}">{escape(name)}</a></h3>',
                    "",
                    f"<p>{escape(description)}</p>",
                    "",
                    f"<p><strong>Language:</strong> {escape(language)}<br>",
                    f"<strong>Topics:</strong> {topic_text}<br>",
                    f"<strong>Last updated:</strong> {updated_date}</p>",
                    "",
                    f'<p><a href="{escape(url, quote=True)}">Source Code ↗</a></p>',
                    "",
                    "</td>",
                ]
            )
        )

    if not cards:
        return "<p>No public project repositories found.</p>"

    rows = []
    for index in range(0, len(cards), 2):
        row_cards = cards[index : index + 2]
        if len(row_cards) == 1:
            row_cards.append('<td width="50%" valign="top"></td>')
        rows.append("<tr>\n" + "\n".join(row_cards) + "\n</tr>")
    return "<table>\n" + "\n\n".join(rows) + "\n</table>"


def update_readme(markup: str) -> bool:
    """Replace only the content between the project section markers."""
    readme = README.read_text(encoding="utf-8")
    if readme.count(START_MARKER) != 1 or readme.count(END_MARKER) != 1:
        raise RuntimeError("README must contain exactly one project start and end marker.")

    start = readme.index(START_MARKER) + len(START_MARKER)
    end = readme.index(END_MARKER)
    if start >= end:
        raise RuntimeError("README project markers are out of order.")
    updated = readme[:start] + "\n" + markup + "\n" + readme[end:]
    if updated == readme:
        return False
    README.write_text(updated, encoding="utf-8")
    return True


def main() -> int:
    repository = os.environ.get("GITHUB_REPOSITORY")
    if not repository or "/" not in repository:
        raise RuntimeError("GITHUB_REPOSITORY must be set to OWNER/REPOSITORY.")
    owner, profile_repo = repository.split("/", 1)
    token = os.environ.get("GITHUB_TOKEN", "")
    repositories = fetch_repositories(owner, token)
    markup = render_projects(repositories, owner, f"{owner}/{profile_repo}")
    changed = update_readme(markup)
    print("Updated README project cards." if changed else "README project cards are already current.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as error:
        print(error, file=sys.stderr)
        sys.exit(1)
