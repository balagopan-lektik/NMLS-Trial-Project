# Design

## Context

See the proposal for motivation. `scraping.py` currently initializes EasyOCR at
startup and couples its recognition to browser interaction. The added
`ddddocr()` function reads a local file and prints its output, and is not
connected to the scraping flow.

## Goals / Non-Goals

**Goals:**
- Keep the OCR choice easy to change directly in the script.
- Isolate recognition from page interaction so another technique can be added
  without duplicating submission logic.

**Non-Goals:**
- Compare OCR engines, add automatic fallback, or integrate Web Unlocker.
- Change entity parsing or database behavior.

## Decisions

### Select a recognizer in the script

Use a top-level variable with ddddocr as the default and EasyOCR as an
alternative. Reject unknown selections explicitly. A command-line option or
environment variable would add configuration that the user did not request.

### Give recognizers the same interface

Each recognizer accepts the captured image bytes and returns recognized text.
Adapt the existing ddddocr function to consume those bytes and return its
result rather than reading a fixed file and printing. Avoid naming a function
so that it shadows the imported ddddocr module. Keep EasyOCR's existing
preprocessing and inference settings in its own recognizer; ddddocr can use
the captured image bytes directly. Initialize only the selected engine and
reuse its model across challenges. This avoids loading both models and lets
future techniques implement the same contract.

### Share browser interaction and failure handling

Keep screenshot capture, input, submission, and post-submission challenge
checking in a common browser flow. Empty recognition results, missing input or
submit controls, initialization errors, and recognition errors must be
reported as failures; they must not be interpreted as a cleared challenge.
Retain the existing gate check without claiming that OCR output alone proves
that a challenge was accepted. Do not submit a second engine's result.

### Declare standalone dependencies

Document and declare the dependencies needed to run the selected technique,
including ddddocr and the existing EasyOCR path, in the project's appropriate
dependency and usage documentation. Do not assume that a terminal Python
environment matches the editor's selected interpreter.

## Risks / Trade-offs

- [Recognition accuracy varies] The selected model may still fail; report the
  failure and stop processing that entity rather than silently retrying.
- [Challenge detection is limited] The existing image-visibility check may not
  identify every challenge type or prove the intended entity page loaded;
  avoid treating missing controls or recognition failures as success.
- [Model dependencies are large] Load only the chosen engine; retain documented
  installation steps for users who want to switch engines.
