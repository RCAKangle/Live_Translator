from __future__ import annotations

from dataclasses import dataclass, field

from packages.contracts import SegmentState, TranscriptSegment

_TERMINAL_PUNCTUATION = (".", "!", "?", "。", "！", "？")


@dataclass(slots=True)
class ContextPreparation:
    source_text: str
    context_window: list[str]
    stitched: bool = False


@dataclass(slots=True)
class TranslationContextStitcher:
    max_context_items: int = 3
    short_sentence_threshold: int = 12
    enable_short_sentence_merge: bool = True
    enable_punctuation_completion: bool = True
    _history: list[str] = field(init=False, default_factory=list)

    def prepare(self, segment: TranscriptSegment) -> ContextPreparation:
        normalized = self._normalize_text(segment.text)
        context_window = list(self._history[-self.max_context_items :])
        stitched = False

        if segment.state == SegmentState.FINAL:
            normalized = self._complete_terminal_punctuation(normalized)
            if self.enable_short_sentence_merge and context_window:
                previous = context_window[-1]
                if self._is_short_sentence(previous):
                    normalized = f"{previous} {normalized}".strip()
                    stitched = True
            self._append_history(self._complete_terminal_punctuation(self._normalize_text(segment.text)))

        return ContextPreparation(
            source_text=normalized,
            context_window=context_window,
            stitched=stitched,
        )

    def _append_history(self, text: str) -> None:
        if not text:
            return
        self._history.append(text)

    def _normalize_text(self, text: str) -> str:
        return " ".join(text.strip().split())

    def _complete_terminal_punctuation(self, text: str) -> str:
        if not text:
            return text
        if not self.enable_punctuation_completion:
            return text
        if text.endswith(_TERMINAL_PUNCTUATION):
            return text
        return f"{text}."

    def _is_short_sentence(self, text: str) -> bool:
        content = text.rstrip("".join(_TERMINAL_PUNCTUATION)).strip()
        return len(content) > 0 and len(content) <= self.short_sentence_threshold

