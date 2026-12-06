from typing import TypedDict

from typing_extensions import NotRequired


class Word(TypedDict):
    word: str
    start: float
    end: float
    score: float
    flagged: NotRequired[bool]
