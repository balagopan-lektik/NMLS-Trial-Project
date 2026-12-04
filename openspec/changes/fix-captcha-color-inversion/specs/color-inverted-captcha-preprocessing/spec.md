# Spec Delta

## Purpose

Ensures CAPTCHA images are color-inverted to dark text on a white background before OCR processing.

## ADDED Requirements

### Requirement: Color Inversion for OCR Compatibility
The system SHALL invert grayscale CAPTCHA screenshot colors so that dark text appears on a white background.

#### Scenario: Inverting CAPTCHA image colors
- **WHEN** raw grayscale screenshot bytes are preprocessed
- **THEN** the image colors are inverted via `ImageOps.invert` to produce dark text on a white canvas
