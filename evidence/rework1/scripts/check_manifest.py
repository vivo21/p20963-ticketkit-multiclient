# Independent MANIFEST.sha256 verification for p20963 review (read-only).
import hashlib
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
manifest = root / "MANIFEST.sha256"

entries = {}
with manifest.open("r", encoding="utf-8") as fh:
    for lineno, line in enumerate(fh, 1):
        line = line.rstrip("\n").rstrip("\r")
        if not line.strip():
            continue
        digest, _, rel = line.partition("  ")
        entries[rel.replace("\\", "/")] = (digest.lower(), lineno)

bad = []
missing = []
for rel, (digest, lineno) in sorted(entries.items()):
    path = root / rel
    if not path.is_file():
        missing.append((rel, lineno))
        continue
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    if h.hexdigest() != digest:
        bad.append((rel, lineno, digest, h.hexdigest()))

listed = set(entries)
extra = []
git_files = 0
for path in root.rglob("*"):
    if not path.is_file():
        continue
    rel = path.relative_to(root).as_posix()
    if rel == "MANIFEST.sha256":
        continue
    if rel.startswith(".git/"):
        git_files += 1
        continue
    if rel not in listed:
        extra.append(rel)

evidence_keys = [k for k in listed if k.startswith("evidence/")]
print(f"manifest_entries={len(entries)}")
print(f"bad={len(bad)}")
for rel, lineno, want, got in bad:
    print(f"  BAD {rel} (line {lineno}) want={want} got={got}")
print(f"missing={len(missing)}")
for rel, lineno in missing:
    print(f"  MISSING {rel} (line {lineno})")
print(f"extra_non_git={len(extra)}")
for rel in sorted(extra):
    print(f"  EXTRA {rel}")
print(f"git_internal_files_ignored={git_files}")
print(f"evidence_entries_in_manifest={len(evidence_keys)}")
ev_dir = root / "evidence"
ev_files = sorted(p.relative_to(root).as_posix() for p in ev_dir.rglob("*") if p.is_file()) if ev_dir.is_dir() else []
ev_not_in_manifest = [f for f in ev_files if f not in listed]
print(f"evidence_files_on_disk={len(ev_files)}")
print(f"evidence_files_not_in_manifest={len(ev_not_in_manifest)}")
for f in ev_not_in_manifest:
    print(f"  EV_EXTRA {f}")