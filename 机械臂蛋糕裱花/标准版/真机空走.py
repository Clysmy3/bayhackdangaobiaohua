"""Compatibility entry point. See dry_run.py."""
from dry_run import *  # noqa: F401,F403

if __name__ == "__main__":
    raise SystemExit(main())
