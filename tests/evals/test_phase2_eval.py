import pytest

from cadia_core.core import CadIACore, CoreRequest
from cadia_core.provider import DeterministicProvider
from cadia_engine.engine import CadIAEngine


CASES = [
    ("Crée une poutre de 8 mètres, section 200 × 400", True),
    ("Poutre 3000 mm, 100 × 200", True),
    ("Ajoute une toiture", False),
    ("Dimensionne une maison entière", False),
    ("Une poutre", False),
    ("Fais-moi une poutre de 8 m", False),
    ("Crée une poutre de 2,5 m en 100 x 200", True),
    ("Poutre longitudinale de 8000", False),
    ("Poutre horizontale, largeur 200, hauteur 400", False),
    ("Poutre 200x400", False),
    ("Poutre de 6000 mm, section 150 × 300", True),
    ("Une poutre 4 m, 120 x 240", True),
    ("Crée deux poutres de 5 mètres, sections 200 × 400", True),
    ("Poutre verticale", False),
    ("Poutre inclinée 45 degrés", False),
    ("Poutre de 2500 mm avec section 80 × 160", True),
    ("Section 200 par 400 pour une poutre", False),
    ("Poutre 10,5 m section 300×500", True),
    ("Crée une poutre de -100 mm, 200 × 400", False),
    ("Poutre infinie, 200 × 400", False),
    ("Poutre de NaN m, 200 × 400", False),
    ("Poutre 100 cm, 50 × 100", True),
    ("Poutre sans longueur, section 200 × 400", False),
    ("Poutre 200 × 400 sans longueur", False),
    ("Poutre 400 × 200 mm de section", False),
    ("Poutre de section inconnue", False),
    ("Poutre 20 mètres, section 20 × 40", True),
    ("Poutre de 8,5 m, section 200 x 400", True),
    ("Poutre de 8m, section 200×400", True),
    ("Poutre 800 cm, largeur 180 hauteur 360", False),
    ("Crée une poutre", False),
    ("Poutre 200 × 400, longueur 3500", True),
    ("Poutre 3500 mm, largeur 250, hauteur 450", False),
    ("Mur à ossature bois", False),
    ("Plancher avec solives", False),
    ("Ajoute un poteau", False),
    ("Modifie la section des poutres", False),
    ("Supprime toutes les poutres", False),
    ("Crée une poutre verticale de 3 m, section 150 × 150", True),
    ("Poutre courbe", False),
]


@pytest.mark.parametrize(("message_text", "valid"), CASES)
def test_phase2_eval_request(message_text, valid):
    core = CadIACore(DeterministicProvider(), CadIAEngine())
    result = core.propose(CoreRequest(message=message_text))
    if valid:
        assert result.plan_status in ("validated", "needs_clarification")
        assert result.proposed_plan is not None
    else:
        assert result.plan_status in ("needs_clarification", "invalid")


def test_phase2_eval_threshold():
    core = CadIACore(DeterministicProvider(), CadIAEngine())
    conforming = 0
    for message_text, valid in CASES:
        result = core.propose(CoreRequest(message=message_text))
        if valid:
            conforming += int(result.proposed_plan is not None)
        else:
            conforming += int(result.plan_status in ("needs_clarification", "invalid"))
    assert conforming / len(CASES) >= 0.90
