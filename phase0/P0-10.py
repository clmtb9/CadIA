"""P0-10: measure 100 marked test beams without automatic deletion."""

import logging
import sys
from pathlib import Path

CONFIRMATION = ""
REQUIRED_CONFIRMATION = "FICHIER_TEST_VIDE_ET_SAUVEGARDE"
BEAM_COUNT = 100


class _FileHandler(logging.FileHandler):
    def handleError(self, record):
        raise


def _report(log, *parts):
    message = " ".join(str(part) for part in parts)
    print(message, flush=True)
    log.info("%s", message)


def _with_test_log(title):
    def decorate(function):
        def run():
            log = logging.Logger("CadIA.P0-10", logging.DEBUG)
            handler = _FileHandler(Path(__file__).resolve().parent / "P0-10.log", encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            log.addHandler(handler)
            completed = False
            try:
                _report(log, "=" * 72)
                _report(log, ">>>", title)
                _report(log, "=" * 72)
                result = function(log)
                completed = True
                return result
            finally:
                try:
                    if not completed and sys.exc_info()[0] is not None:
                        log.error("Erreur Python pendant P0-10", exc_info=True)
                    _report(log, "=" * 72)
                    _report(log, "<<< FIN", title)
                    _report(log, "=" * 72)
                finally:
                    log.removeHandler(handler)
                    handler.close()

        return run

    return decorate


@_with_test_log("CADIA PHASE 0 / P0-10 - PERFORMANCE")
def main(log):
    if CONFIRMATION != REQUIRED_CONFIRMATION:
        _report(log, "BLOQUÉ: fichier de test vide et sauvegarde séparée non confirmés.")
        return

    import secrets
    from time import perf_counter

    import attribute_controller
    import cadwork
    import element_controller
    import geometry_controller

    if element_controller.get_all_identifiable_element_ids():
        raise ValueError("Des éléments identifiables existent; essai refusé.")
    _report(log, "Aucun élément identifiable trouvé; vérifiez aussi les éléments masqués dans Cadwork.")
    _report(log, "En cas d'erreur, ne relancez pas : des pièces, éventuellement non marquées, peuvent exister.")
    _report(log, "Aucune suppression automatique ne sera effectuée.")
    prefix = "cadia:CADIA_TEST:P0-10:" + secrets.token_hex(16) + ":"
    created_ids = []
    markers = {}
    create_seconds = 0.0
    total_started = perf_counter()
    try:
        for index in range(BEAM_COUNT):
            y = float(index * 500)
            points = (
                cadwork.point_3d(0.0, y, 0.0),
                cadwork.point_3d(1000.0, y, 0.0),
                cadwork.point_3d(0.0, y, 500.0),
            )
            create_started = perf_counter()
            result = element_controller.create_rectangular_beam_points(
                100.0, 200.0, points[0], points[1], points[2]
            )
            create_seconds += perf_counter() - create_started
            _report(log, "Création {} : retour {!r}".format(index + 1, result))
            if type(result) is not int or result <= 0 or result in created_ids:
                raise RuntimeError("ID de création invalide ou répété; état incertain.")
            created_ids.append(result)
            current_ids = element_controller.get_all_identifiable_element_ids()
            if len(current_ids) != len(created_ids) or set(current_ids) != set(created_ids):
                raise RuntimeError("Éléments identifiables inattendus après création; arrêt.")
            if attribute_controller.get_user_attribute(result, 2) != "":
                raise RuntimeError("Attribut 2 non vide; arrêt sans écrasement.")
            marker = prefix + str(index + 1)
            attribute_controller.set_user_attribute([result], 2, marker)
            if attribute_controller.get_user_attribute(result, 2) != marker:
                raise RuntimeError("Marqueur non confirmé; arrêt.")
            markers[result] = marker
        create_total_seconds = perf_counter() - total_started
        _report(log, "Créations confirmées :", len(created_ids))
        _report(log, "Temps cumulé des appels de création seuls (ms) :", round(create_seconds * 1000.0, 3))
        _report(log, "Temps total création, contrôles et marquage (ms) :", round(create_total_seconds * 1000.0, 3))

        read_started = perf_counter()
        widths = [geometry_controller.get_width(element_id) for element_id in created_ids]
        read_seconds = perf_counter() - read_started
        if any(width != 100.0 for width in widths):
            raise RuntimeError("Largeurs relues inattendues; mesure non validée.")
        _report(log, "Largeurs relues sur éléments distincts :", len(widths))
        _report(log, "Temps lecture des largeurs (ms) :", round(read_seconds * 1000.0, 3))

        target_id = created_ids[-1]
        target_marker = markers[target_id]
        search_started = perf_counter()
        all_ids = element_controller.get_all_identifiable_element_ids()
        found = [
            element_id for element_id in all_ids
            if attribute_controller.get_user_attribute(element_id, 2) == target_marker
        ]
        search_seconds = perf_counter() - search_started
        if len(all_ids) != len(created_ids) or set(all_ids) != set(created_ids) or found != [target_id]:
            raise RuntimeError("Éléments ou marqueurs retrouvés inattendus; mesure non validée.")
        _report(log, "Éléments examinés pour la recherche :", len(all_ids))
        _report(log, "Correspondances du marqueur :", len(found))
        _report(log, "Temps de recherche par marqueur (ms) :", round(search_seconds * 1000.0, 3))
        _report(log, "Lecture de 1000 éléments distincts : non mesurée.")
    finally:
        _report(log, "IDs de création enregistrés avant arrêt :", len(created_ids))
        _report(log, "Marqueurs confirmés avant arrêt :", len(markers))
        _report(log, "Aucune suppression automatique n'a été effectuée.")


if __name__ == "__main__":
    main()
