"""Look up repositories by name, for ones named in collections or tracked.txt."""
from . import store

BATCH = 50
FIELDS = "id databaseId nameWithOwner stargazerCount isArchived isPrivate createdAt description primaryLanguage { name }"


def resolve(client, repos, names, log=print):
    """Add any of `names` that are not tracked yet. Returns the names that could not be found."""
    known = {r.name.lower() for r in repos.values()}
    todo = sorted(n for n in names if n.lower() not in known)
    missing = []
    for start in range(0, len(todo), BATCH):
        batch = todo[start:start + BATCH]
        parts = []
        for i, name in enumerate(batch):
            owner, repo = name.split("/", 1)
            parts.append(f'r{i}: repository(owner: "{owner}", name: "{repo}") {{ {FIELDS} }}')
        body = client.graphql("query { " + " ".join(parts) + " }")
        data = body.get("data") or {}
        for i, name in enumerate(batch):
            node = data.get(f"r{i}")
            if not node or node.get("isPrivate"):
                missing.append(name)
                continue
            repos[node["databaseId"]] = store.Repo(
                id=node["databaseId"], node_id=node["id"], name=node["nameWithOwner"],
                language=(node.get("primaryLanguage") or {}).get("name") or "",
                created=(node.get("createdAt") or "")[:10], archived=node["isArchived"],
                description=store.clean(node.get("description")), stars=node["stargazerCount"],
            )
            if node["nameWithOwner"].lower() != name.lower():
                log(f"note: {name} is now {node['nameWithOwner']}")
    for name in missing:
        log(f"not found: {name}")
    return missing
