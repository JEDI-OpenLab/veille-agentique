#!/usr/bin/env python3
"""Relevé des passages, tiré des seules traces du serveur (dossiers, lettres, journaux des agents).
Aucun agent n'intervient. Usage : python3 passages.py > passages.json"""
import json, re
from datetime import datetime
from pathlib import Path
L, PROFILS = Path.home() / "laboratoire-veille", Path.home() / ".hermes/profiles"

def lire(p, defaut=None):
    try: return json.loads(p.read_text())
    except Exception: return defaut

def bascules(jour, debut, fin):
    """Bascules sur un modèle de secours pendant le passage, d'après les journaux de Hermes."""
    vu = set()
    for p in sorted(PROFILS.glob("*/logs/agent.log*")):
        for l in p.read_text(errors="replace").splitlines():
            if l.startswith(jour) and "Fallback activated" in l and "modele-inexistant" not in l and debut <= l[11:16] <= fin:
                m = re.search(r"Fallback activated: (\S+) → (\S+)", l)
                if m: vu.add(f"{p.parent.parent.name} : {m.group(1)} → {m.group(2)}")
    return sorted(vu)

def passage(d):
    j = (d / "journal.txt").read_text(errors="replace").splitlines() if (d / "journal.txt").exists() else []
    if not j: return None
    jour = d.name[:10]; debut = j[0][:5]; fin = next((l[:5] for l in j if " FIN " in l), j[-1][:5])
    trouve = lambda motif: next((m for l in j for m in [re.search(motif, l)] if m), None)
    s, v = lire(d / "selection.json", {}) or {}, lire(d / "valide.json", {}) or {}
    ext = trouve(r"(\d+) extraits retrouvés, (\d+) écartés")
    revues = [{"verdict": m.group(1), "majeures": int(m.group(2)), "infideles": int(m.group(3) or 0)}
              for l in j for m in [re.search(r"Velma : (\w+) (\d+) objection\(s\) majeure\(s\)(?:, (\d+) paragraphe)?", l)] if m]
    f = next((l.split(" FIN ", 1)[1] for l in j if " FIN " in l), "Interrompu")
    if f.startswith("Publié"):
        p = lire(d / "publie.json", {}) or {}
        resultat, publie = "Publié : « " + str(p.get("title") or (lire(d / "meta.json", {}) or {}).get("titre", "")) + " »", True
    else: resultat, publie = (f if len(f) <= 240 else f[:240].rsplit(" ", 1)[0] + " […]"), False
    return {"date": jour, "debut": debut, "fin": fin, "fiches": int(trouve(r"(\d+) fiches nouvelles").group(1)) if trouve(r"(\d+) fiches nouvelles") else None,
            "sujet": s.get("angle") if s.get("retenu") else None,
            "sources": [{"titre": x.get("titre"), "nature": x.get("nature")} for x in v.get("sources", [])],
            "extraits": [int(ext.group(1)), int(ext.group(2))] if ext else None,
            "refus_forme": sum("sortie refusée" in l for l in j),
            "versions": len(list(d.glob("billet-v*.html"))), "revues": revues,
            "publie": publie, "resultat": resultat, "bascules": bascules(jour, debut, fin)}

def lettre(d):
    b = (d / "bilan.txt").read_text(errors="replace").strip() if (d / "bilan.txt").exists() else ""
    c, r = lire(d / "courrier.json", {}) or {}, lire(d / "recap.json", {}) or {}
    return {"semaine": d.name[:8], "essai": "essai" in d.name, "titre": r.get("titre") or c.get("titre"), "publie": b.startswith("Publié"),
            "versions": len(list(d.glob("revue-*.json"))), "bilan": re.split(r"[.{]", b, 1)[0][:160]}

print(json.dumps({"releve": datetime.now().strftime("%Y-%m-%d %H:%M"),
                  "passages": [x for d in sorted((L / "dossiers").glob("20*")) for x in [passage(d)] if x],
                  "lettres": [lettre(d) for d in sorted((L / "semaines").glob("20*"))]}, ensure_ascii=False, indent=1))
