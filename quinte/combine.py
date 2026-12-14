#!/usr/bin/env python3
"""Notre boîte du quinté : notre modèle en production, avec ce que dit la presse pour information.

Règles fixées à l'avance :
- Notre classement : le modèle en production (analyse_equidia.analyser).
- Boîte de 6 : le top 6 du modèle. La presse ne la change pas : la règle « à éviter » est retirée (quinte/docs/protocole-methode.md).
- La presse est jointe pour information : « retenu » (dans sa boîte « Parier avec » ou son pronostic à 5) et la catégorie
  de chaque cheval. Dernière course : la première place de la musique, « excusée » si c'est un incident (D, T, A, R).

"""
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
JOURNAL = os.path.join(HERE, "journal")
TAILLE_BOITE = 6
CATEGORIES = [("bases", "base"), ("belles", "belle"), ("outsiders", "outsider"), ("delaisses", "délaissé")]


def chemin(date):
    return os.path.join(JOURNAL, "avis-%s.json" % date)


def derniere_course(musique):
    """(place de la dernière course, excusée). La place est None s'il n'y a pas de course, ou s'il s'agit d'un incident."""
    runs = [v for y, v, d in re.findall(r"\((\d\d)\)|(D|T|A|R|\d+)([a-z]?)", musique or "") if not y]
    if not runs:
        return None, False
    v = runs[0]
    if v.isdigit():
        return int(v), False          # 0 = non placé
    return None, True                 # incident : excusé


def categories(presse):
    return {n: nom for cle, nom in CATEGORIES for n in presse.get(cle) or []}


def avis(lignes, presse=None, probas_top5=None):
    """Notre boîte. lignes : sortie de analyse_equidia.analyser ; presse : le dictionnaire « presse » du journal."""
    ordre = [int(l["numero"]) for l in lignes]
    rang = {n: i + 1 for i, n in enumerate(ordre)}
    info = {}
    for l in lignes:
        n = int(l["numero"])
        pos, excusee = derniere_course(l.get("musique"))
        info[n] = {"numero": n, "nom": l["nom"], "rang": rang[n], "pos": pos, "excusee": excusee,
                   "top5": round(probas_top5[n], 4) if probas_top5 else None}
    box = ordre[:TAILLE_BOITE]  # le top 6 du modèle ; la presse, jointe pour information, ne la change pas
    retenus = None if presse is None else set(presse.get("parier") or presse.get("cinq") or [])
    cat = {} if presse is None else categories(presse)
    lignes_out = [dict(info[n], categorie=cat.get(n, "—"), retenu=(retenus is not None and n in retenus))
                  for n in ordre]
    return {"box": box, "top5": ordre[:5], "presse_disponible": presse is not None, "lignes": lignes_out}


def enregistrer(date, r, c, lignes, presse, probas_top5, hippodrome, heure):
    donnees = dict(avis(lignes, presse, probas_top5), date=date, r=r, c=c, hippodrome=hippodrome,
                   heure_depart=heure,
                   fige_le_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"))
    os.makedirs(JOURNAL, exist_ok=True)
    with open(chemin(date), "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return donnees


def charger(date):
    """L'avis enregistré pour un quinté, ou None."""
    if not os.path.exists(chemin(date)):
        return None
    with open(chemin(date), encoding="utf-8") as f:
        return json.load(f)


def main(argv):
    if len(argv) != 2:
        print("usage : combine.py AAAA-MM-JJ")
        return 2
    date = argv[1]
    import equidia as eq
    import analyse_equidia as ae
    q = eq.quinte_du_jour(date)
    if not q:
        print("Aucun quinté trouvé pour %s." % date)
        return 1
    r, c = q
    course = eq.course(date, r, c, fresh=True)
    lignes = ae.analyser(course)
    probas = ae.probabilites(ae.simuler(lignes), lignes)["top5"]
    presse = None
    chemin_presse = os.path.join(JOURNAL, "presse-%s.json" % date)
    if os.path.exists(chemin_presse):
        with open(chemin_presse, encoding="utf-8") as f:
            presse = json.load(f)["presse"]
    hippodrome = ((course.get("reunion") or {}).get("hippodrome") or {}).get("name")
    d = enregistrer(date, r, c, lignes, presse, probas, hippodrome, course.get("heure_depart_course"))
    print("Avis enregistré : %s · boîte de %d : %s" % (chemin(date), len(d["box"]),
                                                      " · ".join(map(str, d["box"]))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
