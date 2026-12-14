"""P0-02: emit a unique console marker to verify script launch and reload behavior."""

import datetime
import sys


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


@_with_test_log("CADIA PHASE 0 / P0-02 - LANCEMENT TEST")
def main():
    started = datetime.datetime.now().astimezone().isoformat()
    print("Run marker:", started)
    print("Script path:", globals().get("__file__", "non fourni par le lanceur"))
    print("Python executable:", sys.executable)
    print("Console stdout:", "disponible" if sys.stdout is not None else "absent")
    print("Notez le menu utilisé, la visibilité de cette ligne et la méthode de rechargement.")
    print("Relancez une fois: les deux marqueurs doivent être distincts.")


if __name__ == "__main__":
    main()
