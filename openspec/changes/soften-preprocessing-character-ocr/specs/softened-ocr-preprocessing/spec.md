# Spec Delta

## Purpose

Provides smooth grayscale and contrast-enhanced image preprocessing to prevent character fusion and improve EasyOCR recognition accuracy.

## ADDED Requirements

### Requirement: Grayscale Preservation Without Binarization
The system SHALL enhance contrast and upscale CAPTCHA images without applying hard black-and-white thresholding, preserving natural character edges.

#### Scenario: Preprocessing without fusing overlapping text
- **WHEN** CAPTCHA screenshot bytes are processed
- **THEN** the resulting image retains grayscale gradients and contrast without merging adjacent characters into solid blobs

### Requirement: Character-Level Non-Word Recognition
The system SHALL configure EasyOCR inference to treat text as discrete alphanumeric tokens (`paragraph=False`) rather than natural language sentences.

#### Scenario: Recognizing random alphanumeric strings
- **WHEN** EasyOCR evaluates the grayscale image
- **THEN** it performs inference without dictionary correction or word grouping
