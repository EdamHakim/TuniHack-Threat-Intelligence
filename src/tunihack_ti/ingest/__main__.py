"""`uv run python -m tunihack_ti.ingest [--update]`: build or refresh data/snapshot/ (F2)."""

import argparse
import logging
from collections.abc import Sequence
from datetime import date

from tunihack_ti.ingest.pipeline import IngestJob, run
from tunihack_ti.ingest.update import UpdateFailedError, update
from tunihack_ti.settings import get_settings

log = logging.getLogger(__name__)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m tunihack_ti.ingest")
    parser.add_argument(
        "--update",
        action="store_true",
        help="add new rows on top of the snapshot instead of rebuilding it (skips NVD)",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    s = get_settings()
    job = IngestJob(
        config=s.ingest,
        end=s.ingest.end or date.today(),
        pool_days=s.pool_days,
        snapshot_dir=s.snapshot_dir,
    )
    if not args.update:
        run(job)
        return
    try:
        update(job)
    except UpdateFailedError as e:
        log.error("%s", e)
        raise SystemExit(1) from e


if __name__ == "__main__":
    main()
