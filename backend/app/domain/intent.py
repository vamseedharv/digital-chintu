"""Domain-level concepts for intent routing — framework-independent, no
FastAPI/event-bus coupling. See docs/features/015_Intent_Router.md.

Routing approach: rule/keyword-based, not an on-device LLM. A handler's
`matcher` is a plain `str -> bool` predicate (built via `phrase_matcher()`
below) checked against the normalized utterance; the first registered
handler that matches wins. This is a deliberate, documented trade-off —
see 015's own doc for the full reasoning — not a placeholder for something
fancier: it's simple, has zero resource cost (matters on a Raspberry Pi),
needs no model download, and is fully deterministic and unit-testable
without any ML dependency. Its real limitation is that it only recognizes
utterances that actually contain a registered phrase — no paraphrase
generalization. Revisit once Phase 4/5 features reveal what real NLU
breadth is actually needed, not speculatively now.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass

_PUNCTUATION_RE = re.compile(r"[^\w\s]")
_WHITESPACE_RE = re.compile(r"\s+")


def normalize_text(text: str) -> str:
    """Lowercase, strip punctuation, and collapse whitespace — so
    "What time is it?" and "what   time is it" match the same registered
    phrase. Pure and side-effect-free; safe to call from anywhere."""
    stripped = _PUNCTUATION_RE.sub("", text.lower())
    return _WHITESPACE_RE.sub(" ", stripped).strip()


def phrase_matcher(*phrases: str) -> Callable[[str], bool]:
    """Builds a matcher that succeeds if any of `phrases` appears as a
    substring of the normalized utterance — e.g. `phrase_matcher("what
    time is it")` matches "Hey, what time is it right now?". Each phrase
    is itself normalized once, at registration time, not per call."""
    normalized_phrases = [normalize_text(phrase) for phrase in phrases]

    def matcher(text: str) -> bool:
        normalized = normalize_text(text)
        return any(phrase in normalized for phrase in normalized_phrases)

    return matcher


@dataclass(frozen=True)
class IntentHandler:
    """A single registered intent. `matcher` decides whether this handler
    applies to a given utterance; `handle` produces the response text for
    an utterance it matched. `handle` may do its own I/O (e.g. resolving
    the current app name from Settings) — it's called at most once per
    routed utterance, always synchronously from `IntentRouterService.route()`.
    """

    name: str
    matcher: Callable[[str], bool]
    handle: Callable[[str], str]


@dataclass(frozen=True)
class IntentRouteResult:
    """The outcome of routing one utterance. `recognized=False` means no
    registered handler matched — `intent_name` is `None` and
    `response_text` is a generic fallback, not an error."""

    source_text: str
    recognized: bool
    intent_name: str | None
    response_text: str
