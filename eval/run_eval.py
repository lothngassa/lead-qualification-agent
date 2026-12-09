"""Run the evaluation. Same as `uv run python -m leadqual eval`.

  uv run python eval/run_eval.py --set dev --backend claude-code
  uv run python eval/run_eval.py --set test --backend claude-code --concurrency 4
"""

import sys

from leadqual.__main__ import main

if __name__ == "__main__":
    sys.exit(main(["eval", *sys.argv[1:]]))
