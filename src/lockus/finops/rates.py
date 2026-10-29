"""Find the price version applicable at the instant of consumption."""

from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from lockus.db.models.finops import RateCard


def find_rate(
    session: Session, provider: str, key: str, country: str, component: str, day: date
) -> RateCard | None:
    return session.scalar(
        select(RateCard)
        .where(
            RateCard.provider == provider,
            RateCard.key == key,
            RateCard.country == country,
            RateCard.component == component,
            RateCard.effective_from <= day,
            or_(RateCard.effective_to.is_(None), RateCard.effective_to > day),
        )
        .order_by(RateCard.effective_from.desc())
        .limit(1)
    )
