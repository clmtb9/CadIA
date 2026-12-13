"""P0-10: inspect exact widths of existing marked test elements."""

import logging
import sys
from pathlib import Path

CONFIRMATION = ""
REQUIRED_CONFIRMATION = "LECTURE_SEULE_P0_10"
MARKER_PREFIX = "cadia:CADIA_TEST:P0-10:"


class _FileHandler(logging.FileHandler):
    def handleError(self, record):
        raise


def _report(log, *parts):
    message = " ".join(str(part) for part in parts)
    print(message, flush=True)
    log.info("%s", message)


def main():
    log = logging.Logger("CadIA.P0-10-DIAG", logging.DEBUG)
    handler = _FileHandler(Path(__file__).resolve().parent / "P0-10-DIAG.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    completed = False
    try:
        _report(log, "=" * 72)
        _report(log, ">>> CADIA PHASE 0 / P0-10 - DIAGNOSTIC LARGEURS")
        _report(log, "=" * 72)
        if CONFIRMATION != REQUIRED_CONFIRMATION:
            _report(log, "BLOQUÉ: lecture seule non confirmée.")
            completed = True
            return

        import attribute_controller
        import element_controller
        import geometry_controller

        _report(log, "Lecture seule : aucune création, modification ou suppression de pièce.")
        _report(log, "Les éléments masqués définitivement peuvent être exclus de la liste identifiable.")
        ids = element_controller.get_all_identifiable_element_ids()
        matched = 0
        different = 0
        for element_id in ids:
            marker = attribute_controller.get_user_attribute(element_id, 2)
            if not marker.startswith(MARKER_PREFIX):
                continue
            width = geometry_controller.get_width(element_id)
            matched += 1
            if width != 100.0:
                different += 1
            _report(
                log,
                "ID:", element_id,
                "| marqueur:", marker,
                "| largeur brute:", repr(width),
                "| type:", type(width).__name__,
                "| égale exactement à 100.0:", width == 100.0,
            )

        _report(log, "Éléments identifiables examinés :", len(ids))
        _report(log, "Éléments marqués P0-10 lus :", matched)
        _report(log, "Largeurs différentes de 100.0 :", different)
        if matched == 0:
            raise RuntimeError("Aucun élément identifiable marqué P0-10; fichier ou visibilité à vérifier.")
        _report(log, "Comparer les IDs et marqueurs au journal de l'essai; aucune mesure de performance.")
        completed = True
    finally:
        try:
            if not completed and sys.exc_info()[0] is not None:
                log.error("Erreur Python pendant le diagnostic P0-10", exc_info=True)
            _report(log, "=" * 72)
            _report(log, "<<< FIN CADIA PHASE 0 / P0-10 - DIAGNOSTIC LARGEURS")
            _report(log, "=" * 72)
        finally:
            log.removeHandler(handler)
            handler.close()


if __name__ == "__main__":
    main()
