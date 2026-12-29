"""Opt-in controls for exact synthetic ATP W52 Full and Custom transfers.

The inputs live in tests.support.atp_template_archive and atp_dense_archive.
No source path, new creation option, external tournament or archive-provided
profile is accepted.
"""
from dataclasses import dataclass

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash


@dataclass(frozen=True, slots=True)
class Template:
    profile: str
    seasons: int
    evidence: str
    graph: str
    generation: str


_SMALL_POOL = "1c2e0afa564d7966de44c022c00ee72edcefe00cd0287b0ed531e3513a7c1db9"
DENSE_PROFILE = "synthetic-w52-atp-dense-finals-v1"
DENSE_OPENING = "synthetic-centre"
DENSE_SOURCE = "1ee204f9aa730a6d5f363b1848f28f60c922c183bef81a1f4177c8d22f5118c1"
_BY_SOURCE = {
    "97a6935a54173c24447aad5a572643f8fb321c0a05cd372850d6a65b73dd0e2b": Template(
        "synthetic-w52-atp-prestart-finals-v1", 2,
        "62f10f403e4d6c62ad4fe1f523476572b79172541fc7fc7dba1d031617b0eb00",
        "6899b9146b8d71db50592d5111a25f02ccb146b17c276d9b9e054e5099b23317",
        _SMALL_POOL,
    ),
    "1929f8e301e376a83069795c1c49017ad9dfe177c829bc45b763730d5120568f": Template(
        "synthetic-w52-atp-live-finals-v1", 2,
        "317a29717adf08b762d206c6a3437a648747c6640b0d811832d6921719833ea5",
        "5ba3a132bfa1d8d779caacdfea7bb7aaafc4bf6de69a9798d4ae5becd85c1b4f",
        _SMALL_POOL,
    ),
    "2c1bee6f810d7ab715e5ca592377ef0fa4a9db1f78bdbac253da952cdfd71763": Template(
        "synthetic-w52-atp-two-seasons-finals-v1", 3,
        "d544b695097c44d9c9ad1e7bca5a7debfa2690594edc99583ba848244351e418",
        "457d67084b52cc11810ccc1d1530889c37e5662c1e20b9365f2d84b4b82cf0ef",
        "650426692f83654eb38a07a9ba10cc2fd035abba6a7472c60b36a2677fcf63a2",
    ),
    DENSE_SOURCE: Template(
        DENSE_PROFILE, 3,
        "9955e3ec142d47d29ab42d111ec2a84964e5b5d0edaee9d927ca0cce399f7c9d",
        "fc3a551fd15c0586f6478414113b6a3daafa783fbc37ce3a13264c9ca24e15c2",
        "6d4c776b398ee4ae13c936dffc6eb53f9a9204b57567ed90f8674023fb07e811",
    ),
}


def template_for(source):
    fingerprint = source.get("source_fingerprint") if isinstance(source, dict) else None
    return _BY_SOURCE.get(fingerprint) if isinstance(fingerprint, str) else None


def match_template(runtime, origin):
    """Inspect authenticated creation evidence and the reconstructed portfolio."""
    source = origin.get("edition_package")
    template = template_for(source)
    if template is None:
        return None
    expected_clock = RunCalendar.earth_default(start_year=2030, season_count=template.seasons)
    if (runtime.clock != expected_clock or origin.get("calendar") != expected_clock.to_metadata()
            or canonical_hash(source) != template.evidence or runtime.native_qmain is None
            or runtime.native_qmain.fingerprint != template.graph):
        return None
    return template


def require_joint_opening(binding, runtime, action):
    """Keep the two simultaneous pre-start Draws together in Managed Admin.

    The ordinary slot service sees only installed authorities. During the
    two separate adoptions the other due Draw still lives in the verified
    opening. Use the actual Saved state even when a Draft shows both.
    """
    if (action not in ("next-slot", "next-match") or not binding
            or binding.get("schema_version") != "managed_w52_template_binding.v1"
            or binding.get("profile_id") != DENSE_PROFILE or runtime.signed.week.ordinal != 0):
        return
    required = runtime.summary["facts"]["native_creation"]["prestart_draws"]
    installed = {item.edition.edition_id for item in runtime.signed.editions if item.draw is not None}
    if len(required) != 2 or not installed.issuperset(required):
        raise ValueError("Adopt and Save both W1 ATP Draws before playing the joint slot")


def require_managed_review(binding, runtime, command):
    """Keep local consent for this fixture separate from the sporting receipt."""
    require_joint_opening(binding, runtime, command.action)
    if (not binding or binding.get("profile_id") != DENSE_PROFILE
            or command.action != "resolve-live-entry"
            or command.data.get("schema_version") != "native_template_seats.v1"):
        return
    window = command.data.get("window")
    process = window.get("process") if isinstance(window, dict) else None
    if isinstance(process, dict) and process.get("event_id") == DENSE_OPENING:
        raise ValueError("Use the Managed ATP Lucky Loser review for this template")
