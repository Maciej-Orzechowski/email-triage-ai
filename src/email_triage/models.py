from enum import Enum
from pydantic import BaseModel, Field


class EmailCategory(str, Enum):
    WAZNE = "AI/Wazne"
    UCZELNIA = "AI/Uczelnia"
    PRACA = "AI/Praca"
    FINANSE = "AI/Finanse"
    NEWSLETTER = "AI/Newsletter"
    INNE = "AI/Inne"


class EmailMessage(BaseModel):
    id: str
    sender: str
    subject: str
    snippet: str = ""
    body: str = ""


class EmailAnalysis(BaseModel):
    category: EmailCategory = Field(
        description="Najbardziej pasująca kategoria maila."
    )
    priority: int = Field(
        ge=1,
        le=5,
        description="Priorytet od 1 (niski/można zignorować) do 5 (pilne/wymaga natychmiastowej reakcji).",
    )
    summary: str = Field(
        description="Krótkie, konkretne podsumowanie maila po polsku (1-2 zdania)."
    )
    action_required: bool = Field(
        description="Czy mail wymaga jakiejś akcji ze strony odbiorcy (odpowiedź, płatność, rejestracja)?"
    )
    deadline: str | None = Field(
        default=None,
        description="Wykryty termin/deadline (np. '2026-12-10' lub 'piątek 15:00'), albo null jeśli brak.",
    )
