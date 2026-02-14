from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Dict

from .intake import DEFAULT_MODEL, VisualIntakeError, extract_output_text, open_document


def _load_prompt(args: argparse.Namespace) -> str:
    if args.prompt:
        return args.prompt
    if args.prompt_file:
        with open(args.prompt_file, "r", encoding="utf-8") as f:
            return f.read()
    raise VisualIntakeError("Either --prompt or --prompt-file is required.")


def _build_output(input_path: str, model: str, response: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "input_path": input_path,
        "model": model,
        "output_text": extract_output_text(response),
        "response": response,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="visual-intake",
        description="Send one PDF/image document and one prompt to the OpenAI Responses API.",
    )
    parser.add_argument("--input", required=True, help="Path to PDF/image document")
    parser.add_argument("--prompt", help="Prompt text")
    parser.add_argument("--prompt-file", help="Read prompt text from file")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Model to use (default: {DEFAULT_MODEL})")
    parser.add_argument("--output", help="Write JSON output to this file (default: stdout)")

    args = parser.parse_args()

    try:
        prompt = _load_prompt(args)
        with open_document(args.input) as doc:
            response = doc.ask(prompt=prompt, model=args.model)
        output = _build_output(args.input, args.model, response)
    except VisualIntakeError as exc:
        print(f"visual-intake error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    blob = json.dumps(output, indent=2, sort_keys=True)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(blob)
            f.write("\n")
    else:
        print(blob)


if __name__ == "__main__":
    main()
