"""Collect upstream, Rust and bundled native notices for the target artifacts."""
import base64
import functools
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib

upstream, build_log, output = map(Path, sys.argv[1:])
target = "aarch64-apple-darwin"
notice = re.compile(r"^(?:licen[cs]e|copying|copyright|notice|unlicense|third[-_]party)(?:$|[-_. ])", re.I)


def copy(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


@functools.lru_cache(maxsize=None)
def repository_notices(repository, revision):
    # Some crates omit the workspace license files from their published .crate.
    endpoint = f"repos/{repository}/contents"
    def read(path):
        return json.loads(subprocess.check_output(["gh", "api", f"{path}?ref={revision}"]))
    files = [item for item in read(endpoint) if item["type"] == "file" and notice.match(item["name"])]
    if not files:
        raise ValueError(f"No license files in {repository}@{revision}")
    return {item["name"]: base64.b64decode(read(f"{endpoint}/{item['name']}")["content"])
            for item in files}


for filename in ("LICENSE-MIT", "LICENSE-APACHE", "THIRD_PARTY_LICENSES"):
    copy(upstream / filename, output / filename)

manifests = set()
for line in build_log.read_text().splitlines():
    item = json.loads(line)
    if item["reason"] == "compiler-artifact" and any(target in Path(p).parts for p in item["filenames"]):
        manifests.add(Path(item["manifest_path"]))

index = []
for manifest in sorted(manifests):
    root = manifest.parent
    if root.is_relative_to(upstream):
        continue
    package = tomllib.loads(manifest.read_text())["package"]
    label = f"{package['name']}-{package['version']}"
    dest = output / "crates" / label
    license_file = package.get("license-file")
    files = [p for p in root.rglob("*") if p.is_file() and not p.is_symlink()
             and (notice.match(p.name) or p.relative_to(root).as_posix() == license_file
                  or any(part.lower() == "licenses" for part in p.relative_to(root).parts[:-1]))]
    for p in files:
        copy(p, dest / p.relative_to(root))
    if not any(p.parent == root or p.relative_to(root).as_posix() == license_file for p in files):
        repo = package["repository"].removeprefix("https://github.com/").removesuffix(".git")
        revision = json.loads((root / ".cargo_vcs_info.json").read_text())["git"]["sha1"]
        dest.mkdir(parents=True, exist_ok=True)
        for name, content in repository_notices(repo, revision).items():
            (dest / name).write_bytes(content)
    index.append(f"{label}\t{package.get('license') or license_file}\t{package.get('repository', '')}")

if not index:
    raise ValueError("No target dependency licenses found in Cargo build log")
(output / "crates.tsv").write_text("\n".join(sorted(index)) + "\n")
