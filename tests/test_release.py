"""The release side of the repository: the scripts in scripts/, the workflows, and the facts several files must agree on.

- versions.py: what a release tag is, and how versions sort (as numbers, part by part).
- release_notes.py: the tag must name manifest.json's version and have a CHANGELOG section; the notes it writes.
- build_package.py and check_package.py: the zip is repeatable and installs as custom_components/crafty_controller/.
- publish_gitea_release.py against a fake Gitea server.
- plan_github_releases.py: which releases GitHub still needs.
- Every workflow turns telemetry off and runs bash; the minimum Home Assistant version is the same everywhere.

These run in both release workflows, so a mistake here would stop or spoil a release.
"""

from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import zipfile

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_package  # noqa: E402  (scripts/ is put on the path just above)
import check_package  # noqa: E402
import plan_github_releases  # noqa: E402
import release_notes  # noqa: E402
import versions  # noqa: E402

DOMAIN = "crafty_controller"
REPO = "soullink9/HA-Marketplace-Crafty-Controller"
ZIP = f"{DOMAIN}.zip"
VERSION = json.loads((ROOT / "custom_components" / DOMAIN / "manifest.json").read_text())["version"]
WORKFLOWS = sorted([*ROOT.glob(".github/workflows/*.yml"), *ROOT.glob(".gitea/workflows/*.yml")])


# --- versions.py ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "tag", ["v2026.11.29", "V2026.11.29", "v2026.1.5", "v2026.11.29.2", "v2026.11.29.10", "v2026.12.31"]
)
def test_release_tags(tag: str) -> None:
    """Date versions, with an optional same-day number from 2, are release tags."""
    assert versions.is_version_tag(tag)


@pytest.mark.parametrize(
    "tag",
    [
        "v2026.01.05",  # leading zeros: PEP 440 would turn it into 2026.1.5, which no longer matches the tag
        "v2026.11.29-R2",  # AwesomeVersion sorts this below 2026.11.29
        "v2026.11.29.1",  # the first release of the day has no fourth number
        "v2026.13.1",
        "v2026.11.32",
        "v1.4.3",
        "2026.11.29",
        "v2026.11.29\n",
        "v2026.11.29; rm -rf /",
        "latest",
    ],
)
def test_not_release_tags(tag: str) -> None:
    """Anything else is refused before it reaches an output, a file name or an API."""
    assert not versions.is_version_tag(tag)
    with pytest.raises(ValueError):
        versions.version_of(tag)


def test_versions_sort_as_numbers() -> None:
    """2026.11.29 < .2 < .10 < 2026.11.30 < 2026.12.1, which string order gets wrong."""
    ordered = ["2026.2.1", "2026.11.29", "2026.11.29.2", "2026.11.29.10", "2026.11.30", "2026.12.1"]
    shuffled = [ordered[index] for index in (3, 0, 5, 2, 4, 1)]
    assert sorted(shuffled, key=versions.version_key) == ordered


def test_manifest_version_is_a_date() -> None:
    """manifest.json's version is a release version, and the CHANGELOG has a section for it."""
    assert versions.is_version_tag(f"v{VERSION}")
    assert release_notes.changelog_section(VERSION)


# --- release_notes.py ----------------------------------------------------------------------------------------------
def notes_script(tag: str, tmp_path: Path, root: Path = ROOT) -> tuple[int, str, str, str]:
    """Run release_notes.py (from `root`, a copy of the repository when a test changes files) for a tag."""
    notes = tmp_path / "notes.md"
    result = subprocess.run(
        [sys.executable, str(root / "scripts" / "release_notes.py"), tag, REPO, str(notes)],
        capture_output=True,
        text=True,
    )
    text = notes.read_text() if result.returncode == 0 else ""
    return result.returncode, result.stdout, result.stderr, text


@pytest.fixture
def repository_copy(tmp_path: Path) -> Path:
    """The files release_notes.py reads, copied somewhere a test can change them."""
    copy = tmp_path / "copy"
    for path in [
        "scripts/release_notes.py",
        "scripts/versions.py",
        "CHANGELOG.md",
        f"custom_components/{DOMAIN}/manifest.json",
    ]:
        (copy / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, copy / path)
    return copy


def test_notes(tmp_path: Path) -> None:
    """The project's own version: notes with install steps (the zip's address) and the changelog, and the title."""
    code, out, err, notes = notes_script(f"v{VERSION}", tmp_path)
    assert code == 0, err
    assert out.strip() == f"title=V{VERSION}"
    assert f"https://github.com/{REPO}/releases/download/v{VERSION}/{ZIP}" in notes
    assert "Marketplace" in notes
    assert "## What's in it" in notes
    assert not re.search(r"\]\((?!https?:|#)", notes), "every link in the notes is absolute"
    assert notes_script(f"V{VERSION}", tmp_path)[0] == 0


@pytest.mark.parametrize(
    ("tag", "message"), [("v2026.1.1", "isn't the integration's version"), ("v1.4.3", "isn't a release tag")]
)
def test_notes_refuse(tmp_path: Path, tag: str, message: str) -> None:
    """Another version, or a tag that isn't a release tag, is refused."""
    code, _, err, _ = notes_script(tag, tmp_path)
    assert code != 0
    assert message in err


def test_notes_need_a_changelog_section(tmp_path: Path, repository_copy: Path) -> None:
    """A version with no "## <version>" section is refused, and 2026.11.29.2's section doesn't count for 2026.11.29."""
    changelog = repository_copy / "CHANGELOG.md"
    changelog.write_text(changelog.read_text().replace(f"## {VERSION}\n", f"## {VERSION}.2\n", 1))
    code, _, err, _ = notes_script(f"v{VERSION}", tmp_path, repository_copy)
    assert code != 0
    assert "no '## " in err


# --- build_package.py and check_package.py -------------------------------------------------------------------------
@pytest.fixture(scope="module")
def built() -> dict[str, bytes]:
    """Build the real zip once; its files as {name: bytes}, to make broken copies of."""
    path = build_package.build()
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def make_zip(tmp_path: Path, files: dict) -> Path:
    """A zip with the given {name: content}."""
    path = tmp_path / "test.zip"
    with zipfile.ZipFile(path, "w") as archive:
        for member, data in files.items():
            archive.writestr(member, data)
    return path


def test_package(built: dict[str, bytes]) -> None:
    """The real build passes the install check, is the same byte for byte every time, and has no caches."""
    path = ROOT / "dist" / ZIP
    first = path.read_bytes()
    assert check_package.problems_in(path) == []
    assert build_package.build().read_bytes() == first
    assert all(name.startswith(f"{DOMAIN}/") for name in built)
    assert not any("__pycache__" in name for name in built)
    assert {f"{DOMAIN}/LICENSE", f"{DOMAIN}/brand/icon.png", f"{DOMAIN}/brand/icon@2x.png"} <= set(built)


def broken(built: dict[str, bytes], case: str) -> dict:
    """A copy of the real build, broken one way."""
    files = dict(built)
    manifest = json.loads(built[f"{DOMAIN}/manifest.json"])
    if case == "flat":
        return {name.split("/", 1)[1]: data for name, data in built.items()}
    if case == "old_version":
        files[f"{DOMAIN}/manifest.json"] = json.dumps({**manifest, "version": "2020.1.1"})
    elif case == "other_domain":
        files[f"{DOMAIN}/manifest.json"] = json.dumps({**manifest, "domain": "something_else"})
    elif case == "cache":
        files[f"{DOMAIN}/__pycache__/const.cpython-314.pyc"] = b"\0"
    elif case == "no_icon":
        del files[f"{DOMAIN}/brand/icon@2x.png"]
    elif case == "small_icon":
        files[f"{DOMAIN}/brand/icon@2x.png"] = built[f"{DOMAIN}/brand/icon.png"]
    elif case == "icon_not_png":
        files[f"{DOMAIN}/brand/icon.png"] = b"<svg/>"
    elif case == "climbs_out":
        files[f"{DOMAIN}/../evil.py"] = b""
    return files


@pytest.mark.parametrize(
    "case", ["flat", "old_version", "other_domain", "cache", "no_icon", "small_icon", "icon_not_png", "climbs_out"]
)
def test_package_refuses(tmp_path: Path, built: dict[str, bytes], case: str) -> None:
    """Every kind of broken zip is refused."""
    assert check_package.problems_in(make_zip(tmp_path, broken(built, case))) != []


def test_package_refuses_a_web_page(tmp_path: Path) -> None:
    """A web page saved as .zip is refused."""
    page = tmp_path / "page.zip"
    page.write_text("<html>release page</html>")
    assert check_package.problems_in(page) != []


# --- publish_gitea_release.py against a fake Gitea -----------------------------------------------------------------
class FakeGitea(BaseHTTPRequestHandler):
    """Just enough of Gitea's release API: releases by tag, create, edit, delete and upload attachments."""

    releases: dict = {}
    calls: list = []
    uploads: dict = {}  # asset id -> (bytes, sent as "attachment", content type)
    next_id = 1

    def log_message(self, *args) -> None:
        """Keep the test's output to its results."""

    def reply(self, code: int, body=None) -> None:
        """Send a JSON reply."""
        data = json.dumps(body).encode() if body is not None else b""
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def handle_any(self) -> None:
        """Every method: check the token, then act like Gitea's release endpoints."""
        base = "/api/v1/repos/owner/repo"
        path = self.path.split("?")[0]
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        FakeGitea.calls.append((self.command, self.path, self.headers.get("Authorization")))
        if self.headers.get("Authorization") != "token secret":
            return self.reply(401, {"message": "token is required"})
        if not path.startswith(base):
            return self.reply(404, {"message": "not found"})
        path = path[len(base) :]
        if self.command == "GET" and path.startswith("/releases/tags/"):
            tag = path.rsplit("/", 1)[1]
            found = [release for release in FakeGitea.releases.values() if release["tag_name"] == tag]
            return self.reply(200, found[0]) if found else self.reply(404, {"message": "release not found"})
        if self.command == "POST" and path == "/releases":
            release = {**json.loads(body), "id": FakeGitea.next_id, "assets": []}
            FakeGitea.releases[release["id"]] = release
            FakeGitea.next_id += 1
            return self.reply(201, release)
        match = re.fullmatch(r"/releases/(\d+)(/assets(?:/(\d+))?)?", path)
        if not match or int(match[1]) not in FakeGitea.releases:
            return self.reply(404, {"message": "not found"})
        release = FakeGitea.releases[int(match[1])]
        if self.command == "PATCH" and not match[2]:
            release.update(json.loads(body))
            return self.reply(200, release)
        if self.command == "DELETE" and match[3]:
            release["assets"] = [asset for asset in release["assets"] if asset["id"] != int(match[3])]
            return self.reply(204)
        if self.command == "POST" and match[2] and not match[3]:
            boundary = self.headers["Content-Type"].split("boundary=")[1].encode()
            part = body.split(b"--" + boundary)[1]
            head, content = part.split(b"\r\n\r\n", 1)
            asset = {"id": FakeGitea.next_id, "name": self.path.split("name=")[1]}
            content_type = re.search(rb"Content-Type: ([^\r]+)", head)[1].decode()
            FakeGitea.uploads[asset["id"]] = (content[:-2], b'name="attachment"' in head, content_type)
            FakeGitea.next_id += 1
            release["assets"].append(asset)
            return self.reply(201, asset)
        return self.reply(405, {"message": "method not allowed"})

    do_GET = do_POST = do_PATCH = do_DELETE = handle_any


@pytest.fixture
def gitea(socket_enabled) -> Iterator[str]:
    """A fake Gitea on 127.0.0.1 (the one place the tests open a socket); its address."""
    FakeGitea.releases, FakeGitea.calls, FakeGitea.uploads = {}, [], {}
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeGitea)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def test_publish(tmp_path: Path, built: dict[str, bytes], gitea: str) -> None:
    """Create, update, refuse: the Gitea side of a release."""
    zip_path = ROOT / "dist" / ZIP
    notes = tmp_path / "notes.md"
    notes.write_text("Release notes")
    env = {**os.environ, "GITHUB_SERVER_URL": gitea, "GITHUB_REPOSITORY": "owner/repo", "RELEASE_TOKEN": "secret"}

    def publish(title, extra_env=None, upload=(zip_path,), tag="v2026.11.29"):
        command = [sys.executable, str(ROOT / "scripts" / "publish_gitea_release.py"), tag, "abc123", title, str(notes)]
        command += [str(path) for path in upload]
        return subprocess.run(command, env={**env, **(extra_env or {})}, capture_output=True, text=True)

    result = publish("V2026.11.29")
    assert result.returncode == 0, result.stderr
    release = next(iter(FakeGitea.releases.values()))
    assert (release["tag_name"], release["target_commitish"], release["name"]) == (
        "v2026.11.29",
        "abc123",
        "V2026.11.29",
    )
    assert (release["body"], release["prerelease"], release["draft"]) == ("Release notes", False, False)
    uploaded = {asset["name"]: FakeGitea.uploads[asset["id"]] for asset in release["assets"]}
    assert uploaded == {ZIP: (zip_path.read_bytes(), True, "application/zip")}
    assert all(auth == "token secret" for _, _, auth in FakeGitea.calls)

    # Run again for the same tag: the release is updated and its file replaced, not doubled.
    assert publish("V2026.11.29 again").returncode == 0
    assert len(FakeGitea.releases) == 1
    assert release["name"] == "V2026.11.29 again"
    assert [asset["name"] for asset in release["assets"]] == [ZIP]

    # The public address can't be reached from the runner: GITEA_INTERNAL_URL is used instead.
    result = publish(
        "V2026.11.29 inside", {"GITHUB_SERVER_URL": "https://gitea.example.invalid", "GITEA_INTERNAL_URL": gitea}
    )
    assert result.returncode == 0 and release["name"] == "V2026.11.29 inside"

    result = publish("V2026.11.29", {"RELEASE_TOKEN": "wrong"})
    assert result.returncode != 0 and "401" in result.stderr
    result = publish("V2026.11.29", {"RELEASE_TOKEN": ""})
    assert result.returncode != 0 and "RELEASE_TOKEN" in result.stderr
    calls = len(FakeGitea.calls)
    result = publish("V2026.11.29", upload=())
    assert result.returncode != 0 and "Nothing to upload" in result.stderr
    result = publish("V1.4.3", tag="v1.4.3")
    assert result.returncode != 0 and "isn't a release tag" in result.stderr
    assert len(FakeGitea.calls) == calls, "refused before Gitea was asked anything"


# --- plan_github_releases.py ---------------------------------------------------------------------------------------
def test_plan() -> None:
    """Missing and draft releases are planned oldest first (by number); "Latest" goes only to the newest version."""
    plan = plan_github_releases.plan
    tags = ["v1.4.3", "v2026.11.29", "v2026.11.29.10", "v2026.11.29.2", "v2026.12.1", "latest", "v2026.11.29-R2"]
    releases = [{"tagName": "v1.4.3", "isDraft": False}, {"tagName": "v2026.11.29", "isDraft": True}]
    planned, skipped = plan(tags, releases)
    assert [entry["tag"] for entry in planned] == ["v2026.11.29", "v2026.11.29.2", "v2026.11.29.10", "v2026.12.1"]
    assert skipped == []
    assert [entry["tag"] for entry in planned if entry["latest"]] == ["v2026.12.1"]
    assert plan(["v2026.11.29"], [{"tagName": "v2026.11.29", "isDraft": False}]) == ([], [])
    planned, _ = plan(["v2026.11.28", "v2026.11.29"], [{"tagName": "v2026.11.29", "isDraft": False}])
    assert planned == [{"tag": "v2026.11.28", "latest": False}], "an older version published late isn't Latest"
    planned, skipped = plan(["v2026.11.1", "v2026.11.2"], [], buildable=lambda tag: tag != "v2026.11.1")
    assert (skipped, [entry["tag"] for entry in planned]) == (["v2026.11.1"], ["v2026.11.2"])


def test_plan_script(tmp_path: Path) -> None:
    """The script itself, in a real repository: an old tag from before scripts/, then two releases, one published."""
    git = ["git", "-C", str(tmp_path), "-c", "user.name=Test", "-c", "user.email=test@example.invalid"]
    git += ["-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false"]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "old"], check=True)
    subprocess.run([*git, "tag", "v2026.11.1"], check=True)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "release_notes.py").write_text("")
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "scripts"], check=True)
    subprocess.run([*git, "tag", "v2026.11.2"], check=True)
    subprocess.run([*git, "tag", "v2026.11.3"], check=True)
    (tmp_path / "releases.json").write_text(json.dumps([{"tagName": "v2026.11.2", "isDraft": False}]))
    outputs = tmp_path / "outputs.txt"
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "plan_github_releases.py"), "releases.json", str(outputs)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert outputs.read_text() == 'releases=[{"tag": "v2026.11.3", "latest": true}]\n'
    assert "::warning::v2026.11.1" in result.stdout


# --- the workflows and the shared scripts --------------------------------------------------------------------------
def test_no_telemetry() -> None:
    """Every workflow's top-level env starts by turning telemetry off: gh's own switch, and DO_NOT_TRACK."""
    assert len(WORKFLOWS) == 5, [path.name for path in WORKFLOWS]  # update the count when adding a workflow
    for path in WORKFLOWS:
        env = yaml.safe_load(path.read_text()).get("env") or {}
        assert list(env.items())[:2] == [("GH_TELEMETRY", "false"), ("DO_NOT_TRACK", "1")], path.name


def test_workflows_run_bash() -> None:
    """Every workflow runs its steps with bash (Gitea's runner would use sh), and every script starts strict."""
    for path in WORKFLOWS:
        assert yaml.safe_load(path.read_text()).get("defaults") == {"run": {"shell": "bash"}}, path.name
    for script in (ROOT / "scripts").glob("*.sh"):
        lines = script.read_text().splitlines()
        assert lines[0] == "#!/usr/bin/env bash", script.name
        assert "set -euo pipefail" in lines, script.name
        assert os.access(script, os.X_OK), f"{script.name} isn't executable"


def test_gitea_uses_no_actions() -> None:
    """Gitea's workflows download nothing from GitHub, so they keep working when GitHub is down."""
    for path in ROOT.glob(".gitea/workflows/*.yml"):
        assert not re.search(r"^\s*(-\s*)?uses:", path.read_text(), re.M), path.name


def test_actions_pinned_by_commit() -> None:
    """Every GitHub action is pinned to a full commit SHA, and actions/checkout is never used on pull requests."""
    for path in ROOT.glob(".github/workflows/*.yml"):
        text = path.read_text()
        for ref in re.findall(r"uses:\s*\S+@(\S+)", text):
            assert re.fullmatch(r"[0-9a-f]{40}", ref), f"{path.name}: {ref}"
        triggers = yaml.safe_load(text).get(True) or yaml.safe_load(text).get("on")
        if "pull_request" in triggers:
            assert "uses: actions/checkout" not in text, path.name


def test_minimum_home_assistant_agrees() -> None:
    """hacs.json, the README and Installation "Needs" lines and CONTRIBUTING.md name the same minimum Home Assistant."""
    minimum = json.loads((ROOT / "hacs.json").read_text())["homeassistant"]
    assert re.fullmatch(r"\d{4}\.\d{1,2}\.\d+", minimum)
    shown = minimum.removesuffix(".0")  # 2026.12.0 is written 2026.12; a later patch release is written in full
    for page in ("README.md", "docs/Installation.md"):
        assert f"**Needs:** Home Assistant {shown} or newer" in (ROOT / page).read_text(), page
    contributing = (ROOT / "CONTRIBUTING.md").read_text()
    marketplace = contributing.split("### The Marketplace", 1)[1].split("\n#", 1)[0]
    assert f"`{minimum}`" in marketplace


def test_every_docs_page_is_linked() -> None:
    """Every page in docs/ is in the README's Documentation table."""
    readme = (ROOT / "README.md").read_text()
    for page in (ROOT / "docs").glob("*.md"):
        assert f"](docs/{page.name})" in readme, page.name


def test_public_links_point_at_github() -> None:
    """Docs and metadata link to the public copy on GitHub (soullink9's), not to a fork or another host's copy."""
    files = [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md"), ROOT / "custom_components" / DOMAIN / "manifest.json"]
    for path in files:
        for url in re.findall(r"https://github\.com/[^\s)>\]\"`]+", path.read_text()):
            assert url.startswith(("https://github.com/soullink9/", "https://github.com/mozilla/diversity")), url
