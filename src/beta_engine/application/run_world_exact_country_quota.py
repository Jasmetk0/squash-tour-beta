"""Shared exact country quota contract, without Run Package persistence."""

from pydantic import BaseModel, ConfigDict, Field


class RunWorldExactCountryQuota(BaseModel):
    """An exact whole-batch count in a saved World; unlike overlapping conditions,
    country identities are disjoint, so the automatic remainder is well-defined.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    country_code: str = Field(pattern=r"^[A-Z]{3}$")
    count: int = Field(ge=0, le=2000)
