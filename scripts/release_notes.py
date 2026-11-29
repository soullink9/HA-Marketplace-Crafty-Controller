"""Checks a release tag against the integration's version, and writes the release's notes.

Used by both release workflows (.gitea/workflows/release.yml and .github/workflows/release.yml):
    python3 scripts/release_notes.py <tag> <owner/repo on GitHub> <notes file>
(the tag is v<version>, whether the release was started from the Run workflow button or by pushing a tag).
The notes always point at the public copy on GitHub, also in a release made on Gitea.

1. The tag must be a release tag (scripts/versions.py) naming the version in manifest.json, the project's only
   version, and CHANGELOG.md must have a "## <version>" section for it. Anything else fails the release, so a zip is
   never published under the wrong version.
2. The notes are short install steps (the Marketplace, or the zip by hand, with the zip's own download address),
   then that version's section of CHANGELOG.md. Links in the changelog are relative to the repository; they're
   made absolute (at the tag) so they work on the release page.

Prints "title=V<version>" for the workflow's outputs ($GITHUB_OUTPUT).
Exits non-zero, with the reason, when the release must not go ahead.
"""

import json
from pathlib import Path
import re
import sys

from versions import version_of

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "crafty_controller"
NAME = "Crafty Controller"  # the name the Marketplace lists it under
ZIP = f"{DOMAIN}.zip"  # the same name in every release, so .../releases/latest/download/<ZIP> always works


def manifest_version() -> str:
    """The version in manifest.json: the only place the project carries one."""
    manifest = ROOT / "custom_components" / DOMAIN / "manifest.json"
    return json.loads(manifest.read_text())["version"]


def changelog_section(version: str) -> str | None:
    """CHANGELOG.md's section for `version` (the text under "## <version>"), or None.

    The heading has to name exactly this version: 2026.11.29 doesn't take 2026.11.29.2's section.
    """
    text = (ROOT / "CHANGELOG.md").read_text()
    heading = re.compile(rf"^## {re.escape(version)}[ \t]*$", re.M)
    start = heading.search(text)
    if not start:
        return None
    following = re.compile(r"^## ", re.M).search(text, start.end())
    end = following.start() if following else len(text)
    return text[start.end() : end].strip()


def absolute_links(text: str, repo: str, tag: str) -> str:
    """Relative links (README.md#install, docs/Installation.md...) as links to the repository at the tag."""

    def fix(match: re.Match) -> str:
        """One link, made absolute unless it already is (or points within the page)."""
        target = match[2]
        if re.match(r"^[a-z]+:", target) or target.startswith("#"):
            return match[0]
        path, _, anchor = target.partition("#")
        if path in ("", "README.md"):
            url = f"https://github.com/{repo}/tree/{tag}"
        else:
            url = f"https://github.com/{repo}/blob/{tag}/{path}"
        if anchor:
            url += "#" + anchor
        return f"[{match[1]}]({url})"

    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", fix, text)


def release_title(version: str) -> str:
    """The release's name on Gitea and GitHub: 2026.11.29 -> "V2026.11.29"."""
    return f"V{version}"


def install_steps(repo: str, tag: str) -> str:
    """How to install this release: the Marketplace first, the zip by hand as the alternative."""
    download = f"https://github.com/{repo}/releases/download/{tag}"
    return (
        "## Install\n\n"
        f"- **From the Marketplace:** **Settings → Marketplace**, search for **{NAME}** and install it. If it's "
        "already installed, the Marketplace offers this release as an update.\n"
        f"- **By hand:** download **{ZIP}** below ({download}/{ZIP}), unzip it into `/config/custom_components/` "
        f"(you get `/config/custom_components/{DOMAIN}/`), and restart Home Assistant.\n"
        "\n[Installation](docs/Installation.md) has the details, including the Home Assistant version it needs.\n\n"
    )


def main() -> None:
    """Check the tag, write the notes file, and give the workflow the release's title."""
    tag, repo, notes_file = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    try:
        version = version_of(tag)
    except ValueError as error:
        sys.exit(str(error))
    project = manifest_version()
    if version != project:
        sys.exit(
            f"{version} isn't the integration's version ({project}): release {project}, or change the version first"
        )
    section = changelog_section(project)
    if not section:
        sys.exit(f"CHANGELOG.md has no '## {project}' section: add one first")

    notes = install_steps(repo, tag) + "## What's in it\n\n" + section + "\n"
    notes_file.write_text(absolute_links(notes, repo, tag))
    print(f"title={release_title(project)}")


if __name__ == "__main__":
    main()
