"""Two misses of the rule scanner, found in one triage (2026-12-16).

1. GitHub now joins several reasons in one X-GitHub-Reason header
   ("author; state_change", "mention; assign"). The scanner looked the whole
   header up as one event, found nothing, and left the mail for review: 18 of
   them in one inbox, to-dos and noise alike.
2. `senders.archive` in the rules file was never read, so advisories for an
   organisation the owner had retired kept becoming HIGH tasks.
"""
import sys
import types
from pathlib import Path

import pytest

MODULE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MODULE / "lib"))
import email_scanner as s  # noqa: E402

GITHUB = "notifications@github.com"
EVENTS = {
    "review_requested": {"action": "ACTIONABLE", "priority": "HIGH"},
    "mention": {"action": "ACTIONABLE", "priority": "HIGH"},
    "team_mention": {"action": "ACTIONABLE", "priority": "MEDIUM"},
    "assign": {"action": "ACTIONABLE", "priority": "HIGH"},
    "security_advisory": {"action": "ACTIONABLE", "priority": "HIGH"},
    "author": {"action": "INFORMATIONAL", "archive": True},
    "state_change": {"action": "INFORMATIONAL", "archive": True},
    "subscribed": {"action": "INFORMATIONAL", "archive": True},
}


@pytest.fixture(autouse=True)
def _no_local_model(monkeypatch):
    monkeypatch.setattr(s, "_ollama_classify", lambda *a, **k: None)


def _rules(**senders):
    return {"github": {"notification_senders": [GITHUB], "events": EVENTS}, "senders": senders}


def _mail(reason, subject="Re: [acme/app] Add the importer (PR #7)", sender=GITHUB):
    return types.SimpleNamespace(id="x", thread_id="t", sender=sender, sender_name="", subject=subject,
                                 body_text="", snippet="", labels=[], gh_reason=reason, gh_recipient="owner")


# ── 1. several reasons in one header ─────────────────────────────────────────

@pytest.mark.parametrize("reason", ["author; state_change", "author; subscribed", "Author;State_Change"])
def test_joined_reasons_that_ask_nothing_are_archived(reason):
    assert s._classify_by_rules(_mail(reason), _rules())["action"] == "auto_archive"


@pytest.mark.parametrize("reason", ["mention; assign", "assign; author", "author; mention; subscribed"])
def test_one_reason_that_asks_the_owner_makes_it_a_task(reason):
    c = s._classify_by_rules(_mail(reason), _rules())
    assert (c["action"], c["priority"]) == ("task", "HIGH"), c


def test_the_highest_priority_of_the_joined_reasons_wins():
    assert s._classify_by_rules(_mail("team_mention; mention"), _rules())["priority"] == "HIGH"


def test_a_reason_the_rules_do_not_know_is_never_archived():
    assert s._classify_by_rules(_mail("author; brand_new_reason"), _rules())["action"] == "review"


def test_a_single_reason_is_judged_as_before():
    assert s._classify_by_rules(_mail("assign"), _rules())["rule_name"] == "github_assign"
    assert s._classify_by_rules(_mail("author"), _rules())["rule_name"] == "github_author_arch"


# ── 2. senders.archive ───────────────────────────────────────────────────────

RETIRED = [{"pattern": GITHUB, "match": "OldOrg", "action": "archive", "reason": "retired"}]


def test_an_advisory_for_the_retired_organisation_is_archived():
    c = s._classify_by_rules(_mail("security_alert", "[oldorg] A security advisory on tar affects your repositories"),
                             _rules(archive=RETIRED))
    assert (c["action"], c["rule_name"]) == ("auto_archive", "archive_sender")


def test_an_advisory_for_another_organisation_is_still_a_task():
    c = s._classify_by_rules(_mail("security_alert", "[acme] A security advisory on tar affects your repositories"),
                             _rules(archive=RETIRED))
    assert (c["action"], c["rule_name"]) == ("task", "github_security")


@pytest.mark.parametrize("subject", [
    "[acme/app] A security advisory on oldorg-utils affects your repositories",
    "Re: [acme/app] Move the code out of OldOrg (PR #7)",
])
def test_the_organisation_must_be_the_one_the_mail_is_about(subject):
    c = s._classify_by_rules(_mail("security_alert", subject), _rules(archive=RETIRED))
    assert c["rule_name"] != "archive_sender", c


@pytest.mark.parametrize("reason", ["review_requested", "mention; author", "assign"])
def test_a_request_to_the_owner_survives_the_archive_rule(reason):
    c = s._classify_by_rules(_mail(reason, "Re: [OldOrg/app] Add the importer (PR #7)"), _rules(archive=RETIRED))
    assert c["action"] == "task", c


def test_a_protected_sender_is_never_archived_by_the_list():
    rules = {**_rules(archive=[{"pattern": "office@tax.example"}]), "protected": {"domains": ["tax.example"]}}
    c = s.classify_email(_mail(None, "Letter", sender="office@tax.example"), rules)
    assert c["rule_name"] == "protected_sender"
