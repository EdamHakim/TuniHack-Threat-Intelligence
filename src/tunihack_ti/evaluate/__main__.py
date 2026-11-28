"""`uv run python -m tunihack_ti.evaluate [--window validate|test ...]`: E1 evidence files.

The test window is scored once, by the chosen model (AGENTS.md): pass `--window test` only
for the final run.
"""

import argparse

from tunihack_ti.evaluate.baselines import BASELINES
from tunihack_ti.evaluate.harness import PROTOTYPE, Evaluator, windows
from tunihack_ti.evaluate.report import write
from tunihack_ti.evaluate.schema import EvalConfig
from tunihack_ti.rank.likelihood import LikelihoodSource, make_likelihood
from tunihack_ti.settings import get_settings
from tunihack_ti.store import Store


def main(argv: list[str] | None = None) -> None:
    s = get_settings()
    known = windows(s.split)
    parser = argparse.ArgumentParser(prog="tunihack_ti.evaluate")
    parser.add_argument("--window", choices=list(known), action="append")
    names: list[str] = parser.parse_args(argv).window or ["validate"]
    config = EvalConfig(
        k=s.k,
        pool_days=s.pool_days,
        label_days=s.label_days,
        bootstrap_reps=s.evaluate.bootstrap_reps,
        seed=s.evaluate.seed,
    )
    with Store.from_snapshot(s.snapshot_dir) as store:
        sources: dict[str, LikelihoodSource] = {
            PROTOTYPE: make_likelihood(s.rank.likelihood, store),
            **{name: cls(store) for name, cls in BASELINES.items()},
        }
        evaluator = Evaluator(store, sources, s.rank.likelihood, config)
        for name in names:
            for path in write(evaluator.run(known[name]), s.evaluate.out_dir):
                print(f"wrote {path}")


if __name__ == "__main__":
    main()
