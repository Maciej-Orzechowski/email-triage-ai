import logging
import sys
from pathlib import Path

import azure.functions as func

src_dir = str(Path(__file__).resolve().parent / "src")
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from email_triage.config import load_settings
from email_triage.pipeline import run_triage

app = func.FunctionApp()


# Runs daily at 08:00 UTC (override via TRIAGE_SCHEDULE app setting).
@app.timer_trigger(
    schedule="%TRIAGE_SCHEDULE%",
    arg_name="timer",
    run_on_startup=False,
    use_monitor=True,
)
def email_triage_timer(timer: func.TimerRequest) -> None:
    if timer.past_due:
        logging.warning("Timer trigger is running past due.")

    settings = load_settings()
    results = run_triage(settings, dry_run=False)
    logging.info("Azure Function completed: processed %d emails.", len(results))
