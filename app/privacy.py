"""Redact credentials before storage. These patterns never classify support topics."""

import re

SECRET = re.compile(
    r"(?i)\b(?:otp|cvv|pin|password|passcode|one[ -]?time (?:password|code|pin)|"
    r"verification code|security code|authentication code)\b|ओटीपी|सीवीवी|पासवर्ड|"
    r"(?:\d[ -]?){13,19}|(?<!\d)\d{6}(?!\d)"
)


WITHHELD = "Sensitive credentials withheld (OTP or card)"


def sanitize(text):
    return WITHHELD if SECRET.search(text) else text.strip()
