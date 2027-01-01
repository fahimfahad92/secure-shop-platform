#!/usr/bin/env python3
"""Full-stack check. See e2e/README.md.

python3 e2e/run.py setup           check this computer, create docker/.env if there is none
python3 e2e/run.py                 start everything, run every scenario, stop everything
python3 e2e/run.py up              start and leave running
python3 e2e/run.py test [name ...] run all scenarios, or only the named ones, against a running stack
python3 e2e/run.py down            stop and delete the data
python3 e2e/run.py list            list the scenarios
"""

import argparse
import sys
import time

import scenarios
import setup
import stack


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", nargs="?", default="all", choices=["all", "setup", "up", "test", "down", "list"])
    parser.add_argument("names", nargs="*", help="scenario names, for 'test'")
    options = parser.parse_args()
    started = time.time()
    try:
        if options.command == "list":
            for scenario in scenarios.ALL:
                print(f"{scenario.__name__:<20} {scenario.__doc__.splitlines()[0]}")
            return 0
        if options.command == "setup":
            return setup.run()
        if options.command == "down":
            stack.down()
            return 0
        if options.command == "test":
            return scenarios.run(options.names)
        if options.command == "up":
            return _up()
        code = _up()
        if code == 0:
            try:
                code = scenarios.run([])
            finally:
                stack.down()
        print(f"Took {time.time() - started:.0f} s")
        return code
    except stack.StackError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


def _up():
    already_running = stack.STATE_FILE.exists()
    try:
        stack.up()
        return 0
    except BaseException:
        # Clean up a half-started run, but never one that was there before.
        if not already_running and stack.STATE_FILE.exists():
            stack.down()
        raise


if __name__ == "__main__":
    sys.exit(main())
