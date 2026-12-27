import re


_TICKET_ID_RE = re.compile(r"\b(?:TCK|NXR)-[A-Z0-9]+(?:-[A-Z0-9]+)*\b", re.IGNORECASE)

_TICKET_CLAIM_PATTERNS = (
    re.compile(
        r"\bsupport\s+ticket\b.{0,120}\b(?:has\s+been\s+)?(?:successfully\s+)?"
        r"(?:created|saved|recorded|opened)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\b(?:successfully\s+)?(?:created|saved|recorded|opened)\b"
        r".{0,120}\bsupport\s+ticket\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(r"\bSUPPORT\s+TICKET\s+CREATED\b", re.IGNORECASE),
    re.compile(r"(?:تم\s+)?(?:إنشاء|انشاء|حفظ|تسجيل)\s+(?:تذكرة|بلاغ)\s+(?:دعم|مساعدة)", re.IGNORECASE),
    re.compile(r"لم\s+يتم\s+(?:إنشاء|انشاء)\s+(?:تذكرة|بلاغ)\s+(?:دعم|مساعدة)", re.IGNORECASE),
)


def has_explicit_ticket_request(question: str) -> bool:
    """Return True only when the customer explicitly asks to create/record a ticket."""
    text = str(question or "").strip().lower()
    english_patterns = (
        r"\b(?:please\s+)?(?:create|open|raise|submit|make)\s+"
        r"(?:a|the|new)?\s*(?:support\s+)?ticket\b",
        r"\b(?:record|log)\s+(?:this|my|the)\s+"
        r"(?:inquiry|request|issue)\s+(?:as|in)\s+(?:a\s+)?(?:support\s+)?ticket\b",
    )
    somali_patterns = (
        r"\b(?:fadlan\s+)?(?:ii\s+)?samee\s+(?:support\s+)?(?:ticket|tigidh)\b",
        r"\b(?:ticket|tigidh)(?:ka)?\s+(?:ii\s+)?samee\b",
    )
    arabic_patterns = (
        r"(?:يرجى|من\s+فضلك)\s*(?:إنشاء|انشاء|أنشئ|انشئ)\s+(?:تذكرة|بلاغ)\s+(?:دعم|مساعدة)",
        r"(?:أريد|اريد|أرجو|ارجو)\s+(?:إنشاء|انشاء)\s+(?:تذكرة|بلاغ)\s+(?:دعم|مساعدة)",
        r"(?:أنشئ|انشئ)\s+(?:لي\s+)?(?:تذكرة|بلاغ)\s+(?:دعم|مساعدة)",
    )
    return any(
        re.search(pattern, text, re.IGNORECASE)
        for pattern in english_patterns + somali_patterns + arabic_patterns
    )


def enforce_ticket_confirmation(
    answer: str, ticket_id: str | None, language: str | None = None
) -> str:
    """Only expose a ticket confirmation/ID when the database insert was verified."""
    response = str(answer or "").strip()
    contains_ticket_id = bool(_TICKET_ID_RE.search(response))
    contains_creation_claim = any(
        pattern.search(response) for pattern in _TICKET_CLAIM_PATTERNS
    )

    if not ticket_id:
        if contains_creation_claim or contains_ticket_id:
            if language == "Arabic":
                return (
                    "لم يتم إنشاء تذكرة دعم. لم تؤكد قاعدة البيانات حفظ التذكرة بنجاح، "
                    "لذلك لا يمكن تقديم رقم تذكرة. يرجى المحاولة مرة أخرى أو التواصل "
                    "مع قناة الدعم الرسمية للمؤسسة."
                )
            if language == "Somali":
                return (
                    "Tikidh taageero lama abuurin. Kaydka xogtu ma xaqiijin in tikidhka "
                    "si guul leh loo kaydiyay, sidaas darteed lambar tikidh lama bixin karo. "
                    "Fadlan mar kale isku day ama la xiriir taageerada rasmiga ah ee hay'adda."
                )
            return (
                "No support ticket has been created. The database did not confirm "
                "a successful ticket record, so no ticket ID can be provided. "
                "Please try again later or contact the institution's official support team."
            )
        return response

    # Remove any model-generated ticket claim or ID, then supply the exact ID
    # returned by the verified database insert.
    response = re.sub(
        r"(?im)^.*(?:SUPPORT\s+TICKET\s+CREATED|support\s+ticket.{0,120}"
        r"(?:created|saved|recorded|opened)|\b(?:TCK|NXR)-[A-Z0-9-]+\b).*$",
        "",
        response,
    )
    response = _TICKET_ID_RE.sub("", response).strip()
    confirmation = f"**SUPPORT TICKET CREATED: {ticket_id}**"
    return f"{confirmation}\n\n{response}".strip()
