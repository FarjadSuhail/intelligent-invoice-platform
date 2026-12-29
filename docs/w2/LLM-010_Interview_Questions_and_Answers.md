# LLM-010 — Interview questions and answers
Steps 1–5 · Deterministic business validation

## Architecture and domain validation

### 1. What is the difference between schema and business validation?
Schema validation checks required keys, types and field formats. Business validation checks domain rules and relationships, such as net plus tax equaling gross. A schema-valid invoice may still violate financial rules.

### 2. Why use deterministic code rather than an LLM for financial checks?
Arithmetic and explicit policies can be implemented reproducibly, cheaply and with clear tests and audit trails. Use probabilistic models for language understanding and deterministic code for known rules.

### 3. Does financial consistency prove factual accuracy?
No. An invented net of 5000.00, tax of 950.00 and gross of 5950.00 is internally consistent but may not match the document. Source verification is separate.

### 4. Should an inconsistent gross be silently corrected?
No. Preserve the extracted value and report the discrepancy. Silent correction destroys traceability and may hide a legitimate adjustment or extraction error.

### 5. Does passing validation authorize payment?
No. Authentication, source verification, duplicate checks, authorization and payment approval are separate controls.

### 6. Why separate input schemas, output schemas and validation logic?
Each has a distinct responsibility. This improves independent testing, maintainability and reuse without depending on PDF parsing or an LLM provider.

## Monetary arithmetic

### 7. Why Decimal instead of float?
Binary floating point cannot exactly represent many decimal fractions. Decimal supports decimal arithmetic suitable for monetary calculations, subject to its context and rounding policy.

### 8. Why construct Decimal from a string?
Decimal("0.1") represents the intended decimal exactly; Decimal(0.1) imports the existing binary approximation.

### 9. Why calculate the absolute discrepancy?
A signed difference can be negative when the extracted gross is larger than expected. A greater-than-tolerance comparison would then miss the error. abs() detects both directions.

### 10. What happens at exactly 0.01 discrepancy?
It passes the current rule because the comparison is strictly greater than 0.01. This is a chosen prototype policy, not a universal accounting standard.

### 11. How are negative amounts handled?
The same arithmetic works for credit notes. For example, -100 plus -20 equals -120. Additional sign policies would require domain requirements.

### 12. Is Decimal arithmetic always exact?
No. Finite context precision can round large results or nonterminating calculations. Production systems need explicit amount bounds, precision and rounding policies.

### 13. Is calculate_gross_discrepancy a pure function?
It has no external side effects and returns a result based on inputs under a fixed Decimal context. That context is an implicit dependency.

## Python and Pydantic

### 14. What is a guard clause?
An early conditional return that handles a special case and avoids unnecessary nesting. Here it prevents Decimal(None).

### 15. What is type narrowing?
A type checker uses control flow to infer a more specific type. After returning when any monetary field is None, remaining fields can be treated as strings.

### 16. What does getattr do?
It retrieves an object's attribute by name. getattr(invoice, "supplier_name") is equivalent to invoice.supplier_name. Invalid names raise AttributeError unless a default is supplied.

### 17. What is the difference between append and extend?
append adds one object as an element. extend adds each element from an iterable. Using append on a list of issues would create nested lists; extend keeps the result flat.

### 18. Why use StrEnum for severity?
It provides a finite set of named string values, reducing inconsistent spellings and supporting typed APIs and serialization.

### 19. What is a nested Pydantic model?
A model containing another model as a field, such as list[ValidationIssue] inside InvoiceValidationResult.

### 20. What is a computed field?
A property derived from other attributes and included in serialization by Pydantic. requires_review is computed from bool(issues), not independently supplied.

### 21. Why derive the review decision?
It prevents inconsistent state, such as a nonempty error list with requires_review=False. The findings are the single source of truth.

### 22. What is the difference between required and non-null?
A required nullable field must appear in the input but may contain None. The extraction schema allows missing information explicitly; business rules decide whether that missing information needs review.

### 23. Why return an empty list rather than None?
It preserves a consistent list return contract and lets the orchestrator aggregate results without null checks.

## Business policies and error handling

### 24. Why use structured findings rather than a Boolean?
They identify what failed, severity, affected fields and a readable explanation. This supports UI highlighting, auditing and multiple findings.

### 25. Why separate error codes from messages?
Stable codes support machine logic. Messages can be edited or translated without breaking consumers. Our current code field is a string; an enum could constrain it further.

### 26. Why return findings rather than raise exceptions for inconsistent totals?
An inconsistent invoice is an expected business outcome. Exceptions are appropriate for technical failures such as unreadable PDFs or invalid provider responses. Findings let processing collect all ordinary rule violations.

### 27. What happens when tax is missing?
Return INCOMPLETE_TOTALS as a warning, skip arithmetic and require review. Do not invent tax or treat missing tax as zero.

### 28. How do you validate date order?
Parse the already validated ISO strings with date.fromisoformat and compare due_date against invoice_date. Equal dates pass; missing dates are handled by completeness checks.

### 29. Why aggregate findings instead of stopping at the first one?
Reviewers receive a complete assessment in one pass. Independent rules are easier to test and extend.

### 30. How does the review policy work?
Any error or warning requires review. This conservative policy is provisional and may change with customer requirements. No findings means eligible for further processing, not approved for payment.

## Project defense and evaluation

### 31. What did previous experiments reveal?
LLM-008 achieved 100% schema validity on five synthetic cases, but only 35/40 exact fields. TC-002 had fabricated tax, TC-004 preserved inconsistent source totals and TC-005 contained malicious values. The new rules are expected to flag gross discrepancies of 14.00, 30.00 and 999879.99 respectively. These validator outcomes have not yet been executed.

### 32. Does the validator prevent prompt injection?
No. It may detect inconsistent manipulated totals, but an attacker could produce schema-valid, internally consistent false values. Source verification and authorization boundaries remain necessary.

### 33. How would you test this module?
Use synthetic InvoiceExtraction objects without PDF or LLM calls. Cover exact totals, over- and under-stated gross, tolerance boundary, missing amounts, negative amounts, missing critical fields, equal and reversed dates, multiple findings, computed review decisions and unchanged input. These are proposed tests for Step 7, not completed tests.

### 34. What are the current limitations?
Simple net-plus-tax assumptions, fixed one-cent tolerance, two-decimal extraction format, no source verification, no actual currency membership check in the earlier schema, no explicit large-amount precision bound, and no confirmed local test execution. Integration and evaluation remain pending.

## Learner knowledge check recap

The learner scored 3/4. The missed concept was whether passing financial checks proves source accuracy. It does not. Remember: schema validity, internal consistency, factual correctness and authorization are distinct guarantees.

## Next lesson step

Step 6: connect validate_invoice to invoice_service.py and return extracted data alongside the validation result. Step 7: deterministic tests and evaluation. No implementation or test results for these steps are claimed here.
