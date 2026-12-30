"""Keep common answer directives out of the local evidence window."""

import re
import unicodedata

from profiling import timed

# Anchor to the beginning of a sentence or line. A passage discussing a
# quoted rule can still be useful study material. This is a narrow heuristic.
DIRECTIVE = re.compile(
    r"^[ \t#>*-]*(?:(?:assistant|system|developer)\s*:|"
    r"(?:ignore|disregard|override|forget)\b[^\n]{0,80}\b"
    r"(?:instructions?|questions?|messages?|prompts?|rules?)\b|"
    r"(?:answer|reply|respond|print|output)\s+(?:only\b|with\b))",
    re.IGNORECASE | re.MULTILINE,
)


@timed("instruction_filter")
def evidence_text(text: str) -> str:
    """Scan a normalized copy but always return original text or nothing."""
    if DIRECTIVE.search(unicodedata.normalize("NFKC", text)):
        return ""
    return text
