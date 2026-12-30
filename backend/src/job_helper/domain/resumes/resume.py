"""A saved CV."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from job_helper.domain.documents.master import MasterCv


@dataclass(frozen=True)
class Resume:
    """The CV with the name the person gave it. `version` grows by one with each edit."""

    id: UUID
    name: str
    content: MasterCv
    version: int
    created_at: datetime
    updated_at: datetime
