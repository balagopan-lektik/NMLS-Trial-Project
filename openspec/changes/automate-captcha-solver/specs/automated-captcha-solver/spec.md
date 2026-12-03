# Spec Delta

## Purpose

Enables automated resolution of CAPTCHA challenges encountered during web scraping by integrating solver APIs or model calls directly into the automation flow.

## ADDED Requirements

### Requirement: Automated CAPTCHA Challenge Resolution
The system SHALL detect CAPTCHA elements or challenge frames, capture challenge data, submit it to a solver service or vision model, and retrieve the solution without human intervention.

#### Scenario: Solving image CAPTCHAs automatically
- **WHEN** an image CAPTCHA element is detected on the page
- **THEN** the system screenshots the element, submits it to the solver API, and obtains the text solution

### Requirement: Form Filling and Submission
The system SHALL automatically input the retrieved CAPTCHA solution into the target form field and trigger form submission or validation.

#### Scenario: Submitting CAPTCHA solution
- **WHEN** a solution is returned by the solver service
- **THEN** the system fills the corresponding input field and clicks the submit button

### Requirement: Challenge Verification
The system SHALL verify that the CAPTCHA gate has been successfully cleared before resuming data scraping.

#### Scenario: Verifying successful bypass
- **WHEN** the CAPTCHA form is submitted
- **THEN** the system waits for network idle and ensures the challenge element is no longer visible
