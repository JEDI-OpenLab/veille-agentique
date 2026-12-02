#!/usr/bin/env python3
"""Assemble les fragments de site-src/ dans site/. Usage : python3 site-src/build.py"""
import ast, hashlib, html
from pathlib import Path
S = Path(__file__).parent
O = S.parent / "site"
PAGES = [("index", "Accueil"), ("circuit", "Les cellules et le circuit"), ("voir", "Voir les agents travailler"), ("consignes", "Les consignes"), ("modeles", "Les modèles"),
         ("journal", "Carnet de labo"), ("incidents", "Ce qui a raté"), ("billet", "Un billet à la loupe"), ("technique", "Technique"), ("feuille-de-route", "Feuille de route")]
ANCIENNES = {"refaire": "technique.html#refaire", "protocole": "feuille-de-route.html#protocole"}  # pages fusionnées, adresses gardées
DESC = "Veiller et contredire : une expérimentation pédagogique de veille par des agents d’IA, avec des modèles servis par ILaaS et Albert. JEDI-OpenLab, Centrale Lille."
DISPO = S.parent / "dispositif"
EQUIPE = [("nestor", "Nestor", "Cherche"), ("moneypenny", "Moneypenny", "Choisit"), ("r2d2", "R2-D2", "Vérifie"), ("watson", "Watson", "Écrit"), ("velma", "Velma", "Conteste"), ("alfred", "Alfred", "Résume la semaine"), ("hedwige", "Hedwige", "Met en page le courrier"),
          ("minerva", "Minerva", "Choisit pour le cours"), ("keating", "Keating", "Écrit la page et le test"), ("hermione", "Hermione", "Conteste le cours"), ("q", "Q", "Met en page le cours"), ("passepartout", "Passepartout", "Livre l’annonce, bras B")]

def texte(n):
    """Texte d'un ordre de mission ; les parties calculées apparaissent entre ‹ ›."""
    if isinstance(n, ast.Constant): return str(n.value)
    if isinstance(n, ast.JoinedStr): return "".join(texte(x) for x in n.values)
    if isinstance(n, ast.FormattedValue): return {"n": "‹n›", "L": "‹dossier commun›", "D": "‹dossier du jour›"}.get(ast.unparse(n.value), "‹valeur›")
    if isinstance(n, ast.BinOp): return texte(n.left) + texte(n.right)
    if isinstance(n, ast.IfExp): return ""
    if isinstance(n, ast.Name): return {"suite": " ‹à partir de la version 2 : corriger selon la revue précédente, sans ajouter de fait›", "objections": " ‹à partir de la version 2 : corriger selon la revue précédente, en traitant chaque objection majeure›", "FORME": " ‹format attendu : titre, annonce, blocs de texte, questions avec propositions, retours et confusions visées›"}.get(n.id, "‹valeur›")
    return "‹deux sites, à tour de rôle›" if "sites" in ast.unparse(n) else "‹adresses retenues›"

def consignes(page):
    missions = {}
    noeuds = [n for f in ("office.py", "recap.py", "atelier.py") for n in ast.walk(ast.parse((DISPO / f).read_text()))]
    for n in noeuds:
        if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "tache":
            missions.setdefault(n.args[0].value, []).append((n.lineno, texte(n.args[1]), texte(n.args[2])))
    para = lambda t: "".join(f"<p>{html.escape(x)}</p>" for x in t.strip().splitlines() if x.strip())
    from collections import Counter
    lus = [(cle, nom, verbe, *(DISPO / "consignes" / f"{cle}.md").read_text().split("## Règles communes")) for cle, nom, verbe in EQUIPE]
    commune = Counter(c.strip() for *_, c in lus).most_common(1)[0][0]
    liste = lambda t: "<ul>" + "".join(f"<li>{html.escape(x.removeprefix('- '))}</li>" for x in t.splitlines() if x.strip()) + "</ul>"
    blocs = ""
    for i, (cle, nom, verbe, propre, commun) in enumerate(lus):
        m = "".join(f"<h4>{html.escape(t)}</h4><div class=\"consigne mission\">{para(c)}</div>" for _, t, c in sorted(missions.get(cle, []))) or "<p class=\"small muted\">Sa tâche est écrite par un autre script (voir les consignes permanentes).</p>"
        adapte = "" if commun.strip() == commune else f"<h3>Règles communes, adaptées à son rôle</h3><div class=\"consigne\">{liste(commun.strip())}</div>"
        blocs += f'<section class="band{" alt" if i % 2 else ""}"><div class="wrap"><div class="prose"><h2 id="{cle}">{nom} <span class="muted">· {verbe}</span></h2><h3>Consignes permanentes</h3><div class="consigne">{para(propre)}</div>{adapte}<h3>Missions</h3>{m}</div></div></section>'
    communes = {commune}
    regles = "<ul>" + "".join(f"<li>{html.escape(x.removeprefix('- '))}</li>" for x in communes.pop().splitlines() if x.strip()) + "</ul>"
    sommaire = "".join(f'<a class="btn" href="#{c}">{n}</a>' for c, n, _ in EQUIPE)
    return page.replace("{{COMMUNES}}", regles).replace("{{AGENTS}}", blocs).replace("{{SOMMAIRE}}", sommaire)

def journal(page):
    """Relevé des passages, tel que passages.py l'a tiré des traces du serveur."""
    import json, re
    r, e = json.loads((S / "passages.json").read_text()), html.escape
    ancres = set(re.findall(r'id="j-([\d-]+)"', page))
    jour = lambda d: f'<a href="#j-{d}">{int(d[8:])}/{int(d[5:7])}</a>' if d in ancres else f"{int(d[8:])}/{int(d[5:7])}"
    velma = lambda rv: " → ".join(("accepté" if x["verdict"] == "accepte" else f'{x["majeures"]} maj., {x["infideles"]} inf.') for x in rv) or "–"
    lignes = "".join(f'<tr><td>{jour(p["date"])}<br><span class="small muted">{p["debut"]}–{p["fin"]}</span></td><td>{"<b>" if p["publie"] else ""}{e(p["resultat"])}{"</b>" if p["publie"] else ""}</td>'
                     f'<td>{e(" ; ".join(s["titre"] or "?" for s in p["sources"])) or "–"}</td><td>{"{} sur {}".format(p["extraits"][0], sum(p["extraits"])) if p["extraits"] else "–"}</td>'
                     f'<td>{"{} versions".format(p["versions"]) + (" : " + velma(p["revues"]) if p["revues"] else "") if p["versions"] else "–"}</td><td>{e(" ; ".join(p["bascules"])) or "aucune"}</td></tr>' for p in r["passages"])
    passages = ('<div class="table"><table><thead><tr><th>Jour</th><th>Résultat</th><th>Sources retenues</th><th>Extraits</th><th>Velma</th><th>Bascule</th></tr></thead><tbody>'
                + lignes + "</tbody></table></div>")
    lettres = ('<div class="table"><table><thead><tr><th>Semaine</th><th>Titre</th><th>Résultat</th></tr></thead><tbody>'
               + "".join(f'<tr><td>{l["semaine"][-3:]}{" (essai)" if l["essai"] else ""}</td><td>{e(l["titre"] or "–")}</td><td>{e(l["bilan"])}</td></tr>' for l in r["lettres"]) + "</tbody></table></div>")
    d = r["releve"]; releve = f'{int(d[8:10])}/{int(d[5:7])}/{d[:4]} à {d[11:13]} h {d[14:16]}'
    return page.replace("{{PASSAGES}}", passages).replace("{{LETTRES}}", lettres).replace("{{RELEVE}}", releve).replace("{{CARNET}}", carnet())

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
CELLULES = {"veille": "Veille", "administrative": "Administrative", "conception": "Conception pédagogique"}
NATURES = ["incident", "correctif", "modèle", "essai", "passage", "décision", "contrôle"]
def carnet():
    """Les entrées du carnet de labo, du plus récent au plus ancien, avec recherche et étiquettes."""
    import json, re, unicodedata
    E = sorted(json.loads((S / "carnet.json").read_text()), key=lambda x: (x["date"], x["ordre"]), reverse=True)
    sans = lambda s: unicodedata.normalize("NFD", re.sub(r"<[^>]+>", " ", s)).encode("ascii", "ignore").decode().lower()
    jour = lambda d: f'{int(d[8:])}{"<sup>er</sup>" if d[8:] == "01" else ""} {MOIS[int(d[5:7]) - 1]} {d[:4]}'
    def puce(c, n): return f'<span class="puce {c}">{n}</span>'
    corps, mois_vus, sommaire = "", [], ""
    for e in E:
        m = e["date"][:7]
        if m not in mois_vus:
            mois_vus.append(m); nom = f'{MOIS[int(m[5:]) - 1].capitalize()} {m[:4]}'
            corps += f'<h3 class="carnet-mois-titre" id="m-{m}">{nom}</h3>'; sommaire += f'<a href="#m-{m}">{nom}</a>'
        tags = [f"cellule-{c}" for c in e["cellules"]] + [f"nature-{n}" for n in e["natures"]]
        puces = "".join(puce("cellule", CELLULES[c]) for c in e["cellules"]) + "".join(puce("nature", n) for n in e["natures"])
        dl = "".join(f"<dt>{a}</dt><dd>{b}</dd>" for a, b in e["sections"])
        texte = sans(" ".join([e["titre"], e["resume"]] + [b for _, b in e["sections"]] + e["preuves"]))
        rect = "".join(f'<div class="rectificatif"><b>Rectificatif du {jour(x["date"])}</b> : {x["texte"]}</div>' for x in e.get("rectificatifs", []))
        corps += (f'<details class="entree" id="{e["id"]}" data-tags="{" ".join(tags)}" data-texte="{html.escape(texte, quote=True)}"><summary>'
                  f'<span class="entree-date">{jour(e["date"])}</span><span class="entree-titre">{e["titre"]}</span><span class="entree-puces">{puces}</span>'
                  f'<span class="entree-resume">{e["resume"]}</span></summary><dl>{dl}</dl>{rect}'
                  f'<p class="entree-pied small muted">Preuves : {html.escape(" ; ".join(e["preuves"])) or "–"} · <a href="#{e["id"]}">lien permanent</a></p></details>')
    filtres = "".join(f'<button type="button" class="filtre" data-tag="cellule-{k}" aria-pressed="false">{v}</button>' for k, v in CELLULES.items()) + \
              "".join(f'<button type="button" class="filtre" data-tag="nature-{n}" aria-pressed="false">{n}</button>' for n in NATURES)
    der = E[0]
    return f'''<div class="carnet"><div class="carnet-etat"><b>Dernière entrée</b> · {jour(der["date"])} · <a href="#{der["id"]}">{der["titre"]}</a></div>
<div class="carnet-outils"><label class="visually-hidden" for="carnet-q">Rechercher dans le carnet</label><input id="carnet-q" type="search" placeholder="Rechercher : Minerva, arXiv, Albert…" autocomplete="off">
<div class="carnet-filtres" role="group" aria-label="Filtrer par étiquette">{filtres}</div><p class="small muted carnet-compte" aria-live="polite"></p></div>
<div class="carnet-corps"><nav class="carnet-sommaire small" aria-label="Mois">{sommaire}<a href="#passages">Passages</a><a href="#modeles">Modèles</a></nav><div class="carnet-liste">{corps}<p class="carnet-vide muted" hidden>Aucune entrée ne correspond.</p></div></div></div>
<script>
(function () {{
  var q = document.getElementById("carnet-q"), boutons = [].slice.call(document.querySelectorAll(".filtre")),
      entrees = [].slice.call(document.querySelectorAll(".entree")), compte = document.querySelector(".carnet-compte"), vide = document.querySelector(".carnet-vide");
  function sans(s) {{ return s.normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase(); }}
  function filtrer() {{
    var mots = sans(q.value).split(/\\s+/).filter(Boolean), tags = boutons.filter(function (b) {{ return b.getAttribute("aria-pressed") === "true"; }}).map(function (b) {{ return b.dataset.tag; }}), n = 0;
    entrees.forEach(function (e) {{
      var t = e.dataset.texte, et = e.dataset.tags.split(" "),
          ok = mots.every(function (m) {{ return t.indexOf(m) >= 0; }}) && tags.every(function (g) {{ return et.indexOf(g) >= 0; }});
      e.hidden = !ok; if (ok) n++;
      if (ok && mots.length) e.open = true;
    }});
    document.querySelectorAll(".carnet-mois-titre").forEach(function (h) {{
      var s = h.nextElementSibling, vis = false;
      while (s && s.classList.contains("entree")) {{ if (!s.hidden) vis = true; s = s.nextElementSibling; }}
      h.hidden = !vis;
    }});
    compte.textContent = (mots.length || tags.length) ? n + " entrée" + (n > 1 ? "s" : "") + " sur " + entrees.length : entrees.length + " entrées";
    vide.hidden = n > 0;
  }}
  q.addEventListener("input", filtrer);
  boutons.forEach(function (b) {{ b.addEventListener("click", function () {{ b.setAttribute("aria-pressed", b.getAttribute("aria-pressed") === "true" ? "false" : "true"); filtrer(); }}); }});
  function ouvrir() {{ var e = location.hash && document.getElementById(location.hash.slice(1)); if (e && e.tagName === "DETAILS") {{ e.open = true; e.scrollIntoView(); }} }}
  window.addEventListener("hashchange", ouvrir);
  if (location.hash) ouvrir(); else if (entrees[0]) entrees[0].open = true;
  filtrer();
}})();
</script>'''

v = hashlib.sha1((O / "assets/site.css").read_bytes()).hexdigest()[:10]
for nom, titre in PAGES:
    corps = (S / f"{nom}.html").read_text()
    if nom == "consignes": corps = consignes(corps)
    if nom == "journal": corps = journal(corps)
    corps = corps.replace("« ", "«\u00a0").replace(" »", "\u00a0»")  # pas de coupure au bord des guillemets
    menu = "".join(f'<li><a href="{n}.html"{" aria-current=page" if n == nom else ""}>{t}</a></li>' for n, t in PAGES)
    t = "Veiller et contredire" if nom == "index" else f"{titre} · Veiller et contredire"
    (O / f"{nom}.html").write_text(f'''<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex">
<title>{t}</title>
<meta name="description" content="{DESC}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,500;8..60,650&family=IBM+Plex+Sans:ital,wght@0,400;0,500;0,600;1,400&family=IBM+Plex+Mono:wght@500&display=swap">
<link rel="stylesheet" href="assets/site.css?v={v}">
</head>
<body>
<nav class="site-nav" aria-label="Sections du site"><div class="in">
<div class="marque"><a class="portail" href="https://jedi-openlab.github.io/jedi/" title="Portail JEDI-OpenLab"><img src="https://jedi-openlab.github.io/jedi/PIX/jedi-favicon-180-2026.png" alt="JEDI-OpenLab, retour au portail" width="40" height="40"></a>
<a class="brand" href="index.html">Veiller et contredire</a></div>
<ul>{menu}</ul></div></nav>
<main>
{corps}
</main>
<footer class="site-foot"><div class="in">
<span>JEDI-OpenLab, Centrale Lille. Expérimentation pédagogique, document de travail.</span>
<span>Voir aussi <a href="https://jedi-openlab.github.io/dire-et-taire/">Dire et taire</a> · <a href="https://jediopenlab.hypotheses.org/">Carnet de recherche</a> · <a href="https://github.com/JEDI-OpenLab/veille-agentique">Documents et code</a></span>
</div></footer>
</body>
</html>
''')
for nom, cible in ANCIENNES.items():
    (O / f"{nom}.html").write_text(f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="robots" content="noindex"><meta http-equiv="refresh" content="0; url={cible}"><link rel="canonical" href="{cible}"><title>Page déplacée</title></head><body><p>Cette page a été déplacée : <a href="{cible}">{cible}</a>.</p></body></html>\n')
# Le greffon Moodle, en archive installable (dossier « papn »), reproductible : mêmes dates, même ordre.
import zipfile
G = DISPO / "moodle" / "local_papn"
with zipfile.ZipFile(O / "assets" / "local_papn.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(x for x in G.rglob("*") if x.is_file() and not x.name.startswith(".")):
        i = zipfile.ZipInfo("papn/" + f.relative_to(G).as_posix(), (2026, 1, 1, 0, 0, 0)); i.external_attr = 0o644 << 16; i.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(i, f.read_bytes())
print(len(PAGES), "pages")
