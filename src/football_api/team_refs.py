"""A Wikipedia season's team identity: the club's Wikidata QID, or for a club without an item the
title-map key its entry lists under `wikipedia` (copa-del-rey-from-spanish-wikipedia D2)."""

import re
import uuid

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from football_api.domain.enums import EntityType
from football_api.infra.models import ExternalRef

WIKIDATA = "wikidata"
WIKIPEDIA = "wikipedia"  # a team's title-map key: `[es] Club Deportivo Larramendi`
_QID = re.compile(r"Q[1-9]\d*")


def is_qid(identity: str) -> bool:
    return _QID.fullmatch(identity) is not None


def ref_source(identity: str) -> str:
    """The external-ref source an identity is stored under: a QID is Wikidata's, anything else a title key."""
    return WIKIDATA if is_qid(identity) else WIKIPEDIA


async def teams_by_identity(session: AsyncSession, identities: set[str]) -> dict[str, uuid.UUID]:
    """Identity → team, for the identities a seeded team has."""
    qids = {i for i in identities if is_qid(i)}
    keys = identities - qids
    rows = await session.execute(
        select(ExternalRef.source_id, ExternalRef.entity_id).where(
            ExternalRef.entity_type == EntityType.TEAM,
            or_(
                and_(ExternalRef.source == WIKIDATA, ExternalRef.source_id.in_(qids)),
                and_(ExternalRef.source == WIKIPEDIA, ExternalRef.source_id.in_(keys)),
            ),
        )
    )
    return {identity: team_id for identity, team_id in rows}
