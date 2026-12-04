import argparse
import logging
import sys
from pathlib import Path

src_dir = str(Path(__file__).resolve().parent.parent)
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from email_triage.config import load_settings
from email_triage.pipeline import run_triage


def main() -> None:
    parser = argparse.ArgumentParser(description="Email Triage AI CLI")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Analyze emails without applying Gmail labels or sending Discord notifications.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S",
    )

    settings = load_settings()
    results = run_triage(settings, dry_run=args.dry_run)

    print(f"\n=== Processed {len(results)} emails (dry_run={args.dry_run}) ===")
    for email, analysis in sorted(results, key=lambda x: x[1].priority, reverse=True):
        print(f"[{analysis.priority}/5] [{analysis.category.value}] {email.subject}")
        print(f"    -> {analysis.summary}")
        if analysis.deadline:
            print(f"    -> Deadline: {analysis.deadline}")


if __name__ == "__main__":
    main()
