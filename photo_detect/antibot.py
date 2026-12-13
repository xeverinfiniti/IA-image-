"""🛡️ Anti-bot pour Photo Detect IA — protège l'interface des robots.

Deux défenses, sans aucun service externe (gratuit et éco-responsable) :

1. **Limiteur de débit** : on compte les analyses par visiteur (identifié par son IP).
   Au-delà de MAX_DEMANDES par fenêtre de temps → refus avec un message clair.
   Contre les bots qui enverraient des centaines de photos à la suite.

2. **Test humain** : une mini-question qu'un humain comprend en 2 secondes
   (un petit calcul ou un peu de logique) mais qu'un bot basique rate.
   Chaque réponse valide génère une nouvelle question.

Notes honnêtes sur les limites (important pour comprendre) :
- Le compteur vit en mémoire : il repart à zéro si le serveur redémarre.
  Pour une petite app gratuite, c'est amplement suffisant.
- Un bot très sophistiqué (navigateur fantôme piloté par IA) peut passer le
  test humain. Le limiteur de débit reste alors la vraie protection.
"""

import random
import time

# ── Réglages ────────────────────────────────────────────────────────────────
MAX_DEMANDES = 10        # analyses maximum...
FENETRE_SECONDES = 3600  # ...par heure (3600 s) et par visiteur

# Mémoire interne : {identifiant_visiteur: [horodatages des demandes]}
_historique = {}


def verifier_debit(identifiant, maintenant=None):
    """Compte les demandes d'un visiteur et autorise ou refuse.

    Renvoie un couple (autorise, message) :
    - (True, "")  → on peut analyser
    - (False, msg) → refus, msg explique quand réessayer
    """
    if maintenant is None:
        maintenant = time.time()

    # On garde seulement les demandes de la fenêtre actuelle (ex. dernière heure)
    couper = maintenant - FENETRE_SECONDES
    liste = [t for t in _historique.get(identifiant, []) if t > couper]

    if len(liste) >= MAX_DEMANDES:
        # Trop de demandes : on calcule dans combien de temps la plus ancienne sort de la fenêtre
        minutes_restantes = int((liste[0] + FENETRE_SECONDES - maintenant) / 60) + 1
        message = (
            f"🛑 Trop de demandes ({MAX_DEMANDES} analyses/heure maximum). "
            f"Réessaie dans environ {minutes_restantes} minute(s)."
        )
        return False, message

    # Autorisé : on enregistre cette demande
    liste.append(maintenant)
    _historique[identifiant] = liste

    # Nettoyage : on oublie les visiteurs qui n'ont plus de demande récente
    # (évite que la mémoire grossisse à l'infini — mode éco 🌱)
    vides = [k for k, v in _historique.items() if not v]
    for k in vides:
        _historique.pop(k, None)

    return True, ""


# ── Test humain ─────────────────────────────────────────────────────────────

def nouvelle_question():
    """Crée une petite question anti-robot + sa réponse attendue.

    Renvoie un dictionnaire {"question": str, "reponse": str}.
    """
    type_question = random.choice(["calcul", "animaux"])

    if type_question == "calcul":
        a = random.randint(2, 9)
        b = random.randint(2, 9)
        return {
            "question": f"Petit test anti-robot : combien font {a} + {b} ?",
            "reponse": str(a + b),
        }

    # Question "animaux" : compter les animaux dans une liste mélangée
    animaux = ["chat", "chien", "lapin", "cheval", "souris"]
    objets = ["voiture", "table", "nuage", "chaise"]
    melange = random.sample(animaux, 2) + random.sample(objets, 2)
    random.shuffle(melange)
    return {
        "question": (
            "Petit test anti-robot : combien d'ANIMAUX dans cette liste ? "
            + ", ".join(melange)
        ),
        "reponse": "2",
    }


def verifier_reponse(bonne_reponse, reponse_utilisateur):
    """Compare la réponse de l'utilisateur à la bonne, sans se laisser piéger
    par les majuscules, les espaces ou les accents."""
    def normaliser(texte):
        texte = str(texte).strip().lower()
        # Retire les accents de façon simple (é→e, à→a, etc.)
        remplacements = {"é": "e", "è": "e", "ê": "e", "à": "a", "â": "a",
                         "ù": "u", "ç": "c", "î": "i", "ô": "o"}
        for accent, simple in remplacements.items():
            texte = texte.replace(accent, simple)
        return texte

    return normaliser(reponse_utilisateur) == normaliser(bonne_reponse)
