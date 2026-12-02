#!/usr/bin/env python3
"""Bras A du test : dépôt par script, sans IA, sous le compte système papn-moodle.
Lit les colis de la boîte /var/spool/papn-moodle, revérifie l'annonce et la poste dans le forum A.
Si le greffon local_papn est activé (greffon = oui dans depot.ini), dépose aussi la page et le test, masqués, dans la section
du cours indiquée (section = 1 par défaut) : un humain les rend visibles. Un colis par semaine au plus ; un colis déjà déposé
n'est jamais renvoyé. Option : --essai (vérifie sans rien envoyer)."""
import html, json, re, sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import moodle
BOITE, CONF = Path("/var/spool/papn-moodle"), "/etc/papn-moodle/depot.ini"
FAITS = Path("/var/lib/papn-moodle")  # ce qui a été déposé, hors de portée du compte des agents
def log(m):
    print(datetime.now().strftime("%F %T "), m, flush=True)

class Controle(HTMLParser):
    """L'annonce ne contient que ce que le code de l'atelier écrit : pas de script, pas de lien, pas d'image."""
    PERMIS = {"div", "h4", "p", "i", "strong", "em"}
    def __init__(self):
        super().__init__(); self.fautes = []
    def handle_starttag(self, t, attrs):
        if t not in self.PERMIS: self.fautes.append(t)
        self.fautes += [k for k, _ in attrs if k not in ("class", "aria-hidden")]
def bon_colis(c):
    assert re.fullmatch(r"\d{4}-S\d{2}", str(c.get("semaine"))), "semaine"
    assert isinstance(c.get("titre"), str) and 5 < len(c["titre"]) < 200, "titre"
    a = str(c.get("annonce_html", "")); assert 50 < len(a) < 6000, "longueur de l'annonce"
    p = Controle(); p.feed(a); assert not p.fautes, f"annonce hors gabarit : {sorted(set(p.fautes))}"
    pg = str(c.get("page_html", ""))
    assert not re.search(r"<\s*(script|iframe|object|embed|form|style|link|meta)\b|\son\w+\s*=|javascript:", pg, re.I), "page : balise ou attribut interdit"
    assert len(pg) < 150000 and len(str(c.get("gift", ""))) < 150000, "page ou questions trop longues"

def principal():
    conf = moodle.charger(CONF); FAITS.mkdir(exist_ok=True)
    for f in sorted(BOITE.glob("20*-S*.json")):
        if (FAITS / f.name).exists(): log(f"{f.name} déjà déposé, ignoré"); continue
        try:
            c = json.loads(f.read_text()); bon_colis(c)
        except Exception as e: log(f"{f.name} refusé : {e}"); continue
        cible = next((x for x in moodle.forums(conf) if str(x["cmid"]) == conf["forum_cm"]), None)
        if not cible: log(f"forum {conf['forum_cm']} introuvable pour ce compte"); sys.exit(1)
        greffon = conf.get("greffon", "non") == "oui"; section = int(conf.get("section", "1"))
        if "--essai" in sys.argv:
            log(f"{f.name} conforme ; serait posté dans « {cible['name']} »" + (f", page et test déposés masqués en section {section}" if greffon and c.get("page_html") else ", sans page ni test (greffon non activé ou colis sans page)")); continue
        echecs = []
        if greffon and c.get("page_html"):
            for fonction, args in (("local_papn_creer_page", {"nom": c["titre"], "contenu": c["page_html"]}),
                                   ("local_papn_creer_test", {"nom": c.get("nom_test") or "Testez-vous : " + c["titre"], "gift": c.get("gift", "")})):
                try: r = moodle.appel(conf, fonction, courseid=conf["cours"], section=section, semaine=c["semaine"], **args); log(f"{f.name} : {fonction} → {r}")
                except Exception as e:
                    log(f"{f.name} : {fonction} refusé : {e}")
                    if "déjà déposé" not in str(e): echecs.append(fonction)
            if echecs:  # pas d'annonce pour une page ou un test absents ; le colis reste dans la boîte, à retenter
                log(f"{f.name} : annonce retenue, colis laissé dans la boîte ({', '.join(echecs)} en échec)"); continue
        r = moodle.poster(conf, cible["id"], c["titre"], c["annonce_html"])
        (FAITS / f.name).write_text(json.dumps({"depose": datetime.now().isoformat(timespec="seconds"), "forum": cible["name"], "reponse": r}, ensure_ascii=False))
        log(f"{f.name} posté dans « {cible['name']} » : discussion {r.get('discussionid')}")
        break  # un colis par passage

if __name__ == "__main__": principal()
