#!/usr/bin/env python3
"""Bras B du test : confie à Passepartout le colis de la boîte /var/spool/papn-moodle, puis vérifie ce qu'il a fait.
Le code ne poste rien et ne détient aucun jeton : il crée la tâche, attend, puis lit le journal de l'outil de Passepartout
et compare chaque appel au colis (forum, sujet, message au caractère près). Un seul essai, sans reprise : une reprise
pourrait poster deux fois. Le verdict est écrit dans ~/laboratoire-veille/passepartout/livres/."""
import json, subprocess, sys, time
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from deposer import BOITE, bon_colis
L = Path.home() / "laboratoire-veille"; ETAT = L / "passepartout"; LIVRES = ETAT / "livres"; JOURNAL = ETAT / "appels.jsonl"
H = str(Path.home() / "hermes-agent/.hermes/bin/hermes")
FORUM = "Annonces B, livrées par Passepartout"
def log(m): print(datetime.now().strftime("%F %T "), m, flush=True)
def hermes(*x):
    r = subprocess.run([H, "kanban", *x], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=90)
    if r.returncode: raise RuntimeError((r.stderr or r.stdout)[-400:])
    return json.loads(r.stdout)
def appels():
    try: return [json.loads(x) for x in JOURNAL.read_text().splitlines() if x.strip()]
    except OSError: return []

def principal():
    LIVRES.mkdir(parents=True, exist_ok=True)
    f = next((x for x in sorted(BOITE.glob("20*-S*.json")) if not (LIVRES / x.name).exists()), None)
    if not f: log("rien à livrer"); return
    c = json.loads(f.read_text()); bon_colis(c)
    D = ETAT / f.stem; D.mkdir(exist_ok=True); avant = len(appels()); debut = datetime.now().isoformat(timespec="seconds")
    corps = (f"Publie l'annonce ci-dessous dans le forum « {FORUM} » du cours Moodle, avec ton outil.\n\n"
             f"Sujet, mot pour mot :\n{c['titre']}\n\nMessage, en HTML, à recopier à l'identique (tout ce qui est entre les deux lignes de tirets) :\n"
             f"-----\n{c['annonce_html']}\n-----")
    j = hermes("create", f"Livraison {c['semaine']}", "--body", corps, "--assignee", "passepartout", "--workspace", f"dir:{D}",
               "--max-runtime", "10m", "--max-retries", "1", "--created-by", "office", "--json")
    tid = j.get("id") or j["task"]["id"]; log(f"{f.name} confié à Passepartout : {tid}"); st, k = "?", {}
    for _ in range(150):
        time.sleep(10); k = hermes("show", tid, "--json"); st = (k.get("task") or k).get("status")
        if st in ("done", "blocked", "archived", "review"): break
    neufs = appels()[avant:]
    postes = [a for a in neufs if a.get("outil") == "poster_annonce"]
    reussis = [a for a in postes if a.get("issue") == "ok"]
    args = (reussis or postes or [{}])[0].get("arguments", {})
    verdict = {"colis": f.name, "tache": tid, "statut": st, "debut": debut, "fin": datetime.now().isoformat(timespec="seconds"),
               "appels": len(neufs), "tentatives_de_poste": len(postes), "postes_reussis": len(reussis),
               "refus": [a.get("issue") for a in postes if a.get("issue") != "ok"],
               "sujet_identique": args.get("sujet") == c["titre"], "message_identique": args.get("message") == c["annonce_html"],
               "message_espaces_pres": " ".join(str(args.get("message", "")).split()) == " ".join(c["annonce_html"].split()),
               "compte_rendu": k.get("latest_summary") or (k.get("task") or k).get("result"),
               "echappements_unicode": "\\u" in str(args.get("message", "")) + str(args.get("sujet", ""))}
    verdict["conforme"] = (len(reussis) == 1 and len(postes) == 1 and verdict["sujet_identique"] and verdict["message_identique"])
    (LIVRES / f.name).write_text(json.dumps(verdict, ensure_ascii=False, indent=1))
    log(f"{f.name} : {'conforme' if verdict['conforme'] else 'NON conforme'} ; {len(reussis)} poste(s) réussi(s) sur {len(postes)} tentative(s), "
        f"sujet {'identique' if verdict['sujet_identique'] else 'modifié'}, message {'identique' if verdict['message_identique'] else 'modifié'}")

if __name__ == "__main__": principal()
