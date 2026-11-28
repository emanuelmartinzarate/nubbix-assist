"""Punto de entrada de la CLI: python src/main.py "pregunta" [--strategy] [--embedder] [--provider] [--verbose]"""

import sys

from assist.cli import main

if __name__ == "__main__":
    sys.exit(main())
