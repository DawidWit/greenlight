#!/usr/bin/env python3
"""Collect review comments of a time window from configured repositories.

Reads GitHub only. Returns inline comments, review bodies and pull request
conversation comments written by people, the open pull requests of earlier
runs, and the locally remembered rejected proposals of each repository.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path


CONFIG_VERSION = 1
OUTPUT_VERSION = 1
CONFIG_DIRECTORY = "refine-rules"
SIBLING_CONFIG_DIRECTORIES = ("review-prs", "apply-pr-reviews")
CONFIG_FILENAME = "repositories.json"
DEFAULT_DAYS = 30
PR_FIELDS = "number,title,url,author"
REJECTED_DIRECTORY = "refine-rules"
REJECTED_FILENAME = "rejected.json"
RULES_BRANCH_MARKER = "rules-from-reviews"
OPEN_PR_FIELDS = "number,url,headRefName"
RULE_FINDING_KINDS = ("dead-reference", "contradiction", "duplicate", "unclear")


class CollectError(RuntimeError):
    """Base error for expected command-line failures."""


class ConfigurationError(CollectError):
    """Raised when repository configuration is missing or invalid."""


class ExternalCommandError(CollectError):
    """Raised when git or GitHub CLI fails."""


def run_command(command, *, cwd=None):
    """Run a command and return stdout, raising a concise actionable error."""
    try:
        completed = subprocess.run(
            command, cwd=cwd, check=False, capture_output=True, text=True
        )
    except FileNotFoundError as error:
        raise ExternalCommandError(
            f"Required command is not installed: {command[0]}"
        ) from error
    if completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip()
        raise ExternalCommandError(
            f"Command failed ({completed.returncode}): {' '.join(command)}"
            + (f"\n{detail}" if detail else "")
        )
    return completed.stdout


def run_json(command, *, runner=run_command, cwd=None):
    """Run a command that emits one JSON value."""
    output = runner(command, cwd=cwd)
    try:
        return json.loads(output)
    except json.JSONDecodeError as error:
        raise ExternalCommandError(
            f"Command returned invalid JSON: {' '.join(command)}"
        ) from error


def parse_github_remote(remote):
    """Return owner/name for supported github.com SSH and HTTPS remotes."""
    value = remote.strip()
    patterns = (
        r"^git@github\.com:(?P<repo>[^/]+/[^/]+?)(?:\.git)?$",
        r"^ssh://git@github\.com/(?P<repo>[^/]+/[^/]+?)(?:\.git)?$",
        r"^https://github\.com/(?P<repo>[^/]+/[^/]+?)(?:\.git)?/?$",
    )
    for pattern in patterns:
        match = re.match(pattern, value)
        if match:
            return match.group("repo")
    raise ConfigurationError(
        "The origin remote must point to github.com using SSH or HTTPS: "
        + (value or "<empty>")
    )


def sibling_config_path(skill_name, environ=None, platform=None):
    """Return the per-user config path of a greenlight skill."""
    env = os.environ if environ is None else environ
    current_platform = sys.platform if platform is None else platform
    if current_platform.startswith("win") and env.get("APPDATA"):
        base = Path(env["APPDATA"])
    elif env.get("XDG_CONFIG_HOME"):
        base = Path(env["XDG_CONFIG_HOME"])
    else:
        base = Path.home() / ".config"
    return base / skill_name / CONFIG_FILENAME


def default_config_path(environ=None, platform=None):
    """Return this skill's config path without writing anything."""
    return sibling_config_path(CONFIG_DIRECTORY, environ=environ, platform=platform)


def build_config(paths, *, runner=run_command):
    """Validate local repository paths and derive GitHub names from origin."""
    if not paths:
        raise ConfigurationError("Choose at least one local repository path.")
    repositories = []
    seen = set()
    for raw_path in paths:
        path = Path(raw_path).expanduser().resolve()
        if not path.is_dir():
            raise ConfigurationError(f"Repository directory does not exist: {path}")
        key = str(path)
        if key in seen:
            continue
        remote = runner(
            ["git", "-C", key, "config", "--get", "remote.origin.url"], cwd=None
        )
        repositories.append({"path": key, "repository": parse_github_remote(remote)})
        seen.add(key)
    return {"version": CONFIG_VERSION, "repositories": repositories}


def validate_config(config):
    """Validate config shape and return it unchanged."""
    if not isinstance(config, dict) or config.get("version") != CONFIG_VERSION:
        raise ConfigurationError(f"Configuration must use version {CONFIG_VERSION}.")
    repositories = config.get("repositories")
    if not isinstance(repositories, list) or not repositories:
        raise ConfigurationError("Configuration must contain at least one repository.")
    for entry in repositories:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("path"), str)
            or not entry["path"]
            or not isinstance(entry.get("repository"), str)
            or "/" not in entry["repository"]
        ):
            raise ConfigurationError(
                "Every repository needs non-empty path and repository fields."
            )
    return config


def _write_json_atomically(destination, value):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", dir=str(destination.parent), text=True
    )
    try:
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as handle:
            json.dump(value, handle, indent=2)
            handle.write("\n")
        os.chmod(temporary_name, 0o600)
        os.replace(temporary_name, destination)
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)


def save_config(path, config):
    """Atomically save a validated private configuration file."""
    validate_config(config)
    _write_json_atomically(path, config)


def load_config(path):
    """Load and validate repository configuration."""
    source = Path(path)
    if not source.is_file():
        raise ConfigurationError(
            f"Repository configuration not found: {source}. "
            "Run configure after the user chooses local repositories."
        )
    try:
        config = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ConfigurationError(
            f"Cannot read repository configuration: {source}"
        ) from error
    return validate_config(config)


def suggest_paths(environ=None, platform=None):
    """Return repository paths configured for other greenlight skills."""
    paths = []
    for skill in SIBLING_CONFIG_DIRECTORIES:
        try:
            config = load_config(
                sibling_config_path(skill, environ=environ, platform=platform)
            )
        except ConfigurationError:
            continue
        for entry in config["repositories"]:
            if entry["path"] not in paths:
                paths.append(entry["path"])
    return paths


def is_bot(user):
    """Tell whether a GitHub user is an automation account."""
    user = user or {}
    login = user.get("login") or ""
    return (
        user.get("type") == "Bot"
        or login.startswith("app/")
        or login.endswith("[bot]")
    )


def window_start(now, days):
    """Return the start of the time window."""
    return now - timedelta(days=days)


def _iso(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _flatten_pages(value, *, context):
    if not isinstance(value, list):
        raise ExternalCommandError(f"Unexpected paginated response: {context}.")
    if value and all(isinstance(page, list) for page in value):
        return [item for page in value for item in page]
    return value


def _paginated(endpoint, *, runner, context):
    command = ["gh", "api", "--paginate", "--slurp", endpoint]
    return _flatten_pages(run_json(command, runner=runner), context=context)


def list_inline_comments(repository, since, *, runner=run_command):
    """List inline review comments updated since the start of the window."""
    return _paginated(
        f"repos/{repository}/pulls/comments?since={_iso(since)}&per_page=100",
        runner=runner,
        context=f"{repository} inline comments",
    )


def list_conversation_comments(repository, since, *, runner=run_command):
    """List pull request conversation comments updated in the window."""
    comments = _paginated(
        f"repos/{repository}/issues/comments?since={_iso(since)}&per_page=100",
        runner=runner,
        context=f"{repository} conversation comments",
    )
    return [item for item in comments if "/pull/" in (item.get("html_url") or "")]


def list_updated_prs(repository, since, *, runner=run_command):
    """List pull requests of any state updated in the window."""
    command = [
        "gh",
        "pr",
        "list",
        "--repo",
        repository,
        "--state",
        "all",
        "--search",
        f"updated:>={since.strftime('%Y-%m-%d')}",
        "--limit",
        "1000",
        "--json",
        PR_FIELDS,
    ]
    result = run_json(command, runner=runner)
    if not isinstance(result, list):
        raise ExternalCommandError(f"Unexpected PR list response for {repository}.")
    return result


def fetch_reviews(repository, number, *, runner=run_command):
    """Fetch submitted reviews of one pull request."""
    return _paginated(
        f"repos/{repository}/pulls/{number}/reviews",
        runner=runner,
        context=f"{repository}#{number} reviews",
    )


def _number_from_url(url):
    match = re.search(r"/(?:pull|pulls|issues)/(\d+)", url or "")
    return int(match.group(1)) if match else None


def _comment(kind, item, number, pr_authors, created_at):
    return {
        "kind": kind,
        "pr": number,
        "pr_author": pr_authors.get(number),
        "author": (item.get("user") or {}).get("login"),
        "path": item.get("path"),
        "line": item.get("line") or item.get("original_line"),
        "body": item.get("body") or "",
        "url": item.get("html_url"),
        "created_at": created_at,
        "reply": item.get("in_reply_to_id") is not None,
    }


def collect_repository(entry, *, days=DEFAULT_DAYS, now=None, runner=run_command):
    """Collect people's review comments of the window for one repository."""
    repository = entry["repository"]
    start = window_start(now or datetime.now(timezone.utc), days)

    def in_window(value):
        return bool(value) and _parse_time(value) >= start

    inline = [
        item
        for item in list_inline_comments(repository, start, runner=runner)
        if not is_bot(item.get("user")) and in_window(item.get("created_at"))
    ]
    talk = [
        item
        for item in list_conversation_comments(repository, start, runner=runner)
        if not is_bot(item.get("user")) and in_window(item.get("created_at"))
    ]
    prs = list_updated_prs(repository, start, runner=runner)
    pr_authors = {pr["number"]: (pr.get("author") or {}).get("login") for pr in prs}

    comments = [
        _comment(
            "inline",
            item,
            _number_from_url(item.get("pull_request_url")),
            pr_authors,
            item["created_at"],
        )
        for item in inline
    ]
    comments += [
        _comment(
            "conversation",
            item,
            _number_from_url(item.get("html_url")),
            pr_authors,
            item["created_at"],
        )
        for item in talk
    ]
    for pr in prs:
        for item in fetch_reviews(repository, pr["number"], runner=runner):
            if (
                is_bot(item.get("user"))
                or not (item.get("body") or "").strip()
                or not in_window(item.get("submitted_at"))
            ):
                continue
            comments.append(
                _comment(
                    "review", item, pr["number"], pr_authors, item["submitted_at"]
                )
            )
    return {"path": entry["path"], "repository": repository, "comments": comments}


def rejected_path(repository_path):
    """Return the local, uncommitted file with rejected proposals."""
    common = run_command(
        ["git", "-C", str(repository_path), "rev-parse", "--git-common-dir"]
    ).strip()
    common_path = Path(common)
    if not common_path.is_absolute():
        common_path = Path(repository_path) / common_path
    return common_path / REJECTED_DIRECTORY / REJECTED_FILENAME


def _is_string_list(value):
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def load_rejected(repository_path):
    """Return the rejected comment URLs and rule keys of a repository."""
    path = rejected_path(repository_path)
    if not path.is_file():
        return {"comments": [], "rules": []}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ConfigurationError(f"{path} is not valid JSON: {error}") from error
    if (
        not isinstance(value, dict)
        or set(value) != {"comments", "rules"}
        or not all(_is_string_list(value[name]) for name in ("comments", "rules"))
    ):
        raise ConfigurationError(
            f"{path} must hold lists of strings under 'comments' and 'rules'"
        )
    return value


def remember_rejected(repository_path, *, comments=(), rules=()):
    """Add rejected comment URLs and rule keys, each once."""
    rejected = load_rejected(repository_path)
    for name, items in (("comments", comments), ("rules", rules)):
        for item in items:
            if item not in rejected[name]:
                rejected[name].append(item)
    _write_json_atomically(rejected_path(repository_path), rejected)


def rule_key(file, kind, text):
    """Return the stable key of a clarity finding about one rule."""
    if kind not in RULE_FINDING_KINDS:
        raise ConfigurationError(
            f"Unknown finding kind {kind!r}; use one of {', '.join(RULE_FINDING_KINDS)}"
        )
    normalized = " ".join(text.split())
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:12]
    return f"rule:{kind}:{file}:{digest}"


def list_open_rule_prs(repository, *, runner=run_command):
    """Return the open pull requests that earlier runs of this skill opened."""
    prs = run_json(
        [
            "gh",
            "pr",
            "list",
            "--repo",
            repository,
            "--state",
            "open",
            "--limit",
            "100",
            "--json",
            OPEN_PR_FIELDS,
        ],
        runner=runner,
    )
    return [pr for pr in prs if RULES_BRANCH_MARKER in (pr.get("headRefName") or "")]


def collect_from_config(
    path, *, days=DEFAULT_DAYS, now=None, runner=run_command, skip_comments=False
):
    """Collect review comments and run state for every configured repository."""
    config = load_config(path)
    current = now or datetime.now(timezone.utc)
    repositories = []
    for entry in config["repositories"]:
        result = {
            "path": entry["path"],
            "repository": entry["repository"],
            "comments": [],
        }
        try:
            rejected = load_rejected(entry["path"])
            result["rejected"] = rejected
            result["open_rule_prs"] = list_open_rule_prs(
                entry["repository"], runner=runner
            )
            if not skip_comments:
                collected = collect_repository(
                    entry, days=days, now=current, runner=runner
                )
                result["comments"] = [
                    {**item, "rejected": item["url"] in rejected["comments"]}
                    for item in collected["comments"]
                ]
        except CollectError as error:
            result["error"] = str(error)
        repositories.append(result)
    return {
        "version": OUTPUT_VERSION,
        "since": _iso(window_start(current, days)),
        "repositories": repositories,
    }


def create_parser():
    parser = argparse.ArgumentParser(
        description=(
            "Configure local GitHub repositories (configure writes a private "
            "config file) and collect review comments of a time window. "
            "Nothing is written to GitHub."
        )
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=default_config_path(),
        help="configuration path (default: %(default)s)",
    )
    subparsers = parser.add_subparsers(dest="command")
    configure_parser = subparsers.add_parser("configure")
    configure_parser.add_argument("paths", nargs="+")
    subparsers.add_parser("show-config")
    subparsers.add_parser("suggest-config")
    collect_parser = subparsers.add_parser("collect")
    collect_parser.add_argument("--days", type=int, default=DEFAULT_DAYS)
    collect_parser.add_argument(
        "--skip-comments",
        action="store_true",
        help="read only the rejected proposals and the open pull requests",
    )
    reject_parser = subparsers.add_parser(
        "reject", help="remember rejected proposals of a local repository"
    )
    reject_parser.add_argument("--path", required=True)
    reject_parser.add_argument("--comment", action="append", default=[])
    reject_parser.add_argument("--rule-key", action="append", default=[])
    key_parser = subparsers.add_parser(
        "rule-key", help="print the key of a clarity finding; rule text on stdin"
    )
    key_parser.add_argument("--file", required=True)
    key_parser.add_argument("--kind", required=True, choices=RULE_FINDING_KINDS)
    return parser


def main(argv=None):
    parser = create_parser()
    args = parser.parse_args(argv)
    command = args.command or "collect"
    try:
        if command == "configure":
            config = build_config(args.paths)
            save_config(args.config, config)
            result = {"config": str(args.config), "repositories": config["repositories"]}
        elif command == "show-config":
            result = load_config(args.config)
        elif command == "suggest-config":
            result = {"paths": suggest_paths()}
        elif command == "reject":
            if not args.comment and not args.rule_key:
                parser.error("reject needs --comment or --rule-key")
            remember_rejected(args.path, comments=args.comment, rules=args.rule_key)
            result = {"rejected": load_rejected(args.path)}
        elif command == "rule-key":
            result = {"key": rule_key(args.file, args.kind, sys.stdin.read())}
        else:
            result = collect_from_config(
                args.config,
                days=getattr(args, "days", DEFAULT_DAYS),
                skip_comments=getattr(args, "skip_comments", False),
            )
    except CollectError as error:
        parser.exit(2, f"error: {error}\n")
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
