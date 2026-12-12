"""Encode L5's immutable decisions with the existing Saved tournament row codecs.

The W7 authority contains a CalendarOfficialRankingSnapshot. Supply that
actual value to the row validators. Never project it into the legacy SQL
OfficialRankingSnapshot store or construct a replacement ranking.
"""

from beta_engine.infrastructure.db import (
    simulation_slot_state as slots,
)
from beta_engine.infrastructure.db import (
    tournament_draw_authority as draws,
)
from beta_engine.infrastructure.db import (
    tournament_draw_input_authority as inputs,
)
from beta_engine.infrastructure.db import (
    tournament_entry_field as fields,
)
from beta_engine.infrastructure.db import (
    tournament_wild_card_authority as wild_cards,
)
from beta_engine.infrastructure.db.models import (
    TournamentDrawAuthorityModel,
    TournamentDrawInputAuthorityModel,
    TournamentEntryFieldVersionModel,
    TournamentWildCardAuthorityModel,
)

SLOT = slots.COMPONENT_KEY


class SavedRows:
    def __init__(self):
        self.fields, self.wild, self.inputs, self.draws = [], [], [], []

    def add_field(self, binding, field, entrants, wc):
        scope = {"run_id": binding.run_id, "branch_id": binding.branch_id, "event_id": binding.event_id}
        request = {
            "mode": "initial",
            **scope,
            "authority_fingerprint": binding.fingerprint,
            "applications_fingerprint": field.applications_fingerprint,
            "capacity": field.capacity.model_dump(mode="json"),
        }
        applications = fields._canonical_applications([s.to_entry_field_application() for s in entrants])
        row = TournamentEntryFieldVersionModel(
            **scope,
            sequence=1,
            command_id="fax-field-" + field.event_id,
            request_fingerprint=fields._request_fingerprint(request),
            field_fingerprint=field.fingerprint,
            ranking_authority_fingerprint=binding.fingerprint,
            predecessor_fingerprint=field.base_field_fingerprint,
            applications_fingerprint=field.applications_fingerprint,
            applications_json=fields._applications_json(applications),
            payload_json=field.model_dump_json(),
        )
        fields.TournamentEntryFieldStore.validate_rows([row], authority=binding)
        self.fields.append(row)
        request = {
            "field_sequence": 1,
            "entry_field_fingerprint": field.fingerprint,
            "original_wild_card_player_ids": list(wc.original_wild_card_player_ids),
            "reserve_wild_card_player_ids": list(wc.reserve_wild_card_player_ids),
            "unavailable_player_ids": sorted(wc.unavailable_player_ids),
        }
        self.wild.append(
            TournamentWildCardAuthorityModel(
                **scope,
                command_id=wc.resolved_by_command_id,
                request_fingerprint=wild_cards._fingerprint(request),
                authority_fingerprint=wc.fingerprint,
                entry_field_fingerprint=field.fingerprint,
                field_sequence=1,
                payload_json=wc.model_dump_json(),
            )
        )

    def add_draw(self, binding, field, wc, draw_input, draw):
        scope = {"run_id": binding.run_id, "branch_id": binding.branch_id, "event_id": binding.event_id}
        store = inputs.TournamentDrawInputAuthorityStore
        request = store._request(
            ranking_authority_fingerprint=binding.fingerprint,
            entry_field_fingerprint=field.fingerprint,
            field_sequence=1,
            draw_seed=draw_input.draw_seed,
            main_seed_count=draw_input.main_seed_count,
            qualification_seed_count=draw_input.qualification_seed_count,
            wild_card_authority_fingerprint=wc.fingerprint,
        )
        row = TournamentDrawInputAuthorityModel(
            **scope,
            command_id=draw_input.committed_by_command_id,
            request_fingerprint=inputs._request_fingerprint(request),
            authority_fingerprint=draw_input.fingerprint,
            ranking_authority_fingerprint=binding.fingerprint,
            entry_field_fingerprint=field.fingerprint,
            field_sequence=1,
            payload_json=draw_input.model_dump_json(),
        )
        store.validate_row(
            row, field=field, field_sequence=1, ranking_authority=binding, wild_card_authority=wc
        )
        self.inputs.append(row)
        request = draws.TournamentDrawAuthorityStore._request(draw_input_fingerprint=draw_input.fingerprint)
        bracket = TournamentDrawAuthorityModel(
            **scope,
            command_id=draw.generated_by_command_id,
            request_fingerprint=draws._request_fingerprint(request),
            authority_fingerprint=draw.fingerprint,
            draw_input_fingerprint=draw_input.fingerprint,
            payload_json=draw.model_dump_json(),
        )
        draws.TournamentDrawAuthorityStore.validate_row(bracket, draw_input=draw_input)
        self.draws.append(bracket)

    def component(self):
        if not self.fields:
            return None
        return slots._component(
            (),
            (),
            entry_fields=self.fields,
            wild_card_authorities=self.wild,
            include_wild_card_authorities=True,
            draw_inputs=self.inputs,
            draw_authorities=self.draws,
        )
