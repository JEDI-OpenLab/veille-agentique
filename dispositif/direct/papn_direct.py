#!/usr/bin/env python3
"""PAPN en direct : vue en lecture seule du circuit. N'écoute que sur 127.0.0.1."""
import json, os, re, subprocess, time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
DOS = Path(os.environ.get("PAPN_DOSSIERS", Path.home() / "laboratoire-veille/dossiers"))
SEM = DOS.parent / "semaines"
ATE, PASSE = DOS.parent / "atelier", DOS.parent / "passepartout"
PROFILS = Path(os.environ.get("PAPN_PROFILS", Path.home() / ".hermes/profiles"))
PORT = int(os.environ.get("PAPN_PORT", "8770"))
PAGE = (Path(__file__).parent / "direct.html").read_bytes()
AGENTS = ["nestor", "moneypenny", "r2d2", "watson", "velma"]
NOM = re.compile(r"^\d{4}-\d\d-\d\d-\d\dh\d\d$")

def lire(d, f, defaut=None):
    try:
        x = (d / f).read_text()
        return json.loads(x) if f.endswith(".json") else x
    except (OSError, ValueError): return defaut

def prevu(a):
    try: m = re.search(r"(?m)^model:\n(?:  .*\n)*?  default: (.+)$", (PROFILS / a / "config.yaml").read_text())
    except OSError: return None
    return m.group(1).strip("'\" ") if m else None

def modeles(a, debut, fin):
    """Modèles réellement appelés et bascules de secours entre deux dates, d'après le journal de l'agent."""
    c, b = {}, set()
    for f in sorted((PROFILS / a / "logs").glob("agent.log*")):
        try:
            with open(f, "rb") as h:
                h.seek(max(0, f.stat().st_size - 4_000_000)); t = h.read().decode("utf8", "replace")
        except OSError: continue
        for l in t.splitlines():
            if not debut <= l[:19] <= fin: continue
            m = re.search(r"API call #\d+: model=(\S+)", l)
            if m: c[m.group(1)] = c.get(m.group(1), 0) + 1
            m = re.search(r"Fallback activated: (\S+) → (\S+)", l)
            if m: b.add(f"{m.group(1)} → {m.group(2)}")
    return c, sorted(b)

def suivre(noms, lignes, debut, fin, en_marche):
    """État de chaque agent d'après le fil du passage."""
    qui, ag = None, {a: {"prevu": prevu(a), "fait": 0, "tache": None} for a in noms}
    for h, t in lignes:
        p = t.split(" ", 1); a = p[0]
        if a in ag:
            if re.search(r" t_\w+$", t): qui = a; ag[a]["tache"] = re.sub(r" t_\w+$", "", p[1]); ag[a]["depuis"] = h
            elif "terminé" in t: ag[a]["fait"] += 1; qui = None
            elif "refusée" in t: qui = None
    for a in noms:
        ag[a]["reels"], ag[a]["bascules"] = modeles(a, debut, fin)
        ag[a]["etat"] = "travaille" if en_marche and qui == a else "fait" if ag[a]["fait"] else "attend"
    return ag
CHANGEMENT = datetime(2026, 11, 24, 12, 41).timestamp()  # redistribution des noms
ANCIENS = {"dossiers": {"jarvis": "moneypenny", "alfred": "velma"}, "semaines": {"moneypenny": "alfred", "alfred": "velma"}}
def fil(d):
    r = fil_brut(d)
    try: ancien = r and (d / "journal.txt").stat().st_mtime < CHANGEMENT
    except OSError: ancien = False
    n = ANCIENS.get(d.parent.name, {}) if ancien else {}
    return [(h, " ".join([n.get(t.split(" ", 1)[0], t.split(" ", 1)[0])] + t.split(" ", 1)[1:]).replace("Alfred :", "Velma :") if n else t) for h, t in r]
def fil_brut(d):
    return [(m.group(1), m.group(2)) for m in (re.match(r"(\d\d:\d\d:\d\d) (.*)", l) for l in (lire(d, "journal.txt", "") or "").splitlines()) if m]
def revues(d):
    r = []
    for f in sorted(d.glob("revue-*.json")):
        x = lire(d, f.name, {}) or {}
        r.append({"verdict": x.get("verdict"), "objections": [{"gravite": str(o.get("gravite", ""))[:60], "phrase": str(o.get("phrase") or o.get("cible") or "")[:600], "probleme": str(o.get("probleme", ""))[:600]} for o in x.get("objections", []) if isinstance(o, dict)]})
    return r

def service(*noms):
    try: r = subprocess.run(["systemctl", "--user", "show", *noms, "-p", "ActiveState", "--value"], capture_output=True, text=True, timeout=5).stdout.split()
    except Exception: return None
    return any(x in ("active", "activating") for x in r)

def prochain(nom, utilisateur=True):
    try:
        x = subprocess.run(["systemctl"] + ["--user"] * utilisateur + ["list-timers", nom, "--no-pager", "--output=json"], capture_output=True, text=True, timeout=5).stdout
        return (json.loads(x) or [{}])[0].get("next")
    except Exception: return None

def recap():
    """Dernier récapitulatif de l'équipe administrative."""
    ds = [d for d in SEM.glob("*") if d.is_dir() and re.fullmatch(r"\d{4}-S\d\d(-essai-\d\dh\d\d|-essai-\d+h\d\d)?", d.name) and (d / "semaine.json").exists()] if SEM.exists() else []
    noms, vide = ["alfred", "velma", "hedwige"], {"id": None}
    if not ds: return {**vide, "agents": {a: {"prevu": prevu(a), "reels": {}, "bascules": [], "fait": 0, "tache": None, "etat": "attend"} for a in noms}}
    d = max(ds, key=lambda x: (x / "semaine.json").stat().st_mtime); l = fil(d); bilan = (lire(d, "bilan.txt") or "").strip()
    jour = datetime.fromtimestamp((d / "semaine.json").stat().st_mtime); pub = lire(d, "publie.json") or {}
    marche = not bilan and bool(service("papn-recap.service", "papn-recap-essai.service"))
    if pub.get("ok"): e = "publie"
    elif bilan.startswith("Échec"): e = "echec"
    elif bilan.startswith("Essai"): e = "essai"
    elif bilan: e = "abandon"
    else: e = "en_cours" if marche else "interrompu"
    fin = datetime.now() if marche else datetime.fromtimestamp(max(f.stat().st_mtime for f in d.glob("*")))
    f = "%Y-%m-%d %H:%M:%S"; sem = lire(d, "semaine.json", {}) or {}
    return {"id": d.name, "jour": jour.strftime("%Y-%m-%d"), "etat": e, "debut": l[0][0] if l else None, "titre": (lire(d, "recap.json", {}) or {}).get("titre"), "bilan": "" if pub else bilan,
            "du": sem.get("du"), "au": sem.get("au"), "billets": len(sem.get("billets", [])), "ressources": len(sem.get("ressources", [])),
            "agents": suivre(noms, l, jour.strftime("%Y-%m-%d ") + (l[0][0] if l else "00:00:00"), fin.strftime(f), marche), "revues": revues(d),
            "journal": [{"h": h, "t": re.sub(r" t_\w+$", "", t)} for h, t in l if not t.startswith("FIN")]}

def tourne(script):
    """Vrai si un processus exécute ce script (lecture de /proc, sans toucher à ses verrous)."""
    for c in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            if script.encode() in c.read_bytes(): return True
        except OSError: pass
    return False

AT = re.compile(r"^20\d\d-S\d\d(-essai-\d{4}h\d\d)?$")
def atelier():
    """Dernier atelier de la cellule de conception, essais compris, et les précédents."""
    noms = ["minerva", "keating", "hermione", "q"]
    ds = sorted((d for d in ATE.glob("20*") if d.is_dir() and AT.match(d.name) and (d / "journal.txt").exists()), key=lambda d: (d / "journal.txt").stat().st_mtime, reverse=True) if ATE.exists() else []
    def resume(d, marche=False):
        b, c = (lire(d, "bilan.txt") or "").strip(), lire(d, "colis.json", {}) or {}
        e = "pret" if c else "echec" if b.startswith("Échec") else "rien" if b else "en_cours" if marche else "interrompu"
        j = datetime.fromtimestamp((d / "journal.txt").stat().st_mtime)
        return {"id": d.name, "essai": "-essai-" in d.name, "semaine": d.name[:8], "jour": j.strftime("%Y-%m-%d %H:%M"), "etat": e, "titre": c.get("titre"),
                "questions": c.get("questions"), "versions": c.get("versions") or len(list(d.glob("revue-*.json"))), "bilan": "" if c else b, "apercu": (d / "apercu.html").exists()}
    if not ds: return {"dernier": None, "historique": [], "agents": {a: {"prevu": prevu(a), "reels": {}, "bascules": [], "fait": 0, "tache": None, "etat": "attend"} for a in noms}}
    d = ds[0]; marche = not (lire(d, "bilan.txt") or "").strip() and tourne("atelier.py"); l = fil_brut(d); r = resume(d, marche)
    jour = d.stat().st_ctime; deb = datetime.fromtimestamp(jour).strftime("%Y-%m-%d ") + (l[0][0] if l else "00:00:00")
    fin = datetime.now() if marche else datetime.fromtimestamp((d / "journal.txt").stat().st_mtime)
    r.update(agents=suivre(noms, l, deb, fin.strftime("%Y-%m-%d %H:%M:%S"), marche), revues=revues(d),
             refus=[{"h": h, "t": t} for h, t in l if "refusée" in t], journal=[{"h": h, "t": re.sub(r" t_\w+$", "", t)} for h, t in l if not t.startswith("FIN")])
    return {"dernier": r, "historique": [resume(x) for x in ds[1:12]], "agents": r["agents"]}

cache_l = {"t": 0, "v": []}
def livraisons():
    """Test A/B : pour chaque colis, ce que le script (A, journal système) et Passepartout (B, verdict du code) ont fait."""
    if time.time() - cache_l["t"] < 60: return cache_l["v"]
    try: ja = subprocess.run(["journalctl", "-u", "papn-depot.service", "--since", "-60d", "-o", "cat", "--no-pager"], capture_output=True, text=True, timeout=5).stdout.splitlines()
    except Exception: ja = []
    v = []
    for f in sorted((PASSE / "livres").glob("20*.json"), key=lambda f: f.stat().st_mtime, reverse=True)[:20] if (PASSE / "livres").exists() else []:
        b = lire(f.parent, f.name, {}) or {}; colis = f.name.split(".")[0] + ".json"
        a = next((x for x in reversed(ja) if colis in x), "")
        m = re.search(r"discussion (\d+)", a)
        ea = {"etat": "poste" if "posté" in a else "refuse" if "refusé" in a else "deja" if "déjà" in a else "aucun", "discussion": m.group(1) if m else None, "texte": a[20:300]}
        reels = modeles("passepartout", str(b.get("debut", "")).replace("T", " "), str(b.get("fin", "")).replace("T", " ")) [0] if b.get("debut") else {}
        v.append({"colis": f.name.split(".")[0], "variante": ".".join(f.name.split(".")[1:-1]), "a": ea,
                  "b": {k: b.get(k) for k in ("conforme", "sujet_identique", "message_identique", "postes_reussis", "tentatives_de_poste", "debut", "fin", "statut")} | {"modeles": reels, "refus": len(b.get("refus") or [])}})
    cache_l.update(t=time.time(), v=v); return v

def dossier(d, detail=False, actif=None):
    lignes, jour = fil(d), d.name[:10]
    bilan = (lire(d, "bilan.txt") or "").strip()
    pub, dec = lire(d, "publie.json"), lire(d, "decision.json", {}) or {}
    if pub and pub.get("ok"): etat = "publie"
    elif bilan.startswith("Échec"): etat = "echec"
    elif bilan: etat = "abandon"
    else: etat = "en_cours" if actif and detail else "interrompu"
    r = {"id": d.name, "etat": etat, "titre": (pub or {}).get("title") or (lire(d, "meta.json", {}) or {}).get("titre"),
         "bilan": "" if pub else bilan, "versions": len(list(d.glob("billet-v*.html"))), "debut": lignes[0][0] if lignes else None, "fin": lignes[-1][0] if lignes else None}
    if not detail: return r
    deb = f"{jour} {lignes[0][0]}" if lignes else jour
    if etat == "en_cours": fin = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    else:
        f = datetime.strptime(f"{jour} {lignes[-1][0]}", "%Y-%m-%d %H:%M:%S") if lignes else datetime.fromisoformat(jour)
        if lignes and lignes[-1][0] < lignes[0][0]: f += timedelta(days=1)
        fin = f.strftime("%Y-%m-%d %H:%M:%S")
    ag = suivre(AGENTS, lignes, deb, fin, etat == "en_cours")
    s, v = lire(d, "selection.json", {}) or {}, lire(d, "valide.json", {}) or {}
    ko = lire(d, "extraits_ecartes.json", []) or []
    r.update(agents=ag, revues=revues(d), journal=[{"h": h, "t": re.sub(r" t_\w+$", "", t)} for h, t in lignes if not t.startswith("FIN")],
             sujet=s.get("angle"), urls=[u for u in s.get("urls", []) if re.match(r"https?://", str(u))], ressources=len(lire(d, "fiches.json", []) or []),
             extraits={"ok": len(v.get("affirmations", [])), "ko": len(ko)} if v else None, accord=dec.get("verdict"))
    return r

cache = {"t": 0, "v": b"{}"}
def etat():
    if time.time() - cache["t"] > 4:
        actif = service("office-veille.service", "office-essai.service"); ds = sorted((d for d in DOS.glob("*") if d.is_dir() and NOM.match(d.name)), reverse=True)[:40] if DOS.exists() else []
        x = {"surveillance": lire(DOS.parent, "etat.json"), "maintenant": datetime.now().strftime("%H:%M:%S"), "actif": actif, "prochain": prochain("office-veille.timer"), "recap": recap(), "prochain_recap": prochain("papn-recap.timer"), "prochain_mail": prochain("papn-mail.timer", False), "atelier": atelier(), "prochain_atelier": prochain("papn-atelier.timer"), "livraisons": livraisons(), "dernier": dossier(ds[0], True, actif) if ds else None, "historique": [dossier(d) for d in ds]}
        if x["dernier"] and x["historique"]: x["historique"][0]["etat"] = x["dernier"]["etat"]
        cache.update(t=time.time(), v=json.dumps(x, ensure_ascii=False).encode())
    return cache["v"]

CSP_APERCU = "default-src 'none'; style-src 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; font-src https://cdnjs.cloudflare.com; base-uri 'none'; form-action 'none'"
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        p = self.path.split("?")[0].rstrip("/")
        try:
            if p.endswith("/api"): c, t = etat(), "application/json"
            elif p in ("", "/direct"): c, t = PAGE, "text/html"
            elif (m := re.fullmatch(r"/atelier/([^/]+)/apercu\.html", p)) and AT.match(m.group(1)) and (ATE / m.group(1) / "apercu.html").is_file():
                c, t = (ATE / m.group(1) / "apercu.html").read_bytes(), "text/html"
            else: return self.send_error(404)
        except Exception: return self.send_error(500)
        self.send_response(200)
        for k, v in {"Content-Type": t + "; charset=utf-8", "Content-Length": str(len(c)), "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
                     "Content-Security-Policy": CSP_APERCU if "/atelier/" in p else "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'"}.items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(c)
    def log_message(self, *a): pass

if __name__ == "__main__": ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
