#!/usr/bin/env bash
# Publishes one release on GitHub with the GitHub CLI (gh): the files built in dist/, with the title and notes
# release_notes.py gave. Used by .github/workflows/release.yml, once per release tag GitHub is missing:
#   scripts/publish_github_release.sh <tag> <title> <notes file> <latest: true|false>
# GH_TOKEN must be set (the job's token, allowed to write releases). Gitea's releases are published by
# publish_gitea_release.py instead: Gitea's runners have no gh, so that one talks to Gitea's API.
set -euo pipefail
cd "$(dirname "$0")/.."

tag="$1" title="$2" notes="$3" latest="$4"
# Refuse anything that isn't a release tag before it reaches gh (versions.py has the format).
python3 -c 'import sys; sys.path.insert(0, "scripts"); import versions; versions.version_of(sys.argv[1])' "$tag"

# A draft on this tag is what GitHub leaves when a tag goes missing from Gitea for a while: replace it.
if [[ "$(gh release view "$tag" --json isDraft --jq .isDraft 2>/dev/null || true)" == "true" ]]; then
  gh release delete "$tag" --yes
fi
# "Latest" only for the newest version, so publishing an older one after a newer one doesn't make it what
# .../releases/latest/download/ hands out. --verify-tag: publish on the tag Gitea sent, and never create one.
gh release create "$tag" dist/* --verify-tag --title "$title" --notes-file "$notes" --latest="$latest"
