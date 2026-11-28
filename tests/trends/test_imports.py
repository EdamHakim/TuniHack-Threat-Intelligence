import subprocess
import sys


def test_trends_imports_on_its_own():
    """A fresh interpreter importing trends first (as `python -m` scripts do) must not hit the
    trends <-> rank import cycle that a test run hides by importing rank earlier."""
    code = "import tunihack_ti.trends; import tunihack_ti.rank"
    subprocess.run([sys.executable, "-c", code], check=True)
