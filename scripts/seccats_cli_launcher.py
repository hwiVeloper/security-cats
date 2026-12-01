"""PyInstaller 진입점: security-cats-cli.exe (콘솔)."""
import sys

from seccats.cli import main

if __name__ == "__main__":
    sys.exit(main())
