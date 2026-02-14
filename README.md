# visual-intake

`visual-intake` is a small utility for agents that need to read a PDF/image with the OpenAI Responses API.

It solves one job:
- Open one document
- Ask one or more prompts against that same document
- Clean up temporary uploaded files automatically

## Why agents use this

Agents often need source-grounded answers from files before they can continue a workflow.
This package provides a consistent and minimal interface for that step so each project does not reimplement file upload, image handling, and cleanup.

## Install

```bash
cd /Users/jeffharris/code/visual-intake
pip install .
```

Requirements:
- Python 3.9+
- `OPENAI_API_KEY` set in the environment

## Minimal Python API

```python
from visual_intake import open_document, extract_output_text

prompt = "Extract the key financial fields and return JSON."

with open_document("/path/to/document.pdf") as doc:
    response = doc.ask(prompt=prompt, model="gpt-5.1")

text = extract_output_text(response)
print(text)
```

Notes:
- Image files are sent as `input_image` data URLs.
- Non-image files (including PDFs) are uploaded via Files API and deleted when the document closes.

## CLI

```bash
visual-intake \
  --input /path/to/document.pdf \
  --prompt-file /path/to/prompt.txt \
  --model gpt-5.1 \
  --output /tmp/result.json
```

`--prompt` can be used instead of `--prompt-file`.

The output JSON includes:
- `output_text`: extracted text from the first model message
- `response`: full raw Responses API payload

## API Surface

Public objects are intentionally small:
- `open_document(path, api_key=None)`
- `IntakeDocument.ask(prompt, model="gpt-5.1", store=False)`
- `extract_output_text(response)`
- `parse_json_object(text)`
- `VisualIntakeError`

If a workflow needs richer behavior, build it on top of these primitives instead of extending core options.
