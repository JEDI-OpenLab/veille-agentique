"""Appels aux services web de Moodle (REST), communs au script de dépôt et à l'outil de Passepartout."""
import configparser, json, urllib.parse, urllib.request

def charger(chemin):
    c = configparser.ConfigParser(interpolation=None); c.read(chemin)
    return c["moodle"]

def appel(conf, fonction, **params):
    donnees = {"wstoken": conf["jeton"], "wsfunction": fonction, "moodlewsrestformat": "json"}
    for k, v in params.items():
        if isinstance(v, list):
            for i, x in enumerate(v): donnees[f"{k}[{i}]"] = x
        else: donnees[k] = v
    req = urllib.request.Request(conf["url"].rstrip("/") + "/webservice/rest/server.php", data=urllib.parse.urlencode(donnees).encode())
    with urllib.request.urlopen(req, timeout=30) as r: x = json.loads(r.read().decode())
    if isinstance(x, dict) and x.get("exception"): raise RuntimeError(f"{x.get('errorcode')} : {x.get('message')}")
    return x

def forums(conf):
    """Forums du cours visibles par le compte : [{id, cmid, name}]."""
    return [{"id": f["id"], "cmid": f["cmid"], "name": f["name"]} for f in appel(conf, "mod_forum_get_forums_by_courses", courseids=[conf["cours"]])]

def poster(conf, forumid, sujet, message):
    return appel(conf, "mod_forum_add_discussion", forumid=forumid, subject=sujet, message=message)
