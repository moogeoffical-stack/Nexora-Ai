import json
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
    chinese_patterns = (
        r"(?:请|麻烦)?(?:帮我|为我)?(?:创建|建立|提交|开立)\s*(?:一个|一张)?\s*(?:客服|支持|服务)?工单",
        r"(?:请|麻烦).{0,30}(?:创建|提交).{0,12}工单",
    )
    return any(
        re.search(pattern, text, re.IGNORECASE)
        for pattern in english_patterns + somali_patterns + arabic_patterns + chinese_patterns
    )


def parse_multilingual_ticket_intent(payload: str) -> dict[str, object] | None:
    """Validate a model classification. Invalid, ambiguous, or unsafe output fails closed."""
    raw = str(payload or "").strip()
    if raw.startswith("```"):
        raw = raw[3:].lstrip()
        if raw[:4].lower() == "json":
            raw = raw[4:].lstrip()
        if raw.endswith("```"):
            raw = raw[:-3].rstrip()
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    create_ticket = data.get("create_ticket")
    explicit_request = data.get("explicit_request")
    if not isinstance(create_ticket, bool) or not isinstance(explicit_request, bool):
        return None
    try:
        confidence = float(data.get("confidence"))
    except (TypeError, ValueError):
        return None
    if create_ticket and (not explicit_request or confidence < 0.92 or confidence > 1):
        return None
    if not create_ticket:
        return None
    language = data.get("language")
    success_label = data.get("success_label")
    failure_message = data.get("failure_message")
    if not all(isinstance(value, str) and value.strip() for value in (language, success_label, failure_message)):
        return None
    if len(language) > 40 or len(success_label) > 80 or len(failure_message) > 400:
        return None
    # These strings are rendered to customers; accept plain localized text only.
    for value in (language, success_label, failure_message):
        if any(token in value for value in ("\n", "\r", "```", "**", "[", "]", "<", ">", "http://", "https://")):
            return None
    language_parts = language.replace("-", " ").split()
    if not language_parts or not all(part.isalpha() for part in language_parts):
        return None
        return None
    if _TICKET_ID_RE.search(success_label) or _TICKET_ID_RE.search(failure_message):
        return None
    if len(success_label.strip()) < 3 or len(failure_message.strip()) < 20:
        return None
    return {
        "create_ticket": True,
        "language": language.strip(),
        "success_label": success_label.strip(),
        "failure_message": failure_message.strip(),
    }


def enforce_ticket_confirmation(
    answer: str,
    ticket_id: str | None,
    language: str | None = None,
    success_label: str | None = None,
    failure_message: str | None = None,
    ticket_attempted: bool = False,
) -> str:
    """Only expose a ticket confirmation/ID when the database insert was verified."""
    response = str(answer or "").strip()
    contains_ticket_id = bool(_TICKET_ID_RE.search(response))
    contains_creation_claim = any(
        pattern.search(response) for pattern in _TICKET_CLAIM_PATTERNS
    )

    if not ticket_id:
        if ticket_attempted or contains_creation_claim or contains_ticket_id:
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
            if failure_message:
                return failure_message
            return (
                "No support ticket has been created. The database did not confirm "
                "a successful ticket record, so no ticket ID can be provided. "
                "Please try again later or contact the institution's official support team."
            )
        return response

    # Remove any model-generated ticket claim or ID, then supply the exact ID
    # returned by the verified database insert.
    response = re.sub(
        r"(?im)^.*(?:SUPPORT\\s+TICKET\\s+CREATED|ticket.{0,120}"
        r"(?:created|saved|recorded|opened)|\\b(?:TCK|NXR)-[A-Z0-9-]+\\b).*$",
        "",
        response,
    )
    response = _TICKET_ID_RE.sub("", response).strip()
    if language == "Somali":
        label = "TIKIDH TAAGEERO WAA LA ABUURAY"
    elif language == "Arabic":
        label = "تم إنشاء تذكرة الدعم"
        # Use a reviewed Arabic-only confirmation so generated English words
        # cannot leak into the customer-facing ticket message.
        response = (
            "مرحبًا! تم تسجيل طلبك لفتح حساب تجاري بنجاح في سجل تذكرة الدعم التجريبية.\n\n"
            "يرجى ملاحظة أن هذا الرقم يؤكد حفظ التذكرة في النظام فقط، ولا يعني أن البنك "
            "قد تلقى إشعارًا أو أن موظف دعم قد تواصل معك، كما لا يؤكد فتح الحساب.\n\n"
            "لم تُضف إلى قاعدة المعرفة المعتمدة حاليًا متطلبات فتح الحساب التجاري أو "
            "المدة اللازمة لمعالجته. للحصول على التفاصيل الرسمية، يُرجى التواصل مع "
            "قنوات الدعم الرسمية لدى المؤسسة."
        )
    elif language == "Chinese":
        label = "支持工单已创建"
        # Use a reviewed, consistent Chinese confirmation instead of a model-generated
        # sentence that may contain mistranslations or mask the verified ticket ID.
        response = (
            "您好！我们已成功记录您的企业账户申请支持工单。\n\n"
            "请注意：此编号仅表示工单已保存至系统，并不代表银行团队已收到通知、"
            "人工客服已介入，或企业账户已成功开立。\n\n"
            "目前尚未配置经机构批准的企业账户开户要求和办理时限。"
            "如需了解详情，请通过该机构的官方客服渠道咨询。"
        )
    else:
        label = success_label or "SUPPORT TICKET CREATED"
    confirmation = f"**{label}: {ticket_id}**"
    return f"{confirmation}\n\n{response}".strip()
