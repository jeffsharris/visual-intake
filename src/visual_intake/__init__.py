"""Minimal API for document intake via OpenAI Responses."""

from .intake import IntakeDocument, VisualIntakeError, extract_output_text, open_document, parse_json_object

__all__ = [
    "IntakeDocument",
    "VisualIntakeError",
    "extract_output_text",
    "open_document",
    "parse_json_object",
]
