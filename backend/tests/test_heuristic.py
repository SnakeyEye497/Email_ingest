import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.heuristic_filter import heuristic_filter


def test_security_email():
    result = heuristic_filter("attacker@evil.com", "Security Alert", "send bitcoin to this address or else")
    assert result.route == "security"
    assert result.urgency_flag is True


def test_spam_email():
    result = heuristic_filter("spammer@spam.com", "Lottery Winner", "nigerian prince needs your help")
    assert result.route == "spam"


def test_internal_email():
    result = heuristic_filter("hr@mycompany.com", "Payroll Update", "Your salary has been updated")
    assert result.route == "internal"


def test_normal_email():
    result = heuristic_filter("customer@acme.com", "Invoice Question", "Can you clarify the billing for last month?")
    assert result.route == "process"


def test_urgent_but_clean():
    result = heuristic_filter("customer@acme.com", "URGENT: Project deadline", "We need this done by Friday")
    assert result.route == "process"
    assert result.urgency_flag is True


def test_security_keyword_variants():
    cases = ["ransomware attack", "we have your data", "your files are encrypted"]
    for body in cases:
        result = heuristic_filter("hacker@darkweb.com", "Urgent", body)
        assert result.route == "security", f"Failed for: {body}"


def test_spam_domain_blocked():
    result = heuristic_filter("nobody@spam.com", "Hello", "Great offer")
    assert result.route == "spam"
