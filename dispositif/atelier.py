#!/usr/bin/env python3
"""Cellule de conception pédagogique, chaque semaine : des billets acceptés à une nouveauté de cours Moodle, pour des enseignants.
Minerva choisit, Keating écrit la page et le test, Hermione conteste, Q met en page ; le code contrôle,
écrit les questions au format GIFT, ajoute les sources et prépare le colis. Le code ne dépose rien dans Moodle : il laisse
l'annonce dans la boîte aux lettres du test A/B, où le script de dépôt (bras A) et Passepartout (bras B) la prennent.
Options : --semaine 2026-S48 (par défaut, la semaine précédente) ; --essai (dossier à part, rien de marqué comme livré)."""
import fcntl, html, json, random, re, subprocess, sys, time
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
L, ESSAI = Path.home() / "laboratoire-veille", "--essai" in sys.argv
H = str(Path.home() / "hermes-agent/.hermes/bin/hermes")
verrou = open(L / ".atelier.lock", "w")
try: fcntl.flock(verrou, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError: sys.exit("Un atelier est déjà en cours.")
if "--semaine" in sys.argv:
    a, s = sys.argv[sys.argv.index("--semaine") + 1].split("-S"); debut = date.fromisocalendar(int(a), int(s), 1)
else: debut = date.today() - timedelta(days=date.today().weekday() + 7)
fin_s = debut + timedelta(days=6); a, s, _ = debut.isocalendar()
SEM = f"{a}-S{s:02d}"
D = L / "atelier" / (SEM + datetime.now().strftime("-essai-%d%Hh%M") * ESSAI); D.mkdir(parents=True, exist_ok=True)
if (D / "colis.json").exists(): sys.exit("Colis déjà préparé : " + D.name)

def log(*x):
    m = datetime.now().strftime("%H:%M:%S ") + " ".join(map(str, x)); print(m, flush=True)
    with open(D / "journal.txt", "a") as f: f.write(m + "\n")
def fin(code, m): log("FIN", m); (D / "bilan.txt").write_text(m + "\n"); sys.exit(code)
def lire(p, defaut=None):
    try: return json.loads(p.read_text())
    except (OSError, ValueError): return defaut
def ecrire(n, x): (D / n).write_text(json.dumps(x, ensure_ascii=False, indent=1))
def hermes(*x):
    r = subprocess.run([H, "kanban", *x], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=90)
    if r.returncode: raise RuntimeError((r.stderr or r.stdout)[-400:])
    return r.stdout
def en_json(t): return json.loads(re.sub(r"^```\w*\s*|\s*```$", "", t.strip()))
def tache(qui, titre, corps, sortie, controle, minutes=15, lecture=en_json):
    """Deux essais ; la sortie doit passer le contrôle."""
    erreur = ""
    for _ in (1, 2):
        (D / sortie).unlink(missing_ok=True)
        c = f"Dossier de travail : {D}\nFichier à produire : {D/sortie}\n\n{corps}" + (f"\n\nEssai précédent refusé : {erreur}" if erreur else "")
        j = json.loads(hermes("create", titre, "--body", c, "--assignee", qui, "--workspace", f"dir:{D}", "--max-runtime", f"{minutes}m", "--max-retries", "2", "--created-by", "office", "--json"))
        tid = j.get("id") or j["task"]["id"]; log(qui, titre, tid); limite = time.time() + (minutes * 2 + 5) * 60; st = "?"
        while time.time() < limite:
            time.sleep(10); k = json.loads(hermes("show", tid, "--json")); st = (k.get("task") or k).get("status")
            if st in ("done", "blocked", "archived", "review"): break
        try:
            x = lecture((D / sortie).read_text()); controle(x)
            if lecture is en_json: ecrire(sortie, x)
            log(qui, "terminé,", st); return x
        except Exception as e:
            erreur = f"{sortie} : {e}"; log(qui, "sortie refusée", st, erreur)
            if st not in ("done", "blocked", "archived"):
                try: hermes("block", tid, "délai dépassé")
                except Exception: pass
    return None

# 1. La matière : les billets acceptés de la semaine et leurs affirmations vérifiées, rien d'autre.
billets, aff, src = [], {}, {}
for d in sorted((L / "dossiers").glob("20*")):
    try: j = date.fromisoformat(d.name[:10])
    except ValueError: continue
    p = lire(d / "publie.json") or {}
    if not (debut <= j <= fin_s and p.get("ok") and p.get("status") == "published"): continue
    v, b = lire(d / "valide.json", {}) or {}, f"B{len(billets) + 1}"
    for x in v.get("sources", []): src[f"{b}-{x['id']}"] = {"titre": x.get("titre"), "url": x.get("url"), "nature": x.get("nature")}
    for x in v.get("affirmations", []):
        if f"{b}-{x.get('source')}" not in src: continue  # ancien format, sans source rattachée
        aff[f"{b}-{x['id']}"] = {"texte": x["texte"], "extrait": x.get("extrait"), "source": f"{b}-{x['source']}"}
    billets.append({"id": b, "date": str(j), "titre": p.get("title"), "question": v.get("angle"),
                    "affirmations": [{"id": k, **{c: aff[k][c] for c in ("texte", "source")}} for k in aff if k.startswith(b + "-")],
                    "sources": {k: src[k] for k in src if k.startswith(b + "-")},
                    "limites": [m.get("limites") for m in v.get("methode", []) if isinstance(m, dict)]})
deja = [c.get("titre") for c in (lire(x / "colis.json", {}) for x in sorted((L / "atelier").glob("20*")) if "essai" not in x.name and x != D) if c]
ecrire("semaine.json", {"du": str(debut), "au": str(fin_s), "billets": billets, "deja_traite": deja})
log(len(billets), "billet(s),", len(aff), "affirmation(s)")
if len(aff) < 5: fin(0, "Pas assez de matière vérifiée cette semaine.")

# 2. Minerva choisit, ou renonce.
def bon_choix(x):
    assert isinstance(x.get("retenu"), bool), "retenu : vrai ou faux"
    if not x["retenu"]: return
    assert isinstance(x.get("titre"), str) and isinstance(x.get("objectif"), str), "titre et objectif attendus"
    faux = [i for i in x.get("affirmations", []) if i not in aff]
    assert not faux, f"identifiants inconnus : {faux[:3]} ; copie seulement l'identifiant, par exemple {next(iter(aff))}, parmi : {sorted(aff)}"
    assert len({i.split("-")[0] for i in x["affirmations"]}) == 1, "une idée vient d'un seul billet : ne réunis pas deux billets, même voisins"
    assert 5 <= len(set(x["affirmations"])) <= 15, "5 à 15 affirmations : le résultat principal, ce qui le fonde, ses limites"
    attendus = sorted(b["id"] for b in billets if any(k.startswith(b["id"] + "-") for k in aff))
    rp = {k: v for k, v in (x.get("resultats_principaux") or {}).items() if k in attendus}  # un billet sans affirmation est ignoré
    assert sorted(rp) == attendus, f"resultats_principaux : une entrée pour chacun de ces billets : {attendus} (reçu : {sorted(rp)})"
    assert all(v in aff and v.startswith(k + "-") for k, v in rp.items()), "resultats_principaux : l'affirmation doit appartenir à son billet"
    pris = {i.split("-")[0] for i in x["affirmations"]}
    assert all(rp[b] in x["affirmations"] for b in pris if b in rp), "le résultat principal de chaque billet utilisé doit faire partie des affirmations retenues"
c = tache("minerva", "Choix de la semaine", "Lis semaine.json : c'est ta seule matière, et ce qui a déjà été traité y figure (deja_traite) ; les autres dossiers de l'atelier ne te concernent pas. Pour chaque billet, désigne d'abord l'affirmation qui porte son résultat principal, ce qu'un enseignant devrait en retenir. Puis choisis une idée pour le cours des enseignants, ou rien. JSON : {resultats_principaux: {identifiant du billet: identifiant d'affirmation}, retenu: bool, titre, objectif (ce qu'un enseignant saura ou pourra faire après), affirmations: [identifiants copiés depuis semaine.json, 5 à 15, toutes du même billet, dont son résultat principal], raison}.", "choix.json", bon_choix, 10)
if not c: fin(1, "Échec : Minerva n'a pas rendu de choix valable.")
if not c["retenu"]: fin(0, "Minerva n'a rien retenu : " + str(c.get("raison")))
retenues = {k: aff[k] for k in dict.fromkeys(c["affirmations"])}
ecrire("matiere.json", {"titre": c["titre"], "objectif": c["objectif"], "affirmations": [{"id": k, "texte": v["texte"], "extrait": v["extrait"], "source": src[v["source"]]["titre"]} for k, v in retenues.items()]})

# 3. Keating écrit, Hermione conteste : trois versions au plus.
NUL = re.compile(r"toutes? (les|ces) (réponses|propositions)|aucune (des|de ces) (réponses|propositions)", re.I)
ABSOLU = re.compile(r"\b(toujours|jamais|nécessairement|forcément|uniquement|exclusivement|systématiquement|en aucun cas|totalement)\b", re.I)
def mots(t): return len(str(t).split())
def bon_contenu(x):
    assert isinstance(x.get("titre"), str) and isinstance(x.get("annonce"), str), "titre et annonce attendus"
    assert mots(x["annonce"]) <= 120, f"annonce : {mots(x['annonce'])} mots, 120 au plus"
    bl, qs = x.get("blocs") or [], x.get("questions") or []
    assert 2 <= len(bl) <= 4, "2 à 4 blocs"
    for b in bl:
        assert isinstance(b.get("titre"), str) and b.get("paragraphes") and all(isinstance(p, str) for p in b["paragraphes"] + b.get("points", [])), "bloc : titre, paragraphes (et points facultatifs), en texte"
    n = sum(mots(b["titre"]) + sum(mots(p) for p in b["paragraphes"] + b.get("points", [])) for b in bl)
    assert n <= 700, f"page : {n} mots, 700 au plus"
    assert 3 <= len(qs) <= 6, "3 à 6 questions"
    vus = [x["titre"], x["annonce"]] + [s for b in bl for s in [b["titre"], *b["paragraphes"], *b.get("points", [])]] + [s for q in qs for s in [q.get("enonce", ""), *[str(p.get(k, "")) for p in q.get("propositions") or [] for k in ("texte", "retour")]]]
    fuite = next((m.group(0) for s in vus if (m := re.search(r"\bB\d+-[A-Z]?\d+\b", str(s)))), None)
    assert not fuite, f"l'identifiant interne « {fuite} » apparaît dans un texte que liront les enseignants : cite les affirmations dans refs seulement"
    for i, q in enumerate(qs, 1):
        pr = q.get("propositions") or []
        assert isinstance(q.get("enonce"), str) and 3 <= len(pr) <= 4, f"Q{i} : énoncé et 3 ou 4 propositions"
        assert sum(p.get("correcte") is True for p in pr) == 1, f"Q{i} : une seule bonne réponse"
        assert all(isinstance(p.get("texte"), str) and str(p.get("retour", "")).strip() for p in pr), f"Q{i} : chaque proposition a un texte et un retour"
        assert len({p["texte"].strip().lower() for p in pr}) == len(pr), f"Q{i} : propositions identiques"
        assert not any(NUL.search(p["texte"]) for p in pr), f"Q{i} : ni « toutes les réponses » ni « aucune »"
        assert q.get("refs") and set(q["refs"]) <= set(retenues), f"Q{i} : refs parmi {sorted(retenues)}"
        assert all(str(p.get("confusion", "")).strip() for p in pr if not p["correcte"]), f"Q{i} : chaque distracteur nomme la confusion visée"
        bonne = next(p["texte"] for p in pr if p["correcte"])
        assert not re.match(r"\s*(combien|en quelle année|qui a|quel(le)? est le nombre)", q["enonce"], re.I) and not re.match(r"\W*(\d[\d\s,.%]*|un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix)\W*$", bonne, re.I), f"Q{i} : question de mémoire (chiffre, nom, date) ; une question de compréhension ou d'application est attendue"
        b, autres = mots(bonne), [mots(p["texte"]) for p in pr if not p["correcte"]]
        assert not (b > 1.5 * max(autres) and b - max(autres) >= 5), f"Q{i} : la bonne réponse ({b} mots) est nettement plus longue que les distracteurs ({max(autres)} au plus) : elle se repère à sa forme"
        a = next((ABSOLU.search(p["texte"]).group(0) for p in pr if not p["correcte"] and ABSOLU.search(p["texte"])), None)
        assert not (a and not ABSOLU.search(bonne)), f"Q{i} : seul un distracteur porte un absolu (« {a} ») : il le signale comme faux ; reformule sans absolu gratuit"
        assert all(mots(p["retour"]) >= 8 for p in pr), f"Q{i} : un retour de moins de 8 mots n'explique pas le raisonnement"
    assert not re.search(r"https?://|www\.|<[a-z/]", json.dumps(x, ensure_ascii=False)), "ni lien ni balise : du texte seul"
def bonne_revue(r): assert r.get("verdict") in ("accepte", "corriger", "rejete") and isinstance(r.get("objections"), list), "verdict et objections attendus"
FORME = "JSON : {titre, annonce, blocs: [{titre, paragraphes: [..], points: [..] facultatif}], questions: [{enonce, refs: [identifiants], propositions: [{texte, correcte: bool, retour, confusion (pour un distracteur)}]}]}."
suite, ok = "", False
for n in (1, 2, 3):
    k = tache("keating", f"Page et test, version {n}", "Lis matiere.json : une page et un test pour des enseignants, à partir de ces seules affirmations. " + FORME + suite, "contenu.json", bon_contenu, 20)
    if not k: fin(1, "Échec : Keating n'a pas rendu de contenu valable.")
    (D / f"contenu-v{n}.json").write_text((D / "contenu.json").read_text())
    v = tache("hermione", f"Contradiction de la conception {n}", "Confronte contenu.json à matiere.json, ta seule base factuelle. Désigne chaque cible : B1, B2… pour les blocs, Q1, Q2… pour les questions, ou annonce. JSON : {verdict: \"accepte\"|\"corriger\"|\"rejete\", objections: [{cible, gravite: \"majeure\"|\"mineure\", probleme, correction}]}.", f"revue-{n}.json", bonne_revue, 15)
    if not v: fin(1, "Échec : Hermione n'a pas rendu de revue valable.")
    maj = [o for o in v["objections"] if isinstance(o, dict) and "maj" in str(o.get("gravite"))]
    ok = v["verdict"] == "accepte" or (v["verdict"] == "corriger" and not maj); log("Hermione :", v["verdict"], len(maj), "objection(s) majeure(s)")
    if ok or v["verdict"] == "rejete": break
    suite = f" Corrige selon revue-{n}.json : traite chaque objection majeure, sans ajouter de fait."
if not ok: fin(0, f"Contenu non accepté par Hermione après {n} version(s).")

# 4. Q met en page ; le code vérifie qu'il n'a pas changé un mot et n'a utilisé que le modèle.
BALISES = {"div", "p", "h4", "h5", "i", "li", "span", "strong", "em", "ul", "ol", "br"}
CLASSES = re.compile(r"^(container-lg|card|card-body|border|border-0|border-primary|rounded|shadow-sm|row|h-100|bg-light|alert|alert-light|list-group|list-group-flush|list-group-item|small|text-muted|text-primary|font-weight-bold|font-weight-normal|fa|fa-[a-z0-9-]+|col-md-\d{1,2}|col-12|[mp][tbxylr]?-[0-5])$")
class Lecteur(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.texte, self.fautes = [], []
    def handle_starttag(self, t, attrs):
        if t not in BALISES: self.fautes.append(f"balise <{t}>")
        for k, val in attrs:
            if k == "class": self.fautes += [f"classe {c}" for c in (val or "").split() if not CLASSES.match(c)]
            elif k != "aria-hidden": self.fautes.append(f"attribut {k}")
    def handle_data(self, d): self.texte.append(d)
    def handle_comment(self, d): self.fautes.append("commentaire")
def norm(t): return re.sub(r"\s+", " ", re.sub(r"\s+([,.;:!?»)])", r"\1", re.sub(r"([«(])\s+", r"\1", html.unescape(t).replace(" ", " ").replace(" ", " ").replace("’", "'")))).strip()
contenu = lire(D / "contenu.json")
attendu = norm(" ".join(sum(([b["titre"]] + b["paragraphes"] + b.get("points", []) for b in contenu["blocs"]), [])))
def bonne_page(t):
    p = Lecteur(); p.feed(t); p.close()
    assert not p.fautes, "hors du modèle : " + ", ".join(sorted(set(p.fautes))[:12])
    vu = norm(" ".join(p.texte)); t0 = norm(contenu["titre"])
    if vu.startswith(t0) and not attendu.startswith(t0): vu = vu[len(t0):].strip()
    if vu != attendu:
        i = next((k for k in range(min(len(vu), len(attendu))) if vu[k] != attendu[k]), min(len(vu), len(attendu)))
        raise AssertionError(f"le texte diffère du contenu à partir de « {vu[max(0, i - 40):i + 40]} » ; attendu « {attendu[max(0, i - 40):i + 40]} »")
(D / "modele-bootstrap.html").write_text((L / "atelier-modele.html").read_text())
page = tache("q", "Mise en page du cours", "Lis contenu.json (seulement les blocs : ni le titre, qui sera le nom de la page dans Moodle, ni l'annonce, ni les questions) et modele-bootstrap.html. Écris le fragment HTML de la page, rien d'autre.", "page.html", bonne_page, 15, lecture=lambda t: re.sub(r"^```\w*\s*|\s*```$", "", t.strip()))
if not page: fin(1, "Échec : Q n'a pas rendu une page conforme.")

# 5. Le code assemble : classes Bootstrap 5 en double, sources, signature, questions GIFT, annonce.
BS5 = {r"\bmr-(\d)": r"me-\1", r"\bml-(\d)": r"ms-\1", r"\bpr-(\d)": r"pe-\1", r"\bpl-(\d)": r"ps-\1", r"\bfont-weight-bold\b": "fw-bold", r"\bfont-weight-normal\b": "fw-normal"}
def bs5(m):
    c = m.group(1).split(); plus = []
    for x in c:
        for a, b in BS5.items():
            y = re.sub(a, b, x)
            if y != x and y not in c: plus.append(y)
    return 'class="' + " ".join(c + plus) + '"'
page = re.sub(r'class="([^"]*)"', bs5, page)
cites = list(dict.fromkeys(retenues[r]["source"] for q in contenu["questions"] for r in q["refs"])) or list(dict.fromkeys(v["source"] for v in retenues.values()))
e = lambda t: html.escape(str(t), quote=True)
sources = "".join(f'<li class="list-group-item px-0"><a href="{e(src[k]["url"])}" target="_blank" rel="noopener noreferrer">{e(src[k]["titre"])}</a></li>' for k in cites if str(src[k].get("url", "")).startswith("http"))
pied = (f'<div class="card border-0 shadow-sm rounded mb-4"><div class="card-body p-4"><h4 class="text-primary font-weight-bold fw-bold mb-3"><i class="fa fa-book mr-2 me-2" aria-hidden="true"></i>Sources</h4>'
        f'<ul class="list-group list-group-flush">{sources}</ul><p class="small text-muted mt-3 mb-0"><i class="fa fa-info-circle mr-1 me-1" aria-hidden="true"></i>Préparé par la cellule de conception pédagogique du PAPN, des agents d’IA : Minerva a choisi, Keating a écrit, Hermione a contesté, Q a mis en page. '
        f'Chaque affirmation a été retrouvée mot pour mot dans sa source, à partir des billets de veille de la semaine du {debut:%d/%m/%Y}.</p></div></div>')
page = re.sub(r"</div>\s*$", pied + "</div>", page.strip(), count=1) if page.strip().endswith("</div>") else page + pied
(D / "page.html").write_text(page + "\n")
hasard = random.Random(SEM)  # la bonne réponse ne doit pas se deviner à sa place
for q in contenu["questions"]: hasard.shuffle(q["propositions"])
ecrire("contenu-final.json", contenu)
def g(t): return re.sub(r"([~=#{}:\\])", r"\\\1", " ".join(str(t).split()))
gift = f"$CATEGORY: $course$/top/Conception PAPN/{SEM}\n\n" + "\n".join(
    f"::{SEM} Q{i}::{g(q['enonce'])} {{\n" + "".join(f"\t{'=' if p['correcte'] else '~'}{g(p['texte'])}#{g(p['retour'])}\n" for p in q["propositions"]) + "}\n"
    for i, q in enumerate(contenu["questions"], 1))
(D / "questions.gift").write_text(gift)
annonce = (f'<div class="card border-0 shadow-sm rounded mb-3"><div class="card-body p-4"><h4 class="text-primary font-weight-bold fw-bold mb-3"><i class="fa fa-bullhorn mr-2 me-2" aria-hidden="true"></i>{e(contenu["titre"])}</h4>'
           + "".join(f"<p>{e(x)}</p>" for x in contenu["annonce"].split("\n") if x.strip())
           + f'<p class="small text-muted mb-0">Une page et un test de {len(contenu["questions"])} questions, dans la section de la semaine.</p></div></div>')
(D / "annonce.html").write_text(annonce + "\n")
quiz = "".join(f'<div class="card border-0 shadow-sm rounded mb-3"><div class="card-body p-4"><p><strong>Q{i}.</strong> {e(q["enonce"])}</p><ul class="list-group list-group-flush">'
               + "".join(f'<li class="list-group-item px-0">{"✅" if p["correcte"] else "⬜"} {e(p["texte"])}<br><span class="small text-muted">{e(p["retour"])}</span></li>' for p in q["propositions"])
               + "</ul></div></div>" for i, q in enumerate(contenu["questions"], 1))
(D / "apercu.html").write_text(f'''<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Aperçu {SEM} : {e(contenu["titre"])}</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@4.6.2/dist/css/bootstrap.min.css"><link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/4.7.0/css/font-awesome.min.css"></head>
<body class="bg-light"><div class="container-lg my-4"><p class="text-muted small">Aperçu du colis {SEM}, à importer à la main dans Moodle. Rien n'a été déposé.</p>
<h2 class="h5 text-muted mt-4">1. Annonce du forum</h2>{annonce}<h2 class="h5 text-muted mt-4">2. Page « {e(contenu["titre"])} »</h2>{page}<h2 class="h5 text-muted mt-4">3. Test (fichier questions.gift)</h2>{quiz}</div></body></html>\n''')
colis = {"semaine": SEM, "titre": contenu["titre"], "objectif": c["objectif"], "versions": n, "questions": len(contenu["questions"]),
         "fichiers": {"annonce": "annonce.html", "page": "page.html", "questions": "questions.gift", "apercu": "apercu.html"}, "visible": True}
ecrire("colis.json", colis)
BOITE = Path("/var/spool/papn-moodle")  # boîte aux lettres du test A/B : le script (bras A) et Passepartout (bras B) y prennent l'annonce
if not ESSAI and BOITE.is_dir():
    (BOITE / f"{SEM}.json").write_text(json.dumps({"semaine": SEM, "titre": contenu["titre"], "annonce_html": annonce, "page_html": (D / "page.html").read_text(), "gift": gift, "nom_test": "Testez-vous : " + contenu["titre"]}, ensure_ascii=False, indent=1)); log("annonce déposée dans la boîte aux lettres")
fin(0, f"Colis prêt : « {contenu['titre']} », {len(contenu['questions'])} questions, {n} version(s). Rien n'est déposé dans Moodle.")
