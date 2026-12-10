"""P0-01: collect the embedded Python runtime and standard-library availability."""

import importlib.util
import platform
import sys


MODULES = ("socket", "threading", "json", "sqlite3", "ssl", "http.client")


def main():
    print("CADIA PHASE 0 / P0-01 - ENVIRONNEMENT")
    print("Cadwork version: à relever manuellement dans Cadwork 2026")
    print("Python version:", sys.version.replace("\n", " "))
    print("Python executable:", sys.executable)
    print("Platform:", platform.platform())
    print("sys.path:")
    for entry in sys.path:
        print("  ", entry)
    print("Modules standard:")
    for name in MODULES:
        try:
            available = importlib.util.find_spec(name) is not None
            print("  {}: {}".format(name, "présent" if available else "absent"))
        except (ImportError, ValueError) as error:
            print("  {}: erreur de recherche {}: {}".format(name, type(error).__name__, error))
    try:
        cadwork_available = importlib.util.find_spec("cadwork") is not None
    except (ImportError, ValueError) as error:
        print("Module cadwork: inspection impossible: {}: {}".format(type(error).__name__, error))
    else:
        print("Module cadwork: {}".format("présent" if cadwork_available else "absent"))
    print("Ajout de paquets: à confirmer auprès de l'administrateur Cadwork, sans installation.")


if __name__ == "__main__":
    main()
