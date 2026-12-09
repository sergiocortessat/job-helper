"""El maestro del CV: estructuras puras, lectura del markdown y comprobación de ids."""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

_ID_LINE = re.compile(r"^<!--\s*id:\s*([A-Za-z0-9_.-]+)\s*-->$")
_FIELD_LINE = re.compile(r"^([a-z_]+):\s*(.*)$")
_ITEM_FIELDS = frozenset({"company", "location", "period", "note"})
_TITLE_SEPARATORS = (" — ", " – ", " - ")


@dataclass(frozen=True)
class MasterBullet:
    """Una viñeta del maestro con id estable."""

    id: str
    text: str


@dataclass(frozen=True)
class MasterSection:
    """Una sección del maestro o un grupo de habilidades (`is_skill`)."""

    id: str
    title: str
    text: str
    is_skill: bool = False


@dataclass(frozen=True)
class MasterProject:
    """Un proyecto del maestro con su nota y sus viñetas."""

    id: str
    title: str
    note: str
    bullets: tuple[MasterBullet, ...]


@dataclass(frozen=True)
class MasterRole:
    """Un puesto del maestro: título, periodo, empresa, lugar y viñetas."""

    id: str
    title: str
    period: str
    company: str
    location: str
    bullets: tuple[MasterBullet, ...]


@dataclass(frozen=True)
class MasterCv:
    """El maestro parseado: nombre, contacto, secciones, proyectos y puestos."""

    name: str
    contact: Mapping[str, str]
    sections: tuple[MasterSection, ...]
    projects: tuple[MasterProject, ...]
    roles: tuple[MasterRole, ...]

    @property
    def section_ids(self) -> frozenset[str]:
        """Los ids de los grupos de habilidades, los únicos que puede elegir el modelo."""
        return frozenset(section.id for section in self.sections if section.is_skill)

    @property
    def item_ids(self) -> frozenset[str]:
        """Los ids de proyectos, puestos y viñetas."""
        return frozenset(self._item_id_list())

    @property
    def ids(self) -> frozenset[str]:
        """Todos los ids estables del maestro."""
        return self.section_ids | self.item_ids

    def all_id_list(self) -> list[str]:
        """Todos los ids en orden y con repetidos, para detectar duplicados."""
        return [section.id for section in self.sections] + self._item_id_list()

    def _item_id_list(self) -> list[str]:
        return (
            [project.id for project in self.projects]
            + [role.id for role in self.roles]
            + [bullet.id for project in self.projects for bullet in project.bullets]
            + [bullet.id for role in self.roles for bullet in role.bullets]
        )


def parse_master(text: str) -> MasterCv:
    """Lee el maestro en markdown con ids estables y lo deja en estructuras puras.

    Formato: `# Nombre` y líneas `clave: valor` en la cabecera; `##` abre una sección;
    `###` abre un grupo de habilidades, un proyecto o un puesto según la sección; `- `
    es una viñeta; `*texto*` da la nota del proyecto o el periodo del puesto; una línea
    `<!-- id: estable -->` antes de un elemento le asigna su id; sin esa línea el id es
    posicional (`section-1`, `skill-2`, `project-1`, `project-1-b-2`, `role-1-b-3`), válido
    durante la ejecución. Una línea `---` se ignora. Los `###` bajo una
    sección con «project» o «proyectos» son proyectos; los de «experience» o
    «experiencia», puestos. El título `Puesto — Empresa` separa empresa.

    Lanza `ValueError` si dos elementos comparten id.
    """
    parser = _MasterParser()
    for raw in text.splitlines():
        parser.read_line(raw.strip())
    master = parser.finish()
    _reject_duplicate_ids(master)
    return master


def is_known_id(candidate: str, allowed: frozenset[str]) -> bool:
    """Dice si un id devuelto por el modelo está entre los permitidos.

    Un id ausente, vacío o solo de espacios no cuenta.
    """
    needle = (candidate or "").strip()
    return bool(needle) and needle in allowed


def _reject_duplicate_ids(master: MasterCv) -> None:
    seen: set[str] = set()
    for element_id in master.all_id_list():
        if element_id in seen:
            raise ValueError(f"id repetido en el maestro: {element_id}")
        seen.add(element_id)


@dataclass
class _SectionState:
    id: str
    title: str
    is_skill: bool = False
    lines: list[str] = field(default_factory=list)


@dataclass
class _ItemState:
    kind: str
    id: str
    title: str
    company: str = ""
    location: str = ""
    detail: str = ""
    bullets: list[MasterBullet] = field(default_factory=list)


class _MasterParser:
    """Lee el maestro línea a línea. Cada tipo de línea tiene su método."""

    def __init__(self) -> None:
        self._name = ""
        self._contact: dict[str, str] = {}
        self._sections: list[MasterSection] = []
        self._projects: list[MasterProject] = []
        self._roles: list[MasterRole] = []
        self._pending_id: str | None = None
        self._counts: dict[str, int] = {}
        self._in_header = True
        self._area = ""
        self._section: _SectionState | None = None
        self._item: _ItemState | None = None

    def read_line(self, line: str) -> None:
        """Interpreta una línea ya recortada."""
        id_match = _ID_LINE.match(line)
        if id_match:
            self._pending_id = id_match.group(1)
        elif not line or line == "---":
            return
        elif line.startswith("# "):
            self._read_title(line)
        elif line.startswith("## "):
            self._read_section(line)
        elif line.startswith("### "):
            self._read_group(line)
        elif line.startswith("- "):
            self._read_bullet(line)
        elif line.startswith("*") and line.endswith("*") and not line.startswith("**"):
            self._read_note(line)
        elif field_match := _FIELD_LINE.match(line):
            self._read_field(field_match)
        else:
            self._read_text(line)

    def finish(self) -> MasterCv:
        """Cierra lo que quede abierto y entrega el maestro."""
        self._close_item()
        self._close_section()
        return MasterCv(
            self._name,
            MappingProxyType(self._contact),
            tuple(self._sections),
            tuple(self._projects),
            tuple(self._roles),
        )

    def _take_id(self, kind: str) -> str:
        """El id marcado antes del elemento o, si no lo hay, uno posicional del tipo `kind`."""
        marked, self._pending_id = self._pending_id, None
        self._counts[kind] = self._counts.get(kind, 0) + 1
        return marked or f"{kind}-{self._counts[kind]}"

    def _read_title(self, line: str) -> None:
        if self._in_header:
            self._name = line[2:].strip()
        self._pending_id = None

    def _read_section(self, line: str) -> None:
        self._close_item()
        self._close_section()
        self._in_header = False
        title = line[3:].strip()
        self._area = title.casefold()
        self._section = _SectionState(self._take_id("section"), title)

    def _read_group(self, line: str) -> None:
        title = line[4:].strip()
        kind = self._item_kind()
        is_skill = kind is None and ("skill" in self._area or "habilidad" in self._area)
        element_id = self._take_id(kind or ("skill" if is_skill else "section"))
        self._close_item()
        self._close_section()
        if kind is None:
            self._section = _SectionState(element_id, title, is_skill)
            return
        role, company = _split_title(title)
        self._item = _ItemState(kind, element_id, role, company=company)

    def _item_kind(self) -> str | None:
        """`project` o `role` según la sección abierta; `None` si es de habilidades."""
        if "project" in self._area or "proyecto" in self._area:
            return "project"
        if "experience" in self._area or "experiencia" in self._area:
            return "role"
        return None

    def _read_bullet(self, line: str) -> None:
        if self._item is not None:
            bullet_id = self._take_id(f"{self._item.id}-b")
            self._item.bullets.append(MasterBullet(bullet_id, line[2:].strip()))
            return
        self._pending_id = None
        if self._section is not None:
            self._section.lines.append(line)

    def _read_note(self, line: str) -> None:
        detail = line.strip("*").strip()
        if self._item is not None:
            self._item.detail = detail
        elif self._section is not None:
            self._section.lines.append(line)
        self._pending_id = None

    def _read_field(self, match: re.Match[str]) -> None:
        key, value = match.group(1), match.group(2).strip()
        if self._in_header:
            self._contact[key] = value
        elif self._item is not None and key in _ITEM_FIELDS:
            if key in ("period", "note"):
                self._item.detail = value
            else:
                setattr(self._item, key, value)
        elif self._section is not None:
            self._section.lines.append(match.group(0))
        self._pending_id = None

    def _read_text(self, line: str) -> None:
        if self._section is not None:
            self._section.lines.append(line)
        self._pending_id = None

    def _close_section(self) -> None:
        if self._section is not None:
            text = "\n".join(self._section.lines).strip()
            self._sections.append(
                MasterSection(self._section.id, self._section.title, text, self._section.is_skill)
            )
            self._section = None

    def _close_item(self) -> None:
        item = self._item
        if item is None:
            return
        bullets = tuple(item.bullets)
        if item.kind == "project":
            self._projects.append(MasterProject(item.id, item.title, item.detail, bullets))
        else:
            self._roles.append(
                MasterRole(item.id, item.title, item.detail, item.company, item.location, bullets)
            )
        self._item = None


def _split_title(title: str) -> tuple[str, str]:
    for separator in _TITLE_SEPARATORS:
        if separator in title:
            role, company = title.split(separator, 1)
            return role.strip(), company.strip()
    return title, ""
