"""P0-08: test local loopback and a temporary file queue; no external network access."""

import json
import math
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


MESSAGE = b"CADIA_P0_08_LOCAL_TEST"
ACK = b"CADIA_P0_08_ACK"
ESSAI = "LOCAL"
PYTHON_EXTERNE = ""
ATTENTE_SECONDES = 0
DOSSIER_FICHIER = ""
CONFIRMATION_CREATION = ""
CONFIRMATION_SUPPRESSION = ""
ID_SUPPRESSION_AUTORISE = 0
ETAPES_THREAD = ("demarre", "apres_1s", "apres_3s", "apres_6s")


def _receive_exact(connection, length):
    received = bytearray()
    while len(received) < length:
        chunk = connection.recv(length - len(received))
        if not chunk:
            raise ConnectionError("Connexion locale fermée avant réception du message complet.")
        received.extend(chunk)
    return bytes(received)


def _with_test_log(title):
    def decorate(function):
        def run():
            print()
            print("=" * 72)
            print()
            print(">>> {}".format(title))
            print("=" * 72)
            try:
                return function()
            finally:
                print()
                print("=" * 72)
                print()
                print("<<< FIN {}".format(title))
                print("=" * 72)

        return run

    return decorate


def _external_client(port, token, delay):
    if delay not in (0, 5):
        raise ValueError("Durée d'attente invalide.")
    if delay:
        time.sleep(delay)
    with socket.create_connection(("127.0.0.1", port), timeout=3.0) as connection:
        connection.sendall(token.encode("ascii"))
        if _receive_exact(connection, len(ACK)) != ACK:
            raise RuntimeError("Réponse du test interprocessus invalide.")


def _thread_worker(result_path, started):
    result_path.write_text("DÉMARRÉ : fin du fil non confirmée.\n", encoding="utf-8")
    started.set()
    time.sleep(5)
    result_path.write_text("TERMINÉ : attente de 5 secondes dans le fil séparé.\n", encoding="utf-8")


def _test_thread():
    descriptor, filename = tempfile.mkstemp(prefix="cadia_p0_08_thread_", suffix=".txt")
    with os.fdopen(descriptor, "w", encoding="utf-8") as result:
        result.write("EN ATTENTE : démarrage du fil non confirmé.\n")
    result_path = Path(filename)
    started = threading.Event()
    worker = threading.Thread(target=_thread_worker, args=(result_path, started), daemon=True)
    worker.start()
    if started.wait(timeout=2):
        print("Démarrage du fil confirmé : essayez de faire pivoter la vue pendant 5 secondes.")
    else:
        print("ATTENTION : démarrage du fil non confirmé après 2 secondes ; consultez la console.")
    print("Après 5 secondes, ouvrez ce fichier de résultat :", result_path)
    print("Ne fermez pas Cadwork avant la fin de l'essai.")
    print("DÉMARRÉ ne confirme pas la fin : le fil peut avoir été interrompu ou échoué.")
    print("Aucun contrôleur Cadwork ni transport entre processus n'est testé.")


def _read_file_request(directory, test_name="CADIA_P0_08_FICHIER", filename="demande.json"):
    request = json.loads((directory / filename).read_text(encoding="utf-8"))
    if not isinstance(request, dict) or set(request) != {"essai", "identifiant"}:
        raise ValueError("Format de demande invalide.")
    identifier = request["identifiant"]
    if (
        request["essai"] != test_name
        or not isinstance(identifier, str)
        or len(identifier) != 32
        or any(character not in "0123456789abcdef" for character in identifier)
    ):
        raise ValueError("Contenu de demande invalide.")
    return identifier


def _prepare_file_test(test_name="CADIA_P0_08_FICHIER"):
    directory = Path(tempfile.mkdtemp(prefix="cadia_p0_08_fichier_"))
    request = {"essai": test_name, "identifiant": secrets.token_hex(16)}
    with (directory / "demande.json").open("x", encoding="utf-8") as file:
        json.dump(request, file)
    print("Dossier de l'essai :", directory)
    print("Identifiant de l'essai :", request["identifiant"])
    print("Processus externe de préparation (PID) :", os.getpid())
    return directory


def _thread_diagnostic_worker(directory, first_step=None):
    for stage, delay in zip(ETAPES_THREAD, (0, 1, 2, 3)):
        if delay:
            time.sleep(delay)
        with (directory / stage).open("x", encoding="utf-8"):
            pass
        if stage == "apres_1s" and first_step is not None:
            first_step.set()


def _test_thread_diagnostic(wait_first_step=False):
    if not DOSSIER_FICHIER or not Path(DOSSIER_FICHIER).is_dir():
        raise ValueError("Dossier du diagnostic de fil absent ou invalide.")
    directory = Path(DOSSIER_FICHIER)
    _read_file_request(directory, "CADIA_P0_08_DIAGNOSTIC_THREAD")
    if any((directory / stage).exists() for stage in ETAPES_THREAD):
        raise FileExistsError("Un diagnostic existe déjà dans ce dossier.")
    first_step = threading.Event() if wait_first_step else None
    worker = threading.Thread(target=_thread_diagnostic_worker, args=(directory, first_step), daemon=True)
    worker.start()
    print("Fil lancé; sa progression est observée par le processus externe.")
    if first_step is not None:
        print("Essai témoin : essayez de tourner la vue pendant l'attente de 2 secondes "
              "au maximum; elle peut se figer.", flush=True)
        if first_step.wait(timeout=2):
            print("Étape après 1 seconde confirmée pendant que le plugin était actif.")
        else:
            print("Étape après 1 seconde non confirmée pendant l'attente de 2 secondes.")
    print("Tournez la vue et laissez Cadwork ouvert pendant l'observation.")
    print("Aucun contrôleur Cadwork ni transport automatique n'est testé.")


def _inspect_loaded_events(modules):
    candidates = []
    keywords = ("event", "subscribe", "subscription", "callback", "listener", "timer")
    for module_name, module in sorted(tuple(modules.items())):
        short_name = module_name.rsplit(".", 1)[-1]
        if module is None or not (short_name == "cadwork" or short_name.endswith("_controller")):
            continue
        matching_module = any(keyword in short_name.lower() for keyword in keywords)
        if matching_module:
            candidates.append((module_name, None))
        for name in dir(module):
            if not name.startswith("_") and (
                matching_module or any(keyword in name.lower() for keyword in keywords)
            ):
                candidates.append((module_name, name))
    return candidates


def _test_inspect_events():
    candidates = _inspect_loaded_events(sys.modules)
    if candidates:
        for module_name, name in candidates:
            label = "{}.{}".format(module_name, name) if name else module_name
            print("Nom candidat non vérifié :", label)
    else:
        print("Aucun nom candidat dans les modules Cadwork déjà chargés.")
    print("Aucun module ou contrôleur Cadwork n'a été importé ni appelé par cette inspection.")
    print("Absence de nom ne prouve pas l'absence de mécanisme; documentation et tests nécessaires.")


def _test_tk_loop():
    import tkinter

    root = tkinter.Tk()
    root.title("CadIA P0-08 - essai de fenêtre")
    root.geometry("360x120")
    tkinter.Label(
        root, text="Essai de 3 secondes.\nEssayez de tourner la vue Cadwork.",
        padx=12, pady=12,
    ).pack()
    outcome = {"closed": "non confirme"}

    def close_from_timer():
        outcome["closed"] = "minuteur"
        root.destroy()

    def close_from_user():
        outcome["closed"] = "utilisateur"
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close_from_user)
    root.after(3000, close_from_timer)
    print("Fenêtre ouverte : essayez de tourner la vue; fermeture prévue après 3 secondes.", flush=True)
    started = time.monotonic()
    root.mainloop()
    print("Fin de la fenêtre :", outcome["closed"])
    print("Durée de la boucle (secondes) :", round(time.monotonic() - started, 3))
    print("Aucun contrôleur Cadwork, transport automatique ou autre fil n'est testé.")


def _prepare_auto_test(test_name="CADIA_P0_08_AUTO"):
    directory = Path(tempfile.mkdtemp(prefix="cadia_p0_08_auto_"))
    request = {"essai": test_name, "identifiant": secrets.token_hex(16)}
    with (directory / "configuration.json").open("x", encoding="utf-8") as file:
        json.dump(request, file)
    print("Dossier de l'essai :", directory)
    print("Identifiant de l'essai :", request["identifiant"])
    print("Processus externe (PID) :", os.getpid())
    return directory


def _auto_test_name(read_piece, repetitions, create_piece=False, delete_piece=False, dialog_test=False):
    if dialog_test and not read_piece and not create_piece and not delete_piece and repetitions == 1:
        return "CADIA_P0_08_AUTO_DIALOGUE"
    if dialog_test:
        raise ValueError("Configuration de dialogue automatique invalide.")
    if delete_piece and not read_piece and not create_piece and repetitions == 1:
        return "CADIA_P0_08_SUPPRESSION"
    if delete_piece:
        raise ValueError("Configuration de suppression automatique invalide.")
    if create_piece and not read_piece and repetitions == 1:
        return "CADIA_P0_08_CREATION"
    if create_piece:
        raise ValueError("Configuration de création automatique invalide.")
    if repetitions == 3 and read_piece:
        return "CADIA_P0_08_AUTO_LECTURES"
    if repetitions == 1:
        return "CADIA_P0_08_AUTO_LECTURE" if read_piece else "CADIA_P0_08_AUTO"
    raise ValueError("Nombre de demandes automatiques invalide.")


def _auto_file_names(index, repetitions):
    suffix = "_{:02d}".format(index) if repetitions > 1 else ""
    return (
        "demande{}.json".format(suffix), "demande{}.prete".format(suffix),
        "reponse{}.json".format(suffix), "reponse{}.prete".format(suffix),
    )


def _test_tk_auto(read_piece=False, repetitions=1, create_piece=False, delete_piece=False, dialog_test=False):
    if create_piece and CONFIRMATION_CREATION != "COPIE_VIDE_ET_SAUVEGARDEE":
        raise ValueError("Création bloquée : fichier de test vide et sauvegarde non confirmés.")
    if delete_piece and CONFIRMATION_SUPPRESSION != "SUPPRIMER_PIECE_TEST_CONFIRME":
        raise ValueError("Suppression bloquée : confirmation distincte absente.")
    if not DOSSIER_FICHIER or not Path(DOSSIER_FICHIER).is_dir():
        raise ValueError("Dossier de l'essai automatique absent ou invalide.")
    directory = Path(DOSSIER_FICHIER)
    test_name = _auto_test_name(read_piece, repetitions, create_piece, delete_piece, dialog_test)
    if delete_piece:
        delete_request = _read_delete_request(directory, "configuration.json")
        if type(ID_SUPPRESSION_AUTORISE) is not int or ID_SUPPRESSION_AUTORISE != delete_request["element_id"]:
            raise ValueError("ID de suppression différent de l'ID autorisé.")
        identifier = delete_request["identifiant"]
    else:
        identifier = _read_file_request(directory, test_name, "configuration.json")
    names = ["plugin.pret"]
    for index in range(1, repetitions + 1):
        names.extend(_auto_file_names(index, repetitions))
    if any((directory / name).exists() for name in names):
        raise FileExistsError("L'essai automatique a déjà commencé ou contient une réponse.")
    import tkinter

    plugin_thread = threading.get_ident()
    root = tkinter.Tk()
    outcome = {"closed": "non confirme", "count": 0, "last_read": None, "error": None}

    def close_window(reason):
        outcome["closed"] = reason
        root.quit()

    def check_request():
        try:
            index = outcome["count"] + 1
            request_file, request_ready, response_file, response_ready = _auto_file_names(index, repetitions)
            if not (directory / request_ready).exists():
                root.after(200, check_request)
                return
            if delete_piece:
                if _read_delete_request(directory, request_file) != delete_request:
                    raise ValueError("La demande automatique ne correspond pas à la configuration.")
            elif _read_file_request(directory, test_name, request_file) != identifier:
                raise ValueError("La demande automatique ne correspond pas à la configuration.")
            if delete_piece:
                if threading.get_ident() != plugin_thread:
                    raise RuntimeError("La suppression n'est pas exécutée dans le fil du plugin.")
                print("Début de la suppression automatique; ne manipulez pas la vue.", flush=True)
                _test_file_delete(delete_request)
                outcome["count"] += 1
                print("Suppression automatique terminée; vous pouvez tourner la vue.", flush=True)
                return
            if create_piece:
                if threading.get_ident() != plugin_thread:
                    raise RuntimeError("La création n'est pas exécutée dans le fil du plugin.")
                print("Début de la création automatique; ne manipulez pas la vue.", flush=True)
                _test_file_create()
                outcome["count"] += 1
                print("Création automatique terminée; vous pouvez tourner la vue.", flush=True)
                return
            response = {"essai": test_name, "identifiant": identifier, "reponse": "RECU"}
            if read_piece:
                if threading.get_ident() != plugin_thread:
                    raise RuntimeError("La lecture n'est pas exécutée dans le fil du plugin.")
                print("Début de la lecture automatique; ne manipulez pas la vue.", flush=True)
                element_id, dimensions = _read_selected_dimensions()
                current_read = (element_id, dimensions)
                if outcome["last_read"] is not None and current_read != outcome["last_read"]:
                    raise ValueError("Pièce ou dimensions modifiées entre les lectures; arrêt.")
                outcome["last_read"] = current_read
                response.update(element_id=element_id, dimensions_mm=dimensions)
                if repetitions > 1:
                    print("Lecture {} sur {} terminée :".format(index, repetitions),
                          element_id, dimensions, flush=True)
                else:
                    print("Lecture automatique terminée :", element_id, dimensions, flush=True)
            with (directory / response_file).open("x", encoding="utf-8") as file:
                json.dump(response, file)
            with (directory / response_ready).open("x", encoding="utf-8"):
                pass
            outcome["count"] += 1
            print("Demande automatique lue et réponse écrite pendant la fenêtre.", flush=True)
            if outcome["count"] < repetitions:
                root.after(200, check_request)
            elif repetitions > 1:
                print("Les 3 lectures sont terminées; vous pouvez tourner la vue.", flush=True)
        except (OSError, ValueError, RuntimeError, TypeError) as error:
            outcome["error"] = error
            close_window("erreur")

    try:
        root.title("CadIA P0-08 - échange automatique")
        root.geometry("360x120")
        if dialog_test:
            instructions = "Ouvrez « Enregistrer sous » dans Cadwork,\npuis attendez les instructions."
        elif delete_piece:
            instructions = "Attendez la fin de la suppression dans la console,\npuis essayez de tourner la vue."
        elif create_piece:
            instructions = "Attendez la fin de la création dans la console,\npuis essayez de tourner la vue."
        elif read_piece:
            instructions = "Attendez la fin des lectures dans la console,\npuis essayez de tourner la vue."
        else:
            instructions = "Essai automatique de 8 secondes.\nEssayez de tourner la vue Cadwork."
        tkinter.Label(root, text=instructions, padx=12, pady=12).pack()
        root.protocol("WM_DELETE_WINDOW", lambda: close_window("utilisateur"))
        root.after(200, check_request)
        duration = 120000 if dialog_test else 15000 if repetitions > 1 or create_piece or delete_piece else 8000
        root.after(duration,
                   lambda: close_window("minuteur"))
        with (directory / "plugin.pret").open("x", encoding="utf-8"):
            pass
        if dialog_test:
            print("Fenêtre prête : ouvrez la boîte Enregistrer sous.", flush=True)
        elif delete_piece:
            print("Fenêtre prête : attendez la fin de la suppression avant de tourner la vue.", flush=True)
        elif create_piece:
            print("Fenêtre prête : attendez la fin de la création avant de tourner la vue.", flush=True)
        elif repetitions > 1:
            print("Fenêtre prête : attendez la fin des 3 lectures avant de tourner la vue.", flush=True)
        elif read_piece:
            print("Fenêtre prête : attendez la fin de la lecture avant de tourner la vue.", flush=True)
        else:
            print("Fenêtre prête : attente automatique; essayez de tourner la vue.", flush=True)
        started = time.monotonic()
        root.mainloop()
        print("Fin de la fenêtre :", outcome["closed"])
        print("Durée de la boucle (secondes) :", round(time.monotonic() - started, 3))
    finally:
        root.destroy()
    if outcome["error"] is not None:
        raise outcome["error"]
    if outcome["count"] != repetitions:
        raise TimeoutError("Demandes automatiques incomplètes avant la fin de la fenêtre.")
    if delete_piece:
        print("Suppression dans le fil du plugin; aucun code reçu n'a été exécuté.")
    elif create_piece:
        print("Création dans le fil du plugin; aucun code reçu n'a été exécuté.")
    elif read_piece:
        print("Lecture seule dans le fil du plugin; aucun code reçu n'a été exécuté.")
    else:
        print("Aucun contrôleur Cadwork, autre fil ou code reçu n'a été exécuté.")
    print("La réponse doit être vérifiée par le processus externe.")


def _wait_for_tk_auto(
    directory, start_timeout=900, response_timeout=30, read_piece=False, repetitions=1, create_piece=False,
    delete_piece=False, dialog_test=False,
):
    test_name = _auto_test_name(read_piece, repetitions, create_piece, delete_piece, dialog_test)
    if delete_piece:
        delete_request = _read_delete_request(directory, "configuration.json")
        identifier = delete_request["identifiant"]
    else:
        identifier = _read_file_request(directory, test_name, "configuration.json")
    names = ["plugin.pret"]
    if dialog_test:
        names.extend(("dialogue.confirme", "observation.terminee"))
    for index in range(1, repetitions + 1):
        names.extend(_auto_file_names(index, repetitions))
    if any((directory / name).exists() for name in names):
        raise FileExistsError("L'essai automatique a déjà commencé.")
    print("Attente du plugin : 15 minutes au maximum.", flush=True)
    deadline = time.monotonic() + start_timeout
    while not (directory / "plugin.pret").exists():
        if time.monotonic() >= deadline:
            raise TimeoutError("Plugin non détecté avant le délai.")
        time.sleep(0.1)
    if dialog_test:
        print("Plugin prêt; attente de confirmation que la boîte est ouverte.", flush=True)
        deadline = time.monotonic() + 110
        while not (directory / "dialogue.confirme").exists():
            if time.monotonic() >= deadline:
                raise TimeoutError("Boîte de dialogue non confirmée avant le délai.")
            time.sleep(0.1)
    previous_read = None
    for index in range(1, repetitions + 1):
        request_file, request_ready, response_file, response_ready = _auto_file_names(index, repetitions)
        request = delete_request if delete_piece else {"essai": test_name, "identifiant": identifier}
        started = time.monotonic()
        with (directory / request_file).open("x", encoding="utf-8") as file:
            json.dump(request, file)
        with (directory / request_ready).open("x", encoding="utf-8"):
            pass
        print("Demande déposée après préparation du plugin :", index, flush=True)
        deadline = time.monotonic() + response_timeout
        if dialog_test:
            observation_deadline = time.monotonic() + 5
            observed = False
            while time.monotonic() < observation_deadline:
                if (directory / response_ready).exists():
                    observed = True
                    break
                time.sleep(0.1)
            observation = "reponse" if observed else "aucune_reponse_5s"
            with (directory / "observation.terminee").open("x", encoding="utf-8") as file:
                file.write(observation)
            print("Observation de la boîte :", observation, flush=True)
        while not (directory / response_ready).exists():
            if time.monotonic() >= deadline:
                raise TimeoutError("Aucune réponse automatique complète avant le délai.")
            time.sleep(0.1)
        if create_piece or delete_piece:
            if (directory / response_ready).read_text(encoding="utf-8") != identifier:
                raise ValueError("Confirmation de modification automatique invalide.")
            if delete_piece:
                _verify_file_delete(directory)
            else:
                _verify_file_create(directory)
            print("Temps externe depuis le dépôt de la demande (ms) :",
                  round((time.monotonic() - started) * 1000, 3))
            continue
        response = json.loads((directory / response_file).read_text(encoding="utf-8"))
        expected_keys = {"essai", "identifiant", "reponse"}
        if read_piece:
            expected_keys.update(("element_id", "dimensions_mm"))
        if (not isinstance(response, dict) or set(response) != expected_keys
                or response["essai"] != test_name or response["identifiant"] != identifier
                or response["reponse"] != "RECU"):
            raise ValueError("Réponse automatique invalide ou différente de la demande.")
        if read_piece:
            _validate_element_dimensions(response["element_id"], response["dimensions_mm"])
            current_read = (response["element_id"], response["dimensions_mm"])
            if previous_read is not None and current_read != previous_read:
                raise ValueError("Pièce ou dimensions différentes entre les réponses.")
            previous_read = current_read
            print("ID pièce :", response["element_id"], "; dimensions en mm :", response["dimensions_mm"])
            print("Comparez les dimensions aux propriétés affichées dans Cadwork.")
        print("Réponse automatique vérifiée pour l'identifiant :", identifier)
        print("Temps externe depuis le dépôt de la demande (ms) :", round((time.monotonic() - started) * 1000, 3))
        if index < repetitions:
            time.sleep(1)
    if create_piece or delete_piece:
        print("Un seul essai; sûreté générale et sécurité du transport non vérifiées.")
    elif read_piece:
        print("{} lecture(s); sûreté générale et sécurité du transport non vérifiées.".format(repetitions))
    else:
        print("Un seul essai; contrôleurs Cadwork et sécurité du transport non vérifiés.")


def _wait_for_thread_diagnostic(directory, start_timeout=900, observation_timeout=10):
    _read_file_request(directory, "CADIA_P0_08_DIAGNOSTIC_THREAD")
    if any((directory / stage).exists() for stage in ETAPES_THREAD):
        raise FileExistsError("Un diagnostic existe déjà avant le début de l'attente.")
    print("Attente du démarrage : 15 minutes au maximum.", flush=True)
    start_deadline = time.monotonic() + start_timeout
    while not (directory / ETAPES_THREAD[0]).exists():
        if time.monotonic() >= start_deadline:
            raise TimeoutError("Démarrage du fil non observé avant le délai.")
        time.sleep(0.1)
    started = time.monotonic()
    observed = set()
    deadline = started + observation_timeout
    while True:
        for stage in ETAPES_THREAD:
            if stage not in observed and (directory / stage).exists():
                observed.add(stage)
                print("Étape observée : {} ({:.1f} s après détection du démarrage)".format(
                    stage, time.monotonic() - started
                ), flush=True)
        if len(observed) == len(ETAPES_THREAD) or time.monotonic() >= deadline:
            break
        time.sleep(0.1)
    missing = [stage for stage in ETAPES_THREAD if stage not in observed]
    if missing:
        print("Étapes non observées avant la fin de l'attente :", ", ".join(missing))
        print("Cause inconnue : interruption, erreur ou retard restent possibles.")
    else:
        print("Toutes les étapes du fil ont été observées.")
    print("Ce résultat ne prouve ni transport automatique ni sûreté des contrôleurs Cadwork.")


def _test_file():
    if not DOSSIER_FICHIER or not Path(DOSSIER_FICHIER).is_dir():
        raise ValueError("Dossier de l'essai fichier absent ou invalide.")
    directory = Path(DOSSIER_FICHIER)
    started = time.perf_counter()
    identifier = _read_file_request(directory)
    response = {"essai": "CADIA_P0_08_FICHIER", "identifiant": identifier, "reponse": "RECU"}
    with (directory / "reponse.json").open("x", encoding="utf-8") as file:
        json.dump(response, file)
    print("Demande lue, réponse écrite; identifiant :", identifier)
    print("Processus Cadwork ou lanceur (PID) :", os.getpid())
    print("Durée lecture et écriture (ms) :", round((time.perf_counter() - started) * 1000, 3))
    print("Réponse à vérifier séparément par le processus externe.")
    print("Aucun contrôleur Cadwork, fil séparé ou transport automatique n'est testé.")


def _verify_file_test(directory):
    identifier = _read_file_request(directory)
    response = json.loads((directory / "reponse.json").read_text(encoding="utf-8"))
    if response != {"essai": "CADIA_P0_08_FICHIER", "identifiant": identifier, "reponse": "RECU"}:
        raise ValueError("Réponse absente, invalide ou différente de la demande.")
    print("Réponse vérifiée pour l'identifiant :", identifier)
    print("Processus externe de vérification (PID) :", os.getpid())


def _validate_element_dimensions(element_id, dimensions, message="Identifiant ou dimensions de la réponse invalides."):
    if (type(element_id) is not int or element_id <= 0 or not isinstance(dimensions, dict)
            or set(dimensions) != {"largeur", "hauteur", "longueur"}
            or any(type(value) not in (int, float) or not math.isfinite(value) or value <= 0
                   for value in dimensions.values())):
        raise ValueError(message)


def _read_selected_dimensions():
    import element_controller
    import geometry_controller

    ids = element_controller.get_active_identifiable_element_ids()
    if len(ids) != 1:
        raise ValueError("Sélectionnez exactement une pièce de test.")
    element_id = ids[0]
    if type(element_id) is not int or element_id <= 0:
        raise ValueError("Identifiant de pièce invalide.")
    dimensions = {
        "largeur": geometry_controller.get_width(element_id),
        "hauteur": geometry_controller.get_height(element_id),
        "longueur": geometry_controller.get_length(element_id),
    }
    _validate_element_dimensions(element_id, dimensions, "Dimensions invalides ou nulles : lecture non confirmée.")
    return element_id, dimensions


def _test_file_read():
    if not DOSSIER_FICHIER or not Path(DOSSIER_FICHIER).is_dir():
        raise ValueError("Dossier de l'essai fichier absent ou invalide.")
    directory = Path(DOSSIER_FICHIER)
    test_name = "CADIA_P0_08_LECTURE"
    identifier = _read_file_request(directory, test_name)
    element_id, dimensions = _read_selected_dimensions()
    response = {
        "essai": test_name, "identifiant": identifier, "element_id": element_id,
        "dimensions_mm": dimensions,
    }
    with (directory / "reponse.json").open("x", encoding="utf-8") as file:
        json.dump(response, file, allow_nan=False)
    with (directory / "reponse.prete").open("x", encoding="utf-8") as file:
        file.write(identifier)
    print("Demande lue, réponse écrite; identifiant :", identifier)
    print("Processus Cadwork ou lanceur (PID) :", os.getpid())
    print("ID pièce :", element_id)
    print("Dimensions lues en mm (largeur, hauteur, longueur) :",
          dimensions["largeur"], dimensions["hauteur"], dimensions["longueur"])
    print("Lecture seule; réponse à vérifier séparément et dimensions à comparer dans Cadwork.")
    print("Aucun fil séparé ni transport automatique n'est testé.")


def _verify_file_read(directory):
    test_name = "CADIA_P0_08_LECTURE"
    identifier = _read_file_request(directory, test_name)
    response = json.loads((directory / "reponse.json").read_text(encoding="utf-8"))
    if not isinstance(response, dict) or set(response) != {
        "essai", "identifiant", "element_id", "dimensions_mm"
    } or response["essai"] != test_name or response["identifiant"] != identifier:
        raise ValueError("Réponse invalide ou différente de la demande.")
    element_id = response["element_id"]
    dimensions = response["dimensions_mm"]
    _validate_element_dimensions(element_id, dimensions)
    print("Réponse vérifiée pour l'identifiant :", identifier)
    print("Processus externe de vérification (PID) :", os.getpid())
    print("ID pièce :", element_id, "; dimensions en mm :", dimensions)
    print("La conformité des dimensions doit être comparée aux propriétés Cadwork.")


def _test_file_create():
    if CONFIRMATION_CREATION != "COPIE_VIDE_ET_SAUVEGARDEE":
        raise ValueError("Création bloquée : fichier de test vide et sauvegarde non confirmés.")
    if not DOSSIER_FICHIER or not Path(DOSSIER_FICHIER).is_dir():
        raise ValueError("Dossier de la demande de création absent ou invalide.")
    directory = Path(DOSSIER_FICHIER)
    test_name = "CADIA_P0_08_CREATION"
    identifier = _read_file_request(directory, test_name)
    if (directory / "reponse.json").exists() or (directory / "reponse.prete").exists():
        raise FileExistsError("Une réponse existe déjà; création refusée.")
    import attribute_controller
    import cadwork
    import element_controller
    import geometry_controller

    existing_ids = element_controller.get_all_identifiable_element_ids()
    if existing_ids:
        raise ValueError("Des éléments identifiables existent; création refusée.")
    print("Aucun élément identifiable trouvé; les éléments masqués restent à vérifier manuellement.")
    print("En cas d'erreur, ne relancez pas et ne supprimez rien : une pièce peut avoir été créée.")
    with (directory / "creation.demarree").open("x", encoding="utf-8") as file:
        file.write(identifier)
    points = (
        cadwork.point_3d(0.0, 0.0, 0.0),
        cadwork.point_3d(1500.0, 0.0, 0.0),
        cadwork.point_3d(0.0, 0.0, 500.0),
    )
    marker = "cadia:CADIA_TEST:" + identifier
    element_id = element_controller.create_rectangular_beam_points(
        100.0, 200.0, points[0], points[1], points[2]
    )
    print("Résultat brut de la création :", repr(element_id))
    if type(element_id) is not int or element_id <= 0:
        raise RuntimeError("ID de création invalide; état incertain, arrêt sans suppression.")
    if set(element_controller.get_all_identifiable_element_ids()) != {element_id}:
        raise RuntimeError("Éléments inattendus après création; arrêt sans suppression.")
    if attribute_controller.get_user_attribute(element_id, 2) != "":
        raise RuntimeError("Attribut 2 non vide; arrêt sans écrasement ni suppression.")
    attribute_controller.set_user_attribute([element_id], 2, marker)
    if attribute_controller.get_user_attribute(element_id, 2) != marker:
        raise RuntimeError("Marqueur non confirmé; arrêt sans suppression.")
    print("Marqueur relu :", marker)
    dimensions = {
        "largeur": geometry_controller.get_width(element_id),
        "hauteur": geometry_controller.get_height(element_id),
        "longueur": geometry_controller.get_length(element_id),
    }
    if dimensions != {"largeur": 100.0, "hauteur": 200.0, "longueur": 1500.0}:
        raise RuntimeError("Dimensions relues inattendues : {!r}; arrêt sans suppression.".format(dimensions))
    matches = [
        item for item in element_controller.get_all_identifiable_element_ids()
        if attribute_controller.get_user_attribute(item, 2) == marker
    ]
    if matches != [element_id]:
        raise RuntimeError("Recherche du marqueur inattendue : {!r}; arrêt sans suppression.".format(matches))
    response = {
        "essai": test_name, "identifiant": identifier, "element_id": element_id,
        "marqueur": marker, "dimensions_mm": dimensions, "ids_retrouves": matches,
    }
    with (directory / "reponse.json").open("x", encoding="utf-8") as file:
        json.dump(response, file, allow_nan=False)
    with (directory / "reponse.prete").open("x", encoding="utf-8") as file:
        file.write(identifier)
    print("Pièce créée et retrouvée :", element_id, "; dimensions en mm :", dimensions)
    print("Vérifiez la pièce dans Cadwork. Aucune suppression n'a été effectuée.")
    print("La réponse doit être vérifiée par le processus externe.")


def _verify_file_create(directory):
    test_name = "CADIA_P0_08_CREATION"
    identifier = _read_file_request(directory, test_name)
    response = json.loads((directory / "reponse.json").read_text(encoding="utf-8"))
    if not isinstance(response, dict) or set(response) != {
        "essai", "identifiant", "element_id", "marqueur", "dimensions_mm", "ids_retrouves"
    } or response["essai"] != test_name or response["identifiant"] != identifier:
        raise ValueError("Réponse de création invalide ou différente de la demande.")
    element_id = response["element_id"]
    if (type(element_id) is not int or element_id <= 0
            or response["marqueur"] != "cadia:CADIA_TEST:" + identifier
            or response["dimensions_mm"] != {"largeur": 100.0, "hauteur": 200.0, "longueur": 1500.0}
            or response["ids_retrouves"] != [element_id]):
        raise ValueError("ID, marqueur, dimensions ou recherche de la réponse invalides.")
    print("Réponse de création vérifiée pour l'identifiant :", identifier)
    print("ID pièce :", element_id, "; dimensions en mm :", response["dimensions_mm"])
    print("Marqueur retrouvé :", response["marqueur"])
    print("Aucune suppression n'a été effectuée.")


def _read_delete_request(directory, filename="demande.json"):
    request = json.loads((directory / filename).read_text(encoding="utf-8"))
    if not isinstance(request, dict) or set(request) != {
        "essai", "identifiant", "creation", "element_id"
    } or request["essai"] != "CADIA_P0_08_SUPPRESSION":
        raise ValueError("Format de demande de suppression invalide.")
    for key in ("identifiant", "creation"):
        value = request[key]
        if (not isinstance(value, str) or len(value) != 32
                or any(character not in "0123456789abcdef" for character in value)):
            raise ValueError("Identifiant de demande de suppression invalide.")
    if type(request["element_id"]) is not int or request["element_id"] <= 0:
        raise ValueError("ID de pièce à supprimer invalide.")
    return request


def _prepare_delete_test(creation_directory, filename="demande.json", expected_element_id=None):
    creation_id = _read_file_request(creation_directory, "CADIA_P0_08_CREATION")
    if (creation_directory / "reponse.prete").read_text(encoding="utf-8") != creation_id:
        raise ValueError("Confirmation de création invalide.")
    _verify_file_create(creation_directory)
    creation = json.loads((creation_directory / "reponse.json").read_text(encoding="utf-8"))
    if expected_element_id is not None and creation["element_id"] != expected_element_id:
        raise ValueError("La pièce créée ne correspond pas à l'ID autorisé.")
    directory = Path(tempfile.mkdtemp(prefix="cadia_p0_08_suppression_"))
    request = {
        "essai": "CADIA_P0_08_SUPPRESSION", "identifiant": secrets.token_hex(16),
        "creation": creation_id, "element_id": creation["element_id"],
    }
    with (directory / filename).open("x", encoding="utf-8") as file:
        json.dump(request, file)
    print("Dossier de l'essai :", directory)
    print("Identifiant de l'essai :", request["identifiant"])
    print("Pièce à supprimer après autorisation :", request["element_id"])
    print("Processus externe de préparation (PID) :", os.getpid())
    return directory


def _test_file_delete(expected_request=None):
    if CONFIRMATION_SUPPRESSION != "SUPPRIMER_PIECE_TEST_CONFIRME":
        raise ValueError("Suppression bloquée : confirmation distincte absente.")
    if not DOSSIER_FICHIER or not Path(DOSSIER_FICHIER).is_dir():
        raise ValueError("Dossier de la demande de suppression absent ou invalide.")
    directory = Path(DOSSIER_FICHIER)
    request = _read_delete_request(directory)
    if expected_request is not None and request != expected_request:
        raise ValueError("La demande de suppression a changé; suppression refusée.")
    if (directory / "reponse.json").exists() or (directory / "reponse.prete").exists():
        raise FileExistsError("Une réponse existe déjà; suppression refusée.")
    import attribute_controller
    import element_controller
    import geometry_controller

    element_id = request["element_id"]
    marker = "cadia:CADIA_TEST:" + request["creation"]
    if element_controller.get_all_identifiable_element_ids() != [element_id]:
        raise ValueError("Le fichier ne contient pas exactement la pièce identifiable attendue.")
    if element_controller.get_active_identifiable_element_ids() != [element_id]:
        raise ValueError("Sélectionnez uniquement la pièce de test attendue.")
    if attribute_controller.get_user_attribute(element_id, 2) != marker:
        raise ValueError("Marqueur de la pièce différent; suppression refusée.")
    dimensions = (
        geometry_controller.get_width(element_id),
        geometry_controller.get_height(element_id),
        geometry_controller.get_length(element_id),
    )
    if dimensions != (100.0, 200.0, 1500.0):
        raise ValueError("Dimensions différentes de la pièce créée; suppression refusée.")
    print("Suppression demandée pour la seule pièce de test sélectionnée :", element_id, flush=True)
    print("En cas d'erreur, ne relancez pas : l'état de la pièce peut être incertain.", flush=True)
    with (directory / "suppression.demarree").open("x", encoding="utf-8") as file:
        file.write(request["identifiant"])
    element_controller.delete_elements([element_id])
    remaining = element_controller.get_all_identifiable_element_ids()
    if element_id in remaining:
        raise RuntimeError("ID encore identifiable après suppression; état incertain.")
    response = {
        "essai": request["essai"], "identifiant": request["identifiant"],
        "creation": request["creation"], "element_id": element_id,
        "id_absent_des_identifiables": True,
    }
    with (directory / "reponse.json").open("x", encoding="utf-8") as file:
        json.dump(response, file)
    with (directory / "reponse.prete").open("x", encoding="utf-8") as file:
        file.write(request["identifiant"])
    print("ID absent des éléments identifiables après l'appel :", element_id)
    print("Vérifiez visuellement la disparition; les éléments masqués définitivement sont exclus.")


def _verify_file_delete(directory):
    request = _read_delete_request(directory)
    response = json.loads((directory / "reponse.json").read_text(encoding="utf-8"))
    expected = dict(request)
    expected["id_absent_des_identifiables"] = True
    if response != expected or response["id_absent_des_identifiables"] is not True:
        raise ValueError("Réponse de suppression invalide ou différente de la demande.")
    print("Réponse de suppression vérifiée pour l'identifiant :", request["identifiant"])
    print("ID absent des éléments identifiables :", request["element_id"])
    print("La disparition visuelle reste à vérifier dans Cadwork.")


def _read_delete_identifier(directory, test_name):
    if test_name != "CADIA_P0_08_SUPPRESSION":
        raise ValueError("Type de demande de suppression invalide.")
    return _read_delete_request(directory)["identifiant"]


def _wait_for_file_response(directory, test_name, verify, timeout=900, read_request=_read_file_request):
    identifier = read_request(directory, test_name)
    ready = directory / "reponse.prete"
    if ready.exists() or (directory / "reponse.json").exists():
        raise FileExistsError("Une réponse existe déjà avant le début de l'attente.")
    deadline = time.monotonic() + timeout
    print("Attente externe active pendant 15 minutes au maximum.", flush=True)
    while not ready.exists():
        if time.monotonic() >= deadline:
            raise TimeoutError("Aucune réponse complète reçue avant le délai.")
        time.sleep(0.2)
    if ready.read_text(encoding="utf-8") != identifier:
        raise ValueError("Identifiant de fin de réponse invalide.")
    verify(directory)


def _wait_for_file_read(directory, timeout=900):
    _wait_for_file_response(directory, "CADIA_P0_08_LECTURE", _verify_file_read, timeout)


def _test_external_process():
    if type(ATTENTE_SECONDES) is not int or ATTENTE_SECONDES not in (0, 5):
        print("BLOQUÉ: ATTENTE_SECONDES doit être 0 ou 5.")
        return
    if not PYTHON_EXTERNE or not Path(PYTHON_EXTERNE).is_file():
        print("BLOQUÉ: indiquez le chemin du Python externe vérifié avant cet essai.")
        return

    token = secrets.token_hex(16)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(ATTENTE_SECONDES + 5.0)
        port = listener.getsockname()[1]
        if ATTENTE_SECONDES:
            print("DÉBUT observation : testez la réactivité de la vue pendant 5 secondes.", flush=True)
        started = time.perf_counter()
        child = subprocess.Popen(
            [
                PYTHON_EXTERNE, str(Path(__file__).resolve()), "--p0-08-client",
                str(port), token, str(ATTENTE_SECONDES),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            try:
                connection, _ = listener.accept()
            except TimeoutError as error:
                if child.poll() is not None:
                    stdout, stderr = child.communicate()
                    raise RuntimeError(
                        "Processus externe terminé avant connexion (code {}): stdout={!r}, stderr={!r}".format(
                            child.returncode, stdout, stderr
                        )
                    ) from error
                raise
            with connection:
                connection.settimeout(3.0)
                received = _receive_exact(connection, len(token))
                if received != token.encode("ascii"):
                    raise RuntimeError("Message du processus externe invalide.")
                connection.sendall(ACK)
            stdout, stderr = child.communicate(timeout=5.0)
            if child.returncode != 0:
                raise RuntimeError(
                    "Processus externe en échec (code {}): stdout={!r}, stderr={!r}".format(
                        child.returncode, stdout, stderr
                    )
                )
            if stdout or stderr:
                print("Sortie du processus externe: stdout={!r}, stderr={!r}".format(stdout, stderr))
            if ATTENTE_SECONDES:
                print("FIN observation de la réactivité.")
            print("Processus Cadwork ou lanceur (PID):", os.getpid())
            print("Processus Python externe (PID):", child.pid)
            print("Échange interprocessus vérifié sur 127.0.0.1.")
            print("Temps total, démarrage inclus (ms):", round((time.perf_counter() - started) * 1000, 3))
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    print("Ce test ne démontre ni l'usage des contrôleurs depuis un thread, ni la fluidité UI.")
    print("Le processus externe est lancé par cet essai; ce n'est pas encore Link.")


@_with_test_log("CADIA PHASE 0 / P0-08 - TRANSPORT LOCAL")
def main():
    if ESSAI == "FENETRE_AUTO_DIALOGUE":
        _test_tk_auto(dialog_test=True)
        return
    if ESSAI == "FENETRE_AUTO_SUPPRESSION":
        _test_tk_auto(delete_piece=True)
        return
    if ESSAI == "FENETRE_AUTO_CREATION":
        _test_tk_auto(create_piece=True)
        return
    if ESSAI == "FENETRE_AUTO_LECTURES":
        _test_tk_auto(read_piece=True, repetitions=3)
        return
    if ESSAI == "FENETRE_AUTO_LECTURE":
        _test_tk_auto(read_piece=True)
        return
    if ESSAI == "FENETRE_AUTO":
        _test_tk_auto()
        return
    if ESSAI == "FENETRE_TK":
        _test_tk_loop()
        return
    if ESSAI == "FICHIER_SUPPRESSION":
        _test_file_delete()
        return
    if ESSAI == "FICHIER_CREATION":
        _test_file_create()
        return
    if ESSAI == "INSPECTION_EVENTS":
        _test_inspect_events()
        return
    if ESSAI == "THREAD_TEMOIN":
        _test_thread_diagnostic(wait_first_step=True)
        return
    if ESSAI == "THREAD_DIAGNOSTIC":
        _test_thread_diagnostic()
        return
    if ESSAI == "FICHIER_LECTURE":
        _test_file_read()
        return
    if ESSAI == "FICHIER":
        _test_file()
        return
    if ESSAI == "THREAD":
        _test_thread()
        return
    if ESSAI == "PROCESSUS":
        _test_external_process()
        return
    if ESSAI != "LOCAL":
        print("BLOQUÉ: ESSAI doit être LOCAL, PROCESSUS, THREAD, THREAD_DIAGNOSTIC, "
              "THREAD_TEMOIN, INSPECTION_EVENTS, FICHIER, FICHIER_LECTURE, FICHIER_CREATION "
              "FICHIER_SUPPRESSION, FENETRE_TK, FENETRE_AUTO, FENETRE_AUTO_LECTURE "
              "FENETRE_AUTO_LECTURES, FENETRE_AUTO_CREATION, FENETRE_AUTO_SUPPRESSION "
              "ou FENETRE_AUTO_DIALOGUE.")
        return

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(3.0)
        port = listener.getsockname()[1]
        def serve_one_message():
            with listener.accept()[0] as connection:
                connection.settimeout(3.0)
                received = _receive_exact(connection, len(MESSAGE))
                connection.sendall(ACK)
                return received

        with ThreadPoolExecutor(max_workers=1) as executor:
            worker = executor.submit(serve_one_message)
            started = time.perf_counter()
            with socket.create_connection(("127.0.0.1", port), timeout=3.0) as client:
                client.sendall(MESSAGE)
                reply = _receive_exact(client, len(ACK))
            received = worker.result(timeout=7.0)
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        if received != MESSAGE or reply != ACK:
            raise RuntimeError("Échange socket local invalide : message ou réponse inattendu.")
        print("Socket lié à 127.0.0.1 uniquement; port temporaire:", port)
        print("Message reçu:", received)
        print("Réponse:", reply)
        print("Latence aller-retour locale (ms):", round(elapsed_ms, 3))

    with tempfile.TemporaryDirectory(prefix="cadia_p0_08_") as temporary_directory:
        queue_file = Path(temporary_directory) / "queue.json"
        queue_file.write_text(json.dumps({"test": "CADIA_P0_08_LOCAL"}), encoding="utf-8")
        payload = json.loads(queue_file.read_text(encoding="utf-8"))
        queue_file.unlink()
        print("File temporaire locale consommée:", payload)
        print("Fichier temporaire supprimé:", not queue_file.exists())
    print("Ce test ne démontre ni l'usage des contrôleurs depuis un thread, ni la fluidité UI.")
    print("Observez Cadwork pendant les essais réels et mesurez séparément la latence.")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--p0-08-attendre-auto-dialogue":
        _wait_for_tk_auto(
            _prepare_auto_test("CADIA_P0_08_AUTO_DIALOGUE"), response_timeout=120, dialog_test=True,
        )
    elif len(sys.argv) == 4 and sys.argv[1] == "--p0-08-attendre-auto-suppression":
        _wait_for_tk_auto(
            _prepare_delete_test(Path(sys.argv[2]), "configuration.json", int(sys.argv[3])),
            delete_piece=True,
        )
    elif len(sys.argv) == 2 and sys.argv[1] == "--p0-08-attendre-auto-creation":
        _wait_for_tk_auto(_prepare_auto_test("CADIA_P0_08_CREATION"), create_piece=True)
    elif len(sys.argv) == 2 and sys.argv[1] == "--p0-08-attendre-auto-lectures":
        _wait_for_tk_auto(
            _prepare_auto_test("CADIA_P0_08_AUTO_LECTURES"), read_piece=True, repetitions=3,
        )
    elif len(sys.argv) == 2 and sys.argv[1] == "--p0-08-attendre-auto-lecture":
        _wait_for_tk_auto(_prepare_auto_test("CADIA_P0_08_AUTO_LECTURE"), read_piece=True)
    elif len(sys.argv) == 2 and sys.argv[1] == "--p0-08-attendre-auto":
        _wait_for_tk_auto(_prepare_auto_test())
    elif len(sys.argv) == 3 and sys.argv[1] == "--p0-08-attendre-suppression":
        _wait_for_file_response(
            _prepare_delete_test(Path(sys.argv[2])),
            "CADIA_P0_08_SUPPRESSION",
            _verify_file_delete,
            read_request=_read_delete_identifier,
        )
    elif len(sys.argv) == 2 and sys.argv[1] == "--p0-08-attendre-creation":
        _wait_for_file_response(
            _prepare_file_test("CADIA_P0_08_CREATION"),
            "CADIA_P0_08_CREATION",
            _verify_file_create,
        )
    elif len(sys.argv) == 2 and sys.argv[1] == "--p0-08-observer-thread":
        _wait_for_thread_diagnostic(_prepare_file_test("CADIA_P0_08_DIAGNOSTIC_THREAD"))
    elif len(sys.argv) == 2 and sys.argv[1] == "--p0-08-attendre-lecture":
        _wait_for_file_read(_prepare_file_test("CADIA_P0_08_LECTURE"))
    elif len(sys.argv) == 2 and sys.argv[1] == "--p0-08-preparer-lecture":
        _prepare_file_test("CADIA_P0_08_LECTURE")
    elif len(sys.argv) == 3 and sys.argv[1] == "--p0-08-verifier-lecture":
        _verify_file_read(Path(sys.argv[2]))
    elif len(sys.argv) == 2 and sys.argv[1] == "--p0-08-preparer":
        _prepare_file_test()
    elif len(sys.argv) == 3 and sys.argv[1] == "--p0-08-verifier":
        _verify_file_test(Path(sys.argv[2]))
    elif len(sys.argv) > 1 and sys.argv[1] == "--p0-08-client":
        if len(sys.argv) != 5:
            raise ValueError("Arguments du processus client invalides.")
        _external_client(int(sys.argv[2]), sys.argv[3], int(sys.argv[4]))
    else:
        main()
