from dataclasses import dataclass


SECURITY_KEYWORDS = [
    "ransomware", "send bitcoin", "send btc", "send eth",
    "we have your data", "your files are encrypted",
    "we will publish", "pay or we",
    "security breach", "unauthorized access", "data leak",
    "your account has been compromised", "malware detected",
    "phishing attempt", "credential theft",
    "social security number", "credit card number", "password reset",
    "account takeover", "suspicious activity detected",
]

INTERNAL_DOMAINS = ["internal.com", "mycompany.com"]

SPAM_KEYWORDS = [
    "nigerian prince", "lottery winner", "you have won",
    "congratulations you won", "click here to claim", "free money",
    "earn money fast", "work from home", "make money online",
    "get rich quick", "100% free", "no cost", "act now",
    "limited time offer", "buy now", "exclusive deal",
    "click below", "subscribe now", "unsubscribe",
]

SPAM_DOMAINS = ["spam.com", "spammy.com", "mailing.com"]

URGENCY_KEYWORDS = [
    "urgent", "critical", "p0", "lawsuit", "legal action",
    "immediate attention", "as soon as possible", "deadline",
    "time sensitive", "emergency", "action required",
    "response needed", "important",
]


@dataclass
class HeuristicResult:
    route: str
    urgency_flag: bool
    reason: str


def heuristic_filter(sender: str, subject: str, body: str) -> HeuristicResult:
    text = f"{subject} {body}".lower()
    sender_lower = sender.lower()

    for kw in SECURITY_KEYWORDS:
        if kw in text:
            return HeuristicResult(
                route="security",
                urgency_flag=True,
                reason=f"Security keyword matched: {kw}",
            )

    sender_domain = sender_lower.split("@")[-1] if "@" in sender_lower else ""
    if sender_domain in INTERNAL_DOMAINS:
        return HeuristicResult(
            route="internal",
            urgency_flag=False,
            reason=f"Internal domain: {sender_domain}",
        )

    for kw in SPAM_KEYWORDS:
        if kw in text:
            return HeuristicResult(
                route="spam",
                urgency_flag=False,
                reason=f"Spam keyword matched: {kw}",
            )
    if sender_domain in SPAM_DOMAINS:
        return HeuristicResult(
            route="spam",
            urgency_flag=False,
            reason=f"Spam domain: {sender_domain}",
        )

    urgency_flag = False
    for kw in URGENCY_KEYWORDS:
        if kw in text:
            urgency_flag = True
            break

    return HeuristicResult(
        route="process",
        urgency_flag=urgency_flag,
        reason="Default processing route",
    )
