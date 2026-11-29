"""`uv run python -m tunihack_ti.evaluate [--window validate|test ...]`: E1 evidence files.

The test window is scored once, by the chosen model (AGENTS.md): pass `--window test` only
for the final run.
"""

import argparse
from dataclasses import replace

from tunihack_ti.evaluate.baselines import BASELINES
from tunihack_ti.evaluate.guard import EVIDENCE_FILE, refuse_run
from tunihack_ti.evaluate.harness import PROTOTYPE, Evaluator, windows
from tunihack_ti.evaluate.report import write
from tunihack_ti.evaluate.schema import EvalConfig
from tunihack_ti.rank.families import FamilyMatcher, load_families
from tunihack_ti.rank.likelihood import LikelihoodSource, make_likelihood
from tunihack_ti.settings import get_settings
from tunihack_ti.store import Store
from tunihack_ti.trends import backtest_alarms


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
    # test: always, scored once by the model; validate: only when it claims to be the model
    for name in (n for n in names if n == "test" or s.rank.likelihood == "model"):
        once = s.evaluate.out_dir / EVIDENCE_FILE if name == "test" else None
        refuse_run(s.rank.likelihood, s.model.dir / "scores.parquet", known[name], once)
    with Store.from_snapshot(s.snapshot_dir) as store:
        sources: dict[str, LikelihoodSource] = {
            PROTOTYPE: make_likelihood(s.rank.likelihood, store),
            **{name: cls(store) for name, cls in BASELINES.items()},
        }
        evaluator = Evaluator(store, sources, s.rank.likelihood, config)
        families = load_families(s.rank.families_path)
        matcher = FamilyMatcher(families, s.rank.fuzzy_max_edits, s.rank.fuzzy_min_len)
        for name in names:
            w = known[name]
            burst = backtest_alarms(
                store, matcher, w.start, w.end, s.trends, tuple(families), s.label_days
            )
            evidence = replace(evaluator.run(w), burst_backtest=burst)
            for path in write(evidence, s.evaluate.out_dir):
                print(f"wrote {path}")


if __name__ == "__main__":
    main()
