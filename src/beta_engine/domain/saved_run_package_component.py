"""Decode the shared Saved Revision Run Package component without a database."""

from beta_engine.domain.run_packages import RunPackageState

RUN_PACKAGE_COMPONENT_KEY = "run_package_state"


def load_saved_run_package_state(
    payload: dict, *, run_id: str, branch_id: str
) -> RunPackageState | None:
    component = payload.get("content", {}).get(RUN_PACKAGE_COMPONENT_KEY)
    if component is None:
        return None
    if not isinstance(component, dict) or set(component) != {"fingerprint", "state"}:
        raise ValueError("Invalid Saved Revision Run Package component")
    state = RunPackageState.model_validate(component["state"])
    if (state.run_id, state.branch_id, state.fingerprint) != (
        run_id,
        branch_id,
        component["fingerprint"],
    ):
        raise ValueError("Saved Run Package state identity or fingerprint mismatch")
    return state
