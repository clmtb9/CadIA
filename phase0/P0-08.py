"""P0-08: test local loopback and a temporary file queue; no external network access."""

import json
import socket
import tempfile
import threading
import time
from pathlib import Path


MESSAGE = b"CADIA_P0_08_LOCAL_TEST"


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


@_with_test_log("CADIA PHASE 0 / P0-08 - TRANSPORT LOCAL")
def main():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(3.0)
        port = listener.getsockname()[1]
        received = []

        def serve_one_message():
            with listener.accept()[0] as connection:
                connection.settimeout(3.0)
                received.append(connection.recv(1024))
                connection.sendall(b"CADIA_P0_08_ACK")

        worker = threading.Thread(target=serve_one_message)
        worker.start()
        started = time.perf_counter()
        with socket.create_connection(("127.0.0.1", port), timeout=3.0) as client:
            client.sendall(MESSAGE)
            reply = client.recv(1024)
        worker.join(timeout=3.0)
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        if worker.is_alive():
            raise RuntimeError("Le test socket local n'a pas terminé dans le délai.")
        print("Socket lié à 127.0.0.1 uniquement; port temporaire:", port)
        print("Message reçu:", received[0])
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
    main()
