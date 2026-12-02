"""Allow ``python -m redteam_eval ...`` as an alias for the ``redteam`` CLI."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
