"""Study tools: ratings format, agreement statistics, blind AI raters, enriched sampling and the report.
Pure Python. No chat text is ever logged or written to a report. See README.md in this folder for the run order."""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ACCURACY = os.path.dirname(HERE)
REPO = os.path.dirname(ACCURACY)
for _p in (os.path.join(ACCURACY, "train_on_mac"), os.path.join(REPO, "engine", "server")):      # same convention as the other accuracy tools
    if _p not in sys.path:
        sys.path.insert(0, _p)
