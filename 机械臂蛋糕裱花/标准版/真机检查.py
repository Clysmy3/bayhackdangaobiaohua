"""Compatibility entry point. See arm_check.py."""
from arm_check import *  # noqa: F401,F403

if __name__ == "__main__":
    raise SystemExit(main())
