"""Demo: validate the canonical engine registry and print its summary.

No network, no keys — reads registry/engines.yaml from the repository root.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from orca_registry import cli

if __name__ == "__main__":
    registry = os.path.join(os.path.dirname(__file__), "..", "registry", "engines.yaml")
    sys.exit(cli.main(["validate", os.path.normpath(registry)]))
