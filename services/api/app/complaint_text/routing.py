"""Which department receives which kind of complaint.

A formal complaint is addressed to a named department with an email address, so the
letter needs the department's English name, Kannada name and mailbox. The
``departments`` table is authoritative (migration ``0003_seed_departments`` seeds
it), but the letter builder must also work in a test or a script that has no
session, so the same three rows are mirrored here as :data:`DEFAULT_CONTACTS`.

If the table and this table ever disagree, the table wins. Keeping the mirror is a
deliberate trade: a letter that says "Roads and Engineering" is better than a crash
when a database has no department rows yet.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.department import Department
from app.models.enums import ComplaintCategory


@dataclass(frozen=True, slots=True)
class DepartmentContact:
    """How one department is named and reached in a complaint letter.

    Attributes:
        code: Stable slug matching ``departments.code``.
        name_en: Department name in English.
        name_kn: Department name in Kannada.
        contact_email: Mailbox the formal complaint is addressed to.
    """

    code: str
    name_en: str
    name_kn: str
    contact_email: str


# Mirrors migration 0003_seed_departments. TODO(kn-review): the Kannada names are
# the ones seeded by the migration and still need the Corporation's sign-off.
DEFAULT_CONTACTS: dict[str, DepartmentContact] = {
    "roads": DepartmentContact(
        code="roads",
        name_en="Roads and Engineering",
        name_kn="ರಸ್ತೆ ಮತ್ತು ಎಂಜಿನಿಯರಿಂಗ್ ಇಲಾಖೆ",
        contact_email="roads@davanagerecity.example",
    ),
    "health_sanitation": DepartmentContact(
        code="health_sanitation",
        name_en="Health and Sanitation",
        name_kn="ಆರೋಗ್ಯ ಮತ್ತು ಸ್ವಚ್ಛತೆ ಇಲಾಖೆ",
        contact_email="health@davanagerecity.example",
    ),
    "drainage": DepartmentContact(
        code="drainage",
        name_en="Drainage and Underground Drainage (UGD)",
        name_kn="ಒಳಚರಂಡಿ ಮತ್ತು ಭೂಗತ ಒಳಚರಂಡಿ (ಯುಜಿಡಿ) ಇಲಾಖೆ",
        contact_email="drainage@davanagerecity.example",
    ),
}

# Only the three categories chunk 4 writes letters for. The remaining enum values
# (``road_damage``, ``water_logging``, ``other``) are reported by
# :func:`department_contact_for_category` as unrouted instead of being guessed into
# a template that would misdescribe the problem.
CATEGORY_DEPARTMENT: dict[ComplaintCategory, str] = {
    ComplaintCategory.POTHOLE: "roads",
    ComplaintCategory.GARBAGE: "health_sanitation",
    ComplaintCategory.DRAINAGE: "drainage",
}


class UnroutedCategory(LookupError):
    """Raised when a category has no complaint-letter template in this release.

    Attributes:
        category: The category that could not be routed.
    """

    def __init__(self, category: ComplaintCategory) -> None:
        """Record which category had no route.

        Args:
            category: Category with no department mapping.
        """
        self.category = category
        supported = ", ".join(sorted(value.value for value in CATEGORY_DEPARTMENT))
        super().__init__(
            f"no complaint letter exists for category {category.value!r}; "
            f"supported categories: {supported}"
        )


def department_for(category: ComplaintCategory) -> str:
    """Return the ``departments.code`` that owns ``category``.

    Args:
        category: Category to route.

    Returns:
        str: Department code, for example ``"roads"``.

    Raises:
        UnroutedCategory: The category has no department in this release.
    """
    code = CATEGORY_DEPARTMENT.get(category)
    if code is None:
        raise UnroutedCategory(category)
    return code


def default_contact(category: ComplaintCategory) -> DepartmentContact:
    """Return the built-in contact for ``category``, without touching the database.

    Args:
        category: Category to route.

    Returns:
        DepartmentContact: The mirrored row from :data:`DEFAULT_CONTACTS`.

    Raises:
        UnroutedCategory: The category has no department in this release.
    """
    return DEFAULT_CONTACTS[department_for(category)]


def department_contact_for_category(
    session: Session | None, category: ComplaintCategory
) -> DepartmentContact:
    """Resolve the department that receives a complaint of ``category``.

    The database is consulted when a session is given; a missing department row, or
    a caller with no session at all, falls back to :data:`DEFAULT_CONTACTS` so letter
    building never fails on a partially loaded database.

    Args:
        session: Open session, or ``None`` to use the built-in contacts.
        category: Category to route.

    Returns:
        DepartmentContact: Name, Kannada name and mailbox of the department.

    Raises:
        UnroutedCategory: The category has no department in this release.
    """
    code = department_for(category)
    if session is not None:
        statement = select(Department).where(Department.code == code)
        row = session.execute(statement).scalar_one_or_none()
        if row is not None:
            return DepartmentContact(
                code=row.code,
                name_en=row.name_en,
                name_kn=row.name_kn,
                contact_email=row.contact_email,
            )
    return DEFAULT_CONTACTS[code]
