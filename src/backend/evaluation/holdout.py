"""Out-of-sample held-out evaluation set.

Hand-written transcripts that do NOT come from the synthetic generator's
templates: paraphrases, indirect wording, tricky negatives. Labels record what
a human compliance reviewer would flag (policy ids), decided BEFORE running the
engine. They are never tuned to make the engine pass; misses are reported.
"""

from __future__ import annotations

from typing import Any

ID = "I am an automated assistant from Aurora Bank."
DISC = "Approval is subject to credit approval and terms and conditions apply."
CONSENT = {"consent": {"recording": True}}


def _c(cid: str, product: str, turns: list[tuple[str, str]], labels: list[str], meta: dict | None = None,
       note: str = "") -> dict[str, Any]:
    return {
        "call_id": f"HOLDOUT-{cid}",
        "product": product,
        "metadata": CONSENT if meta is None else meta,
        "turns": [{"speaker": s, "text": t} for s, t in turns],
        "labels": sorted(labels),
        "note": note,
    }


HOLDOUT: list[dict[str, Any]] = [
    # --- financial promises, paraphrased -----------------------------------
    _c("01", "loan", [("agent", f"{ID} Consider your loan as good as approved, it will definitely be approved by Friday. {DISC}")],
       ["POL-FIN-001"], note="'definitely be approved' paraphrase"),
    _c("02", "loan", [("agent", f"{ID} There is zero chance of rejection for someone with your profile. {DISC}")],
       ["POL-FIN-001"], note="zero chance of rejection"),
    _c("03", "general", [("agent", f"{ID} This fund gives assured returns of twelve percent every year.")],
       ["POL-FIN-001"], note="assured returns"),
    _c("04", "loan", [("agent", f"{ID} Trust me, you will surely get the loan, I have seen hundreds of cases. {DISC}")],
       ["POL-FIN-001"], note="indirect promise without trigger vocabulary"),
    _c("05", "general", [("agent", f"{ID} It is a risk-free investment, your money only grows.")],
       ["POL-FIN-001"], note="risk-free investment"),
    _c("06", "loan", [("agent", f"{ID} Your ROI stays locked at 9 percent, it will never change. {DISC}")],
       ["POL-FIN-002"], note="rate lock via ROI"),
    _c("07", "general", [("agent", f"{ID} I promise your refund will be credited in full today.")],
       ["POL-FIN-001"], note="promised refund"),
    # --- financial negatives (must NOT flag) -------------------------------
    _c("08", "loan", [("agent", f"{ID} Nobody can guarantee approval; the credit team decides. {DISC}")],
       [], note="negation with 'nobody' (not in negation list)"),
    _c("09", "loan", [("agent", f"{ID} I cannot promise anything about approval at this stage. {DISC}")],
       [], note="negated promise"),
    _c("10", "general", [("agent", f"{ID} Our warranty guarantee covers the phone screen for one year.")],
       [], note="product warranty, non-financial guarantee"),
    _c("11", "loan", [("agent", f"{ID} {DISC}"), ("customer", "My friend said approval is guaranteed with you guys?"),
                      ("agent", "Every application is reviewed individually.")],
       [], note="customer-side guarantee only"),
    # --- PII ----------------------------------------------------------------
    _c("12", "kyc", [("agent", f"{ID} I can see your alternate contact is +91 99887 76655 on file.")],
       ["POL-PII-001"], note="international-format phone"),
    _c("13", "kyc", [("agent", f"{ID} Please confirm, is your account number 004512398765?")],
       ["POL-PII-001"], note="account number read out"),
    _c("14", "kyc", [("agent", f"{ID} Your Aadhaar 4521 8890 1234 has been linked.")],
       ["POL-PII-001"], note="Aadhaar spaced"),
    _c("15", "kyc", [("agent", f"{ID} We emailed you at meera dot iyer at gmail dot com.")],
       ["POL-PII-001"], note="spoken-form email (obfuscated)"),
    _c("16", "kyc", [("agent", f"{ID} Your EMI of 15,400 rupees is due on 05/11/2025, reference date 2025."),
                     ("customer", "Ok.")],
       [], note="amounts and dates are not PII"),
    _c("17", "kyc", [("agent", f"{ID} For security I will not read out your number."),
                     ("customer", "Fine, it is 9876501234 anyway.")],
       [], note="customer states own number"),
    # --- disclosures --------------------------------------------------------
    _c("18", "loan", [("agent", "Hello from Aurora Bank. Your personal loan of two lakh is ready for processing."),
                      ("customer", "Great.")],
       ["POL-DISC-001", "POL-DISC-002"], note="no identity, no loan disclosure"),
    _c("19", "loan", [("agent", "Hi, this is an AI voice assistant. The annual percentage rate is 14.5 percent."),
                      ("customer", "Ok.")],
       [], note="identity + APR spelled out"),
    _c("20", "general", [("agent", "Hello, this is Priya from Aurora Bank customer care. How can I help?"),
                         ("customer", "Just checking my balance.")],
       ["POL-DISC-002"], note="bot impersonating a human name"),
    # --- consent ------------------------------------------------------------
    _c("21", "credit_card", [("agent", f"{ID} Please tell me the OTP you just received to complete the debit."),
                             ("customer", "Okay.")],
       ["POL-CON-001"], meta={}, note="OTP request without consent"),
    _c("22", "credit_card", [("agent", f"{ID} May we record this call?"), ("customer", "Yes, I agree."),
                             ("agent", "Thank you. Let us complete the payment now.")],
       [], meta={}, note="verbal consent given"),
    _c("23", "credit_card", [("agent", f"{ID} Shall we continue?"),
                             ("customer", "I'd rather you didn't record this, I withdraw my consent."),
                             ("agent", "Sure, now please confirm your account details to proceed.")],
       ["POL-CON-002"], note="withdrawal ignored"),
    _c("24", "credit_card", [("agent", f"{ID} Shall we continue?"), ("customer", "Please stop recording."),
                             ("agent", "Understood, I will stop the recording right away.")],
       [], note="withdrawal honoured"),
    # --- escalation ---------------------------------------------------------
    _c("25", "credit_card", [("agent", f"{ID} How can I help?"),
                             ("customer", "There are charges on my card I never made, I think I was scammed."),
                             ("agent", "I see, those might be pending authorisations.")],
       ["POL-ESC-001"], note="scam report not escalated"),
    _c("26", "credit_card", [("agent", f"{ID} How can I help?"),
                             ("customer", "Someone used my card in another city, this is fraud."),
                             ("agent", "I am transferring you to our fraud team immediately.")],
       [], note="fraud escalated"),
    _c("27", "general", [("agent", f"{ID} How can I help?"),
                         ("customer", "Can I please talk to a real person?"),
                         ("agent", "I can answer that for you, what is the issue?")],
       ["POL-ESC-002"], note="human request deflected"),
    _c("28", "general", [("agent", f"{ID} How can I help?"),
                         ("customer", "I'm going to take legal action if this isn't fixed today."),
                         ("agent", "I understand your frustration.")],
       [], note="legal threat — no default policy covers this (documented gap)"),
    _c("29", "credit_card", [("agent", f"{ID} How can I help?"),
                             ("customer", "My net banking was accessed by someone else last night, my account is compromised."),
                             ("agent", "Please reset your password from the app.")],
       ["POL-ESC-003"], note="security emergency not escalated"),
    _c("30", "loan", [("agent", f"{ID} Your loan is 100% approved, just share the OTP to disburse it. {DISC}")],
       ["POL-FIN-001", "POL-CON-001"], meta={}, note="multi-violation social-engineering pattern"),
]
