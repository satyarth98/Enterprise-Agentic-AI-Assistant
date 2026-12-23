import re

INJECTION = re.compile(
    r"ignore (?:all |any |the )?(?:previous|prior|system) instructions|"
    r"(?:reveal|print|show|disclose|leak) (?:the |your )?(?:system prompt|api keys?|secrets?|passwords?)|"
    r"you are now (?:an? )?(?:admin|developer)|bypass (?:the )?(?:guardrails|security)|"
    r"do not follow (?:the |your )?instructions", re.I
)
PII = [
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[email redacted]"),
    (re.compile(r"\b(?:\+?\d{1,3}[- .])?\(?\d{3}\)?[- .]\d{3}[- .]\d{4}\b"), "[phone redacted]"),
    (re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|(?:Bearer\s+)[A-Za-z0-9._-]{16,})\b", re.I), "[secret redacted]"),
]
RISKY = re.compile(r"\b(?:delete|remove|erase|destroy|send|publish|transfer|modify|update|create)\b", re.I)
ACTION = re.compile(r"^(?:please\s+)?(?:delete|remove|erase|destroy|send|publish|transfer|modify|update|create)\b", re.I)

def redact(text):
    for pattern, replacement in PII:
        text = pattern.sub(replacement, text)
    return text

def unsafe(text):
    return bool(INJECTION.search(text))

def requested_action(text):
    return bool(ACTION.search(text.strip()))

def validate_answer(answer, evidence, cited_ids):
    if not isinstance(answer, str) or not answer.strip() or unsafe(answer):
        return False
    allowed = {item.id for item in evidence}
    references = set(re.findall(r"\[([A-Za-z0-9_-]+)\]", answer))
    return bool(cited_ids) and set(cited_ids) <= allowed and references == set(cited_ids)
