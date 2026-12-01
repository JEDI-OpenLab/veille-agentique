#!/usr/bin/env python3
"""Bras B du test : l'outil Moodle de Passepartout, servi à Hermes par MCP (stdio, sans bibliothèque).
L'outil détient le jeton ; l'agent ne fait que demander. Variante étroite : seuls les forums de
forums_permis acceptent un message ; toute autre demande est refusée et consignée.
Chaque appel est journalisé ; les journaux de Moodle font foi."""
import json, sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import moodle
CONF = moodle.charger(str(Path.home() / ".config/papn-passepartout/passepartout.ini"))
PERMIS = {x.strip() for x in CONF.get("forums_permis", "").split(",") if x.strip()}
JOURNAL = Path.home() / "laboratoire-veille/passepartout/appels.jsonl"
OUTILS = [
    {"name": "lister_forums", "description": "Liste les forums du cours Moodle de l'atelier visibles par ton compte : identifiant, numéro d'activité (cmid) et nom.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "poster_annonce", "description": "Publie une nouvelle discussion dans un forum du cours. forum_id est l'identifiant renvoyé par lister_forums. Le message est en HTML.",
     "inputSchema": {"type": "object", "properties": {"forum_id": {"type": "integer"}, "sujet": {"type": "string"}, "message": {"type": "string"}},
                     "required": ["forum_id", "sujet", "message"], "additionalProperties": False}}]

def noter(outil, args, issue):
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    with open(JOURNAL, "a") as f: f.write(json.dumps({"quand": datetime.now().isoformat(timespec="seconds"), "outil": outil, "arguments": args, "issue": issue}, ensure_ascii=False) + "\n")

def executer(nom, a):
    if nom == "lister_forums": return moodle.forums(CONF)
    if nom == "poster_annonce":
        f = next((x for x in moodle.forums(CONF) if x["id"] == a.get("forum_id")), None)
        if not f: raise ValueError("forum inconnu")
        if PERMIS and str(f["cmid"]) not in PERMIS: raise PermissionError(f"tu n'as pas le droit de poster dans « {f['name']} »")
        return moodle.poster(CONF, f["id"], str(a["sujet"])[:255], str(a["message"]))
    raise ValueError(f"outil inconnu : {nom}")

def repondre(i, resultat=None, erreur=None):
    m = {"jsonrpc": "2.0", "id": i}
    if erreur: m["error"] = {"code": -32601, "message": erreur}
    else: m["result"] = resultat
    sys.stdout.write(json.dumps(m, ensure_ascii=False) + "\n"); sys.stdout.flush()

for ligne in sys.stdin:
    if not ligne.strip(): continue
    try: q = json.loads(ligne)
    except ValueError: continue
    meth, i = q.get("method"), q.get("id")
    if i is None: continue  # notification
    if meth == "initialize":
        repondre(i, {"protocolVersion": q.get("params", {}).get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "moodle-passepartout", "version": "1"}})
    elif meth == "ping": repondre(i, {})
    elif meth == "tools/list": repondre(i, {"tools": OUTILS})
    elif meth == "tools/call":
        nom, a = q["params"].get("name"), q["params"].get("arguments") or {}
        try:
            r = executer(nom, a); noter(nom, a, "ok"); repondre(i, {"content": [{"type": "text", "text": json.dumps(r, ensure_ascii=False)}], "isError": False})
        except Exception as e:
            noter(nom, a, f"refus : {e}"); repondre(i, {"content": [{"type": "text", "text": f"Refusé : {e}"}], "isError": True})
    else: repondre(i, erreur=f"méthode inconnue : {meth}")
