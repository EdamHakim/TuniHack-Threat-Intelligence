import importlib


def test_areas_importable():
    for area in ["ingest", "correlate", "model", "rank", "trends", "api", "store"]:
        importlib.import_module(f"tunihack_ti.{area}")


def test_version():
    import tunihack_ti

    assert tunihack_ti.__version__ == "0.1.0"
