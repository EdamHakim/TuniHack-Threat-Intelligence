"""`python -m tunihack_ti.model [run|score]`: fit and score everything, or score new days."""

import argparse
import sys

from tunihack_ti.model.pipeline import run, score_new
from tunihack_ti.settings import get_settings
from tunihack_ti.store import Store


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m tunihack_ti.model")
    p.add_argument("command", nargs="?", choices=["run", "score"], default="run")
    args = p.parse_args(argv)
    s = get_settings()
    try:
        with Store.from_snapshot(s.snapshot_dir) as store:
            if args.command == "run":
                sel = run(store, s)
                p20 = sel.scores[sel.winner][f"precision_at_{s.k}"]
                print(f"winner {sel.winner}: validation precision@{s.k} {p20:.4f}")
            else:
                print(f"{score_new(store, s)} days scored")
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
