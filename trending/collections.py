"""Collections: small, hand-curated lists of repositories, one TOML file each."""
import os
import re
import tomllib

REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+$")
SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "collections")
TRACKED = os.path.join(os.path.dirname(ROOT), "tracked.txt")


def load(root=ROOT):
    """Return [{slug, name, description, repos}] sorted by name."""
    out = []
    for fname in sorted(os.listdir(root)):
        if not fname.endswith(".toml"):
            continue
        with open(os.path.join(root, fname), "rb") as fh:
            doc = tomllib.load(fh)
        out.append({
            "slug": fname[:-5],
            "name": doc.get("name", ""),
            "description": doc.get("description", ""),
            "repos": list(doc.get("repos", [])),
        })
    return sorted(out, key=lambda c: c["name"].lower())


def load_tracked(path=TRACKED):
    """Extra repositories to track, one `owner/name` per line. `#` starts a comment."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [line.split("#")[0].strip() for line in fh if line.split("#")[0].strip()]


def all_names(root=ROOT, tracked=TRACKED):
    names = {r for c in load(root) for r in c["repos"]}
    names.update(load_tracked(tracked))
    return names


def validate(root=ROOT, tracked=TRACKED):
    """Return a list of human-readable problems. Empty means everything is valid."""
    problems = []
    seen_names = {}
    for fname in sorted(os.listdir(root)):
        if not fname.endswith(".toml"):
            problems.append(f"collections/{fname}: only .toml files belong here")
            continue
        where = f"collections/{fname}"
        slug = fname[:-5]
        if not SLUG_RE.match(slug):
            problems.append(f"{where}: file name must be lowercase words joined by hyphens")
        try:
            with open(os.path.join(root, fname), "rb") as fh:
                doc = tomllib.load(fh)
        except tomllib.TOMLDecodeError as err:
            problems.append(f"{where}: not valid TOML ({err})")
            continue
        extra = set(doc) - {"name", "description", "repos"}
        if extra:
            problems.append(f"{where}: unknown keys {sorted(extra)}")
        name, desc, repos = doc.get("name"), doc.get("description"), doc.get("repos")
        if not isinstance(name, str) or not 3 <= len(name) <= 60:
            problems.append(f"{where}: `name` must be 3 to 60 characters")
        elif name.lower() in seen_names:
            problems.append(f"{where}: name already used by {seen_names[name.lower()]}")
        else:
            seen_names[name.lower()] = where
        if not isinstance(desc, str) or not 10 <= len(desc) <= 200:
            problems.append(f"{where}: `description` must be 10 to 200 characters")
        if not isinstance(repos, list) or len(repos) < 3:
            problems.append(f"{where}: `repos` must list at least 3 repositories")
            continue
        problems += _check_repos(where, repos)
    if os.path.exists(tracked):
        problems += _check_repos("tracked.txt", load_tracked(tracked))
    return problems


def _check_repos(where, repos):
    problems = []
    seen = set()
    for repo in repos:
        if not isinstance(repo, str) or not REPO_RE.match(repo):
            problems.append(f"{where}: {repo!r} is not in owner/name form")
        elif repo.lower() in seen:
            problems.append(f"{where}: {repo} is listed twice")
        else:
            seen.add(repo.lower())
    return problems
