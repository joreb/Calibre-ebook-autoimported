from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class Book:
    path: Path
    format: str
    size: int
    hash: str


@dataclass
class Metadata:
    title: Optional[str] = None
    author: Optional[str] = None
    isbn: Optional[str] = None
    publisher: Optional[str] = None
    pub_date: Optional[str] = None
    cover_path: Optional[str] = None
    tags: list[str] = field(default_factory=list)

    @property
    def has_critical_fields(self) -> bool:
        return bool(self.title and self.author and self.isbn)
