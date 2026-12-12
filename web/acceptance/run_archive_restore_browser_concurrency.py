"""Two real tabs contend for the same recovery control record in Chromium."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass

from playwright.sync_api import expect


@dataclass
class ConfirmationCompetition:
    primary: object
    contender: object
    lock_name: str
    labels: dict
    sent: list[str]
    errors: list[str]

    def _waiting(self, count):
        self.primary.wait_for_function(
            """async ({name, count}) =>
                (await navigator.locks.query()).pending.filter(lock => lock.name === name).length === count""",
            arg={"name": self.lock_name, "count": count},
            polling=50, timeout=20000,
        )

    def confirm_pair(self, primary_button):
        # Both views hold the same original review before either may save intent.
        primary_button.click()
        self._waiting(1)
        panel = self.contender.get_by_role("region", name="Obnova existujícího Runu", exact=True)
        panel.get_by_role("button", name=self.labels["confirm"], exact=True).click()
        self._waiting(2)
        assert not self.sent
        self.primary.evaluate("window.__archiveRecoveryHeldLock.release()")

    def assert_loser_rejected(self, evidence_root):
        panel = self.contender.get_by_role("region", name="Obnova existujícího Runu", exact=True)
        expect(panel).to_have_attribute("data-restore-state", "storage-error", timeout=20000)
        expect(self.contender.get_by_label(self.labels["picker"])).to_be_disabled()
        assert not self.sent, "The stale tab sent a distinct replacement command"
        assert not self.errors, self.errors
        self.contender.screenshot(
            path=str(evidence_root / "restore-second-tab-rejected-cs.png"), full_page=True,
        )


def _review_contender(page, context, labels, operation_id):
    page.goto(context.web + "/admin/archive/import")
    panel = page.get_by_role("region", name="Obnova existujícího Runu", exact=True)
    expect(panel).to_have_attribute("data-operation-id", operation_id, timeout=20000)
    refresh = panel.get_by_role("button", name=labels["refresh"], exact=True)
    with page.expect_response(
        lambda response: response.request.method == "POST"
        and response.url.endswith("/operations/" + operation_id + "/review"),
        timeout=120000,
    ) as reviewed:
        refresh.click()
    assert reviewed.value.status == 200
    consent = panel.get_by_role("checkbox", name=labels["consent"], exact=True)
    expect(consent).to_be_enabled(timeout=120000)
    expect(consent).not_to_be_checked()
    panel.get_by_label(labels["operator"], exact=True).fill("Concurrent recovery browser")
    panel.get_by_label(labels["reason"], exact=True).fill("Stale second-tab intent must not overwrite the winner")
    consent.check()
    expect(panel.get_by_role("button", name=labels["confirm"], exact=True)).to_be_enabled()


def _hold_native_lock(page):
    name = page.evaluate("""async () => {
        const {RESTORE_STORAGE_LOCK} = await import('/src/pages/SavedRunArchiveRestorePending.ts');
        if (typeof RESTORE_STORAGE_LOCK !== 'string' || !navigator.locks) {
            throw new Error('Production recovery storage lock is unavailable');
        }
        const held = {ready: false, release: null, finished: null};
        window.__archiveRecoveryHeldLock = held;
        held.finished = navigator.locks.request(RESTORE_STORAGE_LOCK, () => {
            held.ready = true;
            return new Promise(resolve => {held.release = resolve;});
        });
        return RESTORE_STORAGE_LOCK;
    }""")
    page.wait_for_function(
        "window.__archiveRecoveryHeldLock.ready === true", polling=50, timeout=20000,
    )
    return name


@contextmanager
def queued_restore_confirmation(page, context, labels, operation_id):
    """Hold only the native storage lock; both HTTP routes remain production."""
    contender = page.context.new_page()
    sent = []
    errors = []

    def capture(request):
        if request.method == "POST" and request.url.endswith("/operations/" + operation_id + "/confirm"):
            sent.append(request.post_data or "")

    contender.on("request", capture)
    contender.on("pageerror", lambda error: errors.append(str(error)))
    held = False
    try:
        # Review acceptance itself persists compact state, so finish it before
        # holding the test lock. No backing data or HTTP result is fabricated.
        _review_contender(contender, context, labels, operation_id)
        lock_name = _hold_native_lock(page)
        held = True
        yield ConfirmationCompetition(page, contender, lock_name, labels, sent, errors)
    finally:
        try:
            if held and not page.is_closed():
                page.evaluate("""async () => {
                    const held = window.__archiveRecoveryHeldLock;
                    held.release();
                    await held.finished;
                    delete window.__archiveRecoveryHeldLock;
                }""")
        finally:
            contender.close()
