#!/usr/bin/env python3
"""Fixe la référence des scripts et des consignes, à relancer après chaque mise à jour voulue."""
import hashlib, json
from pathlib import Path
L, P = Path.home() / "laboratoire-veille", Path.home() / ".hermes/profiles"
e = {f.relative_to(L).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted([*L.glob("*.py"), *L.glob("moodle/*.py")])} | {f"{p.name}/SOUL.md": hashlib.sha256((p / "SOUL.md").read_bytes()).hexdigest() for p in sorted(P.iterdir()) if (p / "SOUL.md").exists()}
(L / ".empreintes.json").write_text(json.dumps(e, indent=1)); print(len(e), "empreintes")
