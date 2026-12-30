"""Rules about the items of a CV and their ids.

The tailoring step picks items by id, so an id always means the same item: it is set once,
survives every edit and is never calculated again. An item without id (`""`) is new.
"""

import re
from collections.abc import Callable, Iterator
from dataclasses import replace
from typing import NamedTuple

from job_helper.domain.documents.master import (
    MasterBullet,
    MasterCv,
    MasterProject,
    MasterRole,
)
from job_helper.shared.errors import ErrorDetail, InvalidResumeError

_ID_FORMAT = re.compile(r"[A-Za-z0-9_.-]{1,100}")

NewId = Callable[[str], str]


class _Item(NamedTuple):
    path: str
    kind: str
    id: str
    text_field: str
    text: str


def without_empty_sections(content: MasterCv) -> MasterCv:
    """Drop the headings that only grouped other items, such as "Projects"."""
    return replace(content, sections=tuple(s for s in content.sections if s.text))


def accept_new(content: MasterCv, new_id: NewId) -> MasterCv:
    """Check a CV that is saved for the first time and give an id to each item without one."""
    return _accept(content, None, new_id)


def accept_revision(content: MasterCv, saved: MasterCv, new_id: NewId) -> MasterCv:
    """Check an edited CV against the saved one and give an id to each new item.

    An id that the saved CV does not have is rejected: it is a mistake or a deleted item.
    """
    return _accept(content, saved, new_id)


def _accept(content: MasterCv, saved: MasterCv | None, new_id: NewId) -> MasterCv:
    problems = [*_empty_texts(content), *_wrong_ids(content, saved)]
    if problems:
        raise InvalidResumeError(problems)
    used = set(content.all_id_list()) | set(saved.all_id_list() if saved else ())
    return _with_ids(content, _unused(new_id, used))


def _items(content: MasterCv) -> Iterator[_Item]:
    for i, section in enumerate(content.sections):
        yield _Item(f"sections.{i}", "section", section.id, "title", section.title)
    for area, items in (("projects", content.projects), ("roles", content.roles)):
        for i, item in enumerate(items):
            yield _Item(f"{area}.{i}", area[:-1], item.id, "title", item.title)
            for j, bullet in enumerate(item.bullets):
                yield _Item(f"{area}.{i}.bullets.{j}", "bullet", bullet.id, "text", bullet.text)


def _empty_texts(content: MasterCv) -> Iterator[ErrorDetail]:
    if not content.name.strip():
        yield ErrorDetail(field="full_name", message="it cannot be empty")
    if any(not key.strip() for key in content.contact):
        yield ErrorDetail(field="contact", message="a contact field needs a name")
    for item in _items(content):
        if not item.text.strip():
            yield ErrorDetail(field=f"{item.path}.{item.text_field}", message="it cannot be empty")


def _wrong_ids(content: MasterCv, saved: MasterCv | None) -> Iterator[ErrorDetail]:
    known = {(item.kind, item.id) for item in _items(saved)} if saved else None
    seen: set[str] = set()
    for item in _items(content):
        if not item.id:
            continue
        field = f"{item.path}.id"
        if item.id in seen:
            yield ErrorDetail(field=field, message="another item has the same id")
        elif known is not None and (item.kind, item.id) not in known:
            yield ErrorDetail(
                field=field, message="the saved CV has no item with this id; leave it out if new"
            )
        elif not _ID_FORMAT.fullmatch(item.id):
            yield ErrorDetail(
                field=field, message="use up to 100 letters, numbers, dots, hyphens or underscores"
            )
        seen.add(item.id)


def _unused(new_id: NewId, used: set[str]) -> NewId:
    def next_id(kind: str) -> str:
        candidate = new_id(kind)
        while candidate in used:
            candidate = new_id(kind)
        used.add(candidate)
        return candidate

    return next_id


def _with_ids(content: MasterCv, new_id: NewId) -> MasterCv:
    def bullets(item: MasterProject | MasterRole) -> tuple[MasterBullet, ...]:
        return tuple(replace(b, id=b.id or new_id("bullet")) for b in item.bullets)

    return replace(
        content,
        sections=tuple(
            replace(s, id=s.id or new_id("skill" if s.is_skill else "section"))
            for s in content.sections
        ),
        projects=tuple(
            replace(p, id=p.id or new_id("project"), bullets=bullets(p)) for p in content.projects
        ),
        roles=tuple(
            replace(r, id=r.id or new_id("role"), bullets=bullets(r)) for r in content.roles
        ),
    )
