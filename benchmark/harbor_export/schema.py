"""Optional integration check. Install harbor==0.28.0 in a separate Python 3.12+ environment."""
from importlib.metadata import version
import json

from harbor.models.task.task import Task

from .__main__ import DEST


def main():
    rows = (DEST / "catalog/queries.jsonl").read_text().splitlines()
    paths = {path.name: path for path in (DEST / "tasks").iterdir()}
    if len(rows) != 234 or len(paths) != len(rows):
        raise ValueError("Incomplete dataset")
    for row in rows:
        query = json.loads(row)
        path = paths.pop(query["id"])
        task = Task(path)
        config = task.config
        compose = (path / "environment/docker-compose.yaml").read_text()
        if not (Task.is_valid_dir(path) and task.short_name == path.name
                and task.instruction == query["instruction"]
                and config.verifier.environment_mode == "separate"
                and compose == "services:\n  main:\n    network_mode: none\n"
                and config.agent.user == "agent"
                and [a.source for a in config.artifacts] == ["/app/" + query["submission"]]):
            raise ValueError(f"Harbor input mismatch for {path.name}")
    print(f"Harbor {version('harbor')} loaded {len(rows)} tasks with separate verification")


if __name__ == "__main__":
    main()
