"""`python -m tunihack_ti.model [run|score|select]`: fit and score everything, score new days,
or only re-run the validation comparison (writes the JSON, keeps the model and scores)."""

import argparse
import sys

from tunihack_ti.model.pipeline import run, score_new, select_only
from tunihack_ti.settings import get_settings
from tunihack_ti.store import Store


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m tunihack_ti.model")
    p.add_argument("command", nargs="?", choices=["run", "score", "select"], default="run")
    args = p.parse_args(argv)
    s = get_settings()
    try:
        with Store.from_snapshot(s.snapshot_dir) as store:
            if args.command in ("run", "select"):
                sel = run(store, s) if args.command == "run" else select_only(store, s)
                score = sel.scores[sel.winner]
                p20, ci = score[f"precision_at_{s.k}"], score[f"precision_at_{s.k}_ci"]
                print(f"winner {sel.winner}: validation precision@{s.k} {p20} {ci}")
            else:
                print(f"{score_new(store, s)} days scored")
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
