from dataclasses import dataclass, field
from typing import Optional

@dataclass
class Novel:
    
    source: str
    source_id: str
    source_url: str
    
    title: str
    alternative_titles: list[str] = field(default_factory=list)  
    
    authors: list[str] = field(default_factory=list)
    genres: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)

    description: Optional[str] = None
    original_language: Optional[str] = None
    publication_year: Optional[int] = None
    
    rating: Optional[float] = None
    rating_count: Optional[int] = None
    chapter_count: Optional[int] = None

    status: Optional[str] = None
    cover_url: Optional[str] = None