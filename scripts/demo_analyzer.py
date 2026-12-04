import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from email_triage.analyzer import EmailAnalyzer
from email_triage.config import load_settings
from email_triage.models import EmailMessage

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")

SAMPLE_EMAILS = [
    EmailMessage(
        id="demo-1",
        sender="dziekanat@uczelnia.edu.pl",
        subject="PILNE: Rejestracja na przedmioty obieralne",
        body=(
            "Szanowni Studenci, przypominamy, że zapisy na przedmioty obieralne w semestrze zimowym "
            "zamykają się w piątek 10 grudnia o godzinie 23:59. Brak zapisu skutkuje brakiem zaliczenia semestru."
        ),
    ),
    EmailMessage(
        id="demo-2",
        sender="newsletter@sklep-elektronika.pl",
        subject="MEGA PROMOCJA -40% na słuchawki tylko dziś!",
        body=(
            "Cześć! Mamy dla Ciebie super zniżki na elektronikę. Kliknij tutaj, aby zobaczyć ofertę tygodnia. "
            "Aby wypisać się z newslettera, kliknij link poniżej."
        ),
    ),
    EmailMessage(
        id="demo-3",
        sender="hr@softwarehouse.pl",
        subject="Zaproszenie na rozmowę techniczną - Python Intern",
        body=(
            "Dzień dobry, dziękujemy za przesłanie CV! Chcielibyśmy zaprosić Cię na 30-minutową rozmowę "
            "online. Prosimy o odpowiedź do środy z dwoma pasującymi terminami."
        ),
    ),
]


def main() -> None:
    settings = load_settings()
    analyzer = EmailAnalyzer(settings)

    for email in SAMPLE_EMAILS:
        result = analyzer.analyze(email)
        print(f"[{result.priority}/5] [{result.category.value}] {email.subject}")
        print(f"    Action: {result.action_required} | Deadline: {result.deadline or '-'}")
        print(f"    Summary: {result.summary}\n")


if __name__ == "__main__":
    main()
