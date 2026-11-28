"""`uv run python -m tunihack_ti.ingest`: build data/snapshot/ from the public feeds (F2)."""

import logging
from datetime import date

from tunihack_ti.ingest.pipeline import IngestJob, run
from tunihack_ti.settings import get_settings


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    s = get_settings()
    run(
        IngestJob(
            config=s.ingest,
            end=s.ingest.end or date.today(),
            pool_days=s.pool_days,
            snapshot_dir=s.snapshot_dir,
        )
    )


if __name__ == "__main__":
    main()
