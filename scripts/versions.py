"""Release versions: what a version tag looks like, and how versions sort. Shared by the release scripts.

Versions are dates, YYYY.M.D (no leading zeros, the way Home Assistant numbers its own releases), and a second or
later release on the same day adds a fourth number from 2: 2026.11.29, 2026.11.29.2, 2026.11.29.3. Tags are the
version with a "v" (or "V") in front. Nothing else is a release: no suffixes, no pre-releases.

Why not 2026.11.29-R2: Home Assistant and the Marketplace compare versions with AwesomeVersion, which reads "-R2" as
a pre-release, below 2026.11.29, so a same-day release would never be offered as an update.
"""

import re

# The whole tag must match: a year, a month 1-12 and a day 1-31 without leading zeros, then optionally a same-day
# release number from 2. Checked before a tag reaches an output, a file name or an API.
VERSION_TAG = re.compile(r"[vV][0-9]{4}\.(1[0-2]|[1-9])\.(3[01]|[12][0-9]|[1-9])(\.([2-9]|[1-9][0-9]+))?")


def is_version_tag(tag: str) -> bool:
    """True when the whole tag is a release tag, e.g. v2026.11.29 or V2026.11.29.2."""
    return VERSION_TAG.fullmatch(tag) is not None


def version_of(tag: str) -> str:
    """The version a release tag names: v2026.11.29 -> 2026.11.29. Raises ValueError for anything else."""
    if not is_version_tag(tag):
        raise ValueError(f"{tag!r} isn't a release tag (v<year>.<month>.<day>, optionally .<number> from 2)")
    return tag[1:]


def version_key(version: str) -> tuple[int, ...]:
    """Sort key: the parts as numbers, so 2026.11.29 < 2026.11.29.2 < 2026.11.29.10 < 2026.11.30 < 2026.12.1.

    Comparing the strings would put 2026.11.29.10 before 2026.11.29.2, and 2026.12.1 before 2026.2.1.
    """
    return tuple(int(part) for part in version.lstrip("vV").split("."))
