"""P0-10: inspect exact widths of existing marked test elements."""

import logging
import sys
from pathlib import Path

CONFIRMATION = ""
REQUIRED_CONFIRMATION = "LECTURE_SEULE_P0_10"
MODE = "DIAGNOSTIC"
MARKER_PREFIX = "cadia:CADIA_TEST:P0-10:"
WIDTH_TOLERANCE_MM = 0.01


class _FileHandler(logging.FileHandler):
    def handleError(self, record):
        raise


def _report(log, *parts):
    message = " ".join(str(part) for part in parts)
    print(message, flush=True)
    log.info("%s", message)


def _measure(log, entries, original_ids):
    import math
    import re
    from time import perf_counter

    import attribute_controller
    import element_controller
    import geometry_controller

    by_index = {}
    tokens = set()
    for element_id, marker in entries:
        match = re.fullmatch(r"([0-9a-f]{32}):([1-9][0-9]*)", marker[len(MARKER_PREFIX):])
        if match is None:
            raise RuntimeError("Marqueur P0-10 inattendu; mesure refusée.")
        token, index_text = match.groups()
        index = int(index_text)
        if index in by_index:
            raise RuntimeError("Indice de marqueur P0-10 répété; mesure refusée.")
        tokens.add(token)
        by_index[index] = (element_id, marker)
    if len(tokens) != 1 or set(by_index) != set(range(1, 101)):
        raise RuntimeError("Un seul groupe complet de 100 marqueurs P0-10 est requis.")
    if len({element_id for element_id, _ in by_index.values()}) != 100:
        raise RuntimeError("IDs de marqueurs P0-10 répétés; mesure refusée.")
    if len(original_ids) != 100 or set(original_ids) != {element_id for element_id, _ in by_index.values()}:
        raise RuntimeError("Le fichier doit contenir exactement les 100 éléments identifiables marqués.")

    ordered_ids = [by_index[index][0] for index in range(1, 101)]
    started = perf_counter()
    widths = [geometry_controller.get_width(element_id) for element_id in ordered_ids]
    read_ms = (perf_counter() - started) * 1000.0
    _report(log, "Temps brut des 100 lectures de largeur, boucle Python comprise (ms) :", round(read_ms, 3))
    for element_id, width in zip(ordered_ids, widths):
        if not math.isfinite(width) or abs(width - 100.0) > WIDTH_TOLERANCE_MM:
            _report(log, "Largeur hors tolérance ou non finie, ID :", element_id, "| valeur :", repr(width))
            raise RuntimeError("Lecture de largeur non validée; recherche non lancée.")
    _report(log, "Largeurs validées :", len(widths), "| tolérance d'essai (mm) :", WIDTH_TOLERANCE_MM)
    _report(log, "Écart maximal à 100 mm :", repr(max(abs(width - 100.0) for width in widths)))

    target_id, target_marker = by_index[100]
    started = perf_counter()
    all_ids = element_controller.get_all_identifiable_element_ids()
    found = [
        element_id for element_id in all_ids
        if attribute_controller.get_user_attribute(element_id, 2) == target_marker
    ]
    search_ms = (perf_counter() - started) * 1000.0
    if len(all_ids) != len(original_ids) or set(all_ids) != set(original_ids) or found != [target_id]:
        raise RuntimeError("Liste d'IDs ou correspondance du marqueur inattendue; mesure non validée.")
    _report(log, "Éléments examinés pour la recherche :", len(all_ids))
    _report(log, "Correspondances exactes du marqueur :", len(found), "| ID :", target_id)
    _report(log, "Temps de recherche par marqueur, liste et boucle comprises (ms) :", round(search_ms, 3))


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
        if MODE not in ("DIAGNOSTIC", "MESURE"):
            raise ValueError("MODE doit être DIAGNOSTIC ou MESURE.")

        import attribute_controller
        import element_controller
        import geometry_controller

        _report(log, "Lecture seule : aucune création, modification ou suppression de pièce.")
        _report(log, "Les éléments masqués définitivement peuvent être exclus de la liste identifiable.")
        ids = element_controller.get_all_identifiable_element_ids()
        entries = []
        different = 0
        for element_id in ids:
            marker = attribute_controller.get_user_attribute(element_id, 2)
            if not marker.startswith(MARKER_PREFIX):
                continue
            width = geometry_controller.get_width(element_id)
            entries.append((element_id, marker))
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
        _report(log, "Éléments marqués P0-10 lus :", len(entries))
        _report(log, "Largeurs différentes de 100.0 :", different)
        if not entries:
            raise RuntimeError("Aucun élément identifiable marqué P0-10; fichier ou visibilité à vérifier.")
        _report(log, "Comparer les IDs et marqueurs au journal de l'essai.")
        if MODE == "MESURE":
            _measure(log, entries, ids)
        else:
            _report(log, "Aucune mesure de performance.")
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
