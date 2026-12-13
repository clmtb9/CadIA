"""SIMULATION: measure sequential Engine validation of 500 beams."""

from time import perf_counter

from cadia_engine.engine import CadIAEngine
from contracts.beam import BeamCreateContract


def build_beams(inclined: bool) -> list[BeamCreateContract]:
    beams = []
    for i in range(500):
        y = i * (3 if inclined else 300)
        end_x, end_y = (100000, y + 100000) if inclined else (1000, y)
        beams.append(BeamCreateContract.model_validate({
            "width": 1 if inclined else 100,
            "height": 10 if inclined else 200,
            "p1": {"y": y},
            "p2": {"x": end_x, "y": end_y},
            "p3": {"y": y, "z": 1},
        }))
    return beams


def main() -> int:
    exceeded = False
    for label, inclined in (("espacées", False), ("inclinées proches", True)):
        beams = build_beams(inclined)
        for attempt in range(1, 4):
            engine = CadIAEngine()
            validation_seconds = 0.0
            start = perf_counter()
            for beam in beams:
                before_validation = perf_counter()
                result = engine.validate_beam(beam)
                validation_seconds += perf_counter() - before_validation
                if result["status"] != "success":
                    raise RuntimeError(f"Collision inattendue pour la poutre {len(engine.existing_boxes)}")
                engine.record_executed_beam(beam)
            total = perf_counter() - start
            exceeded |= validation_seconds >= 1.0
            print(f"SIMULATION {label} {attempt}: 500 poutres, validation "
                  f"{validation_seconds:.3f} s, total avec mémorisation {total:.3f} s")
    if exceeded:
        print("SIMULATION : seuil de 1 s dépassé dans au moins un essai.")
        return 1
    print("SIMULATION : seuil de 1 s respecté dans les six essais.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
