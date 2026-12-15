"""Export one declared panel condition from the locked public development archive."""
import argparse
import json
from zipfile import ZipFile, ZIP_DEFLATED

from .build import PUBLIC, encode, jsonl
from .grade import verify
from .seeds import digest, ROOT


def export(tier):
    queries = verify(PUBLIC)
    selected = [q for q in queries if q["tier"] == tier]
    ids = {q["id"] for q in selected}
    families = {q["family"] for q in selected}
    if len(ids) != {"bypass": 8, "dense": 2, "sparse": 14}[tier]:
        raise ValueError("Unexpected panel condition")
    manifest = (PUBLIC/"manifest.json").read_bytes()
    entries = {}
    for path, checksum in json.loads(manifest)["files"].items():
        if path.startswith("tasks/") and path.split("/")[1] in ids:
            entries[path] = (PUBLIC/path).read_bytes()
            if digest(entries[path]) != checksum:
                raise ValueError(path)
    for name in ("queries", "rubrics", "seeds"):
        key = "catalog/"+name+".jsonl"
        rows = [json.loads(s) for s in (PUBLIC/key).read_text().splitlines()]
        entries[key] = jsonl(r for r in rows if (r["mechanism"] in families if name=="seeds" else r["id"] in ids))
    entries["catalog/taxonomy.json"] = (PUBLIC/"catalog/taxonomy.json").read_bytes()
    lines = [f"# Code2Everything v0.3 development subset · {tier}", "",
             "This diagnostic subset is part of the full development split.",
             "Report results separately. Run `harbor run -p tasks -a oracle -n 2` after extracting.", ""]
    lines.extend(f"- [{k}](tasks/{k}/instruction.md)" for k in sorted(ids))
    entries["INDEX.md"] = ("\n".join(lines)+"\n").encode()
    entries["manifest.json"] = encode(dict(count=len(ids), tier=tier,
        parent_manifest_sha256=digest(manifest), files={k:digest(v) for k,v in entries.items()}))
    output = ROOT/"output"/f"code2everything-v0.3-dev-{tier}.zip"
    if output.is_symlink():
        raise ValueError("Unexpected symlink")
    with ZipFile(PUBLIC/"code2everything-v0.3.zip") as source, ZipFile(output,"w") as z:
        for name, blob in sorted(entries.items()):
            info = source.getinfo(name)
            if name.startswith("tasks/") and source.read(name) != blob:
                raise ValueError("Task drift")
            z.writestr(info, blob, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(output) as z:
        if z.testzip() or any(z.read(name)!=blob for name,blob in entries.items()):
            raise ValueError("Subset archive mismatch")
    print(output, len(ids), digest(output.read_bytes()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tier", choices=["bypass","dense","sparse"], required=True)
    export(parser.parse_args().tier)
