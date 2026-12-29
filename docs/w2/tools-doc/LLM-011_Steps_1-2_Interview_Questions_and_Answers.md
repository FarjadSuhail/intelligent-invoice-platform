# LLM-011 — Interview Questions and Answers
## Steps 1–2: Tool calling fundamentals and contracts

## Previously covered knowledge check
**1. Who actually executes a Python function requested through tool calling?**
The application, not the LLM or JSON Schema. The model generates a request and the application controls execution.

**2. If the LLM requests a tool with valid arguments, should we always execute it?**
No. Authorization, business policies, allowlists and execution constraints must also be checked.

**3. Does every deterministic business rule need to become an LLM tool?**
No. Mandatory rules such as financial validation should normally be invoked directly by the application.

**4. Can a tool return information that the LLM did not previously know?**
Yes. Tools provide controlled access to external information, such as current supplier records.

## Previously covered interview questions — Step 2
**5. What is a tool definition?**
A machine-readable contract describing an available operation, its purpose and accepted arguments.

**6. What is the difference between a tool definition and a tool implementation?**
The definition describes what the model can request. The implementation contains executable application logic.

**7. Why use Pydantic for tool arguments?**
To generate JSON Schema, enforce runtime validation, improve type safety and reduce schema drift.

**8. Do valid tool arguments guarantee safe execution?**
No. Argument validation, authorization and execution policies are separate responsibilities.

**9. Why should tool descriptions be precise?**
The LLM relies on names, descriptions and parameter schemas to select an appropriate operation and construct arguments. An inaccurate description can mislead tool selection.

**10. Does min_length=1 prevent whitespace-only strings?**
No. Three spaces have length three. Additional validation is necessary.

**11. Why use a shared Pydantic base model?**
To centralize common configuration, reduce duplication and enforce consistent validation policies. In this lesson the refactor is optional.

**12. Does registering a tool definition execute the function?**
No. It advertises the operation to the model. The application must separately implement and control execution.

**13. Is a tool definition provider-independent?**
The concept is provider-independent, but native API representations vary. The gateway should handle provider-specific translation.

## Additional revision questions
**14. What is the difference between structured output and tool calling?**
Structured output returns data conforming to a contract. Tool calling requests an operation using a tool name and arguments. Both require independent validation.

**15. What is the typical tool calling lifecycle?**
Send messages and definitions, receive a tool request, validate and authorize, execute an allowlisted function, return the result to the model, and obtain a final answer or another bounded tool request.

**16. What does model_json_schema() do?**
It generates JSON Schema from a Pydantic model. It does not execute a function or guarantee the provider enforces every constraint.

**17. What does model_validate() do?**
It validates a Python object against a Pydantic model and returns a validated model or raises ValidationError.

**18. Why forbid extra fields in tool arguments?**
To reject unexpected parameters and enforce a clear input contract. This is not a substitute for authorization.

**19. What is schema drift?**
A mismatch between independently maintained schemas and implementation contracts. Generating the tool schema from Pydantic reduces duplication and drift.

**20. Why are supplier_id and invoice_number both needed for duplicate checking?**
Invoice numbers may be reused by different suppliers. The pair identifies the intended supplier-specific invoice lookup in our simplified design.

**21. Why is the purchase order number an input rather than the purpose of the tool?**
The caller already supplies the identifier. The tool retrieves details associated with it. Descriptions should reflect the operation's outcome.

**22. Why start with read-only tools?**
They simplify learning and reduce risks from unintended state changes. Read-only access still requires privacy and authorization controls.

**23. What is the difference between INVOICE_TOOLS and an execution registry?**
INVOICE_TOOLS is a list of definitions advertised to the model. An execution registry maps allowed names to actual functions and argument validators. The registry is not implemented yet.

**24. Can an LLM invent a tool name or supply invalid arguments?**
Yes. Treat tool requests as untrusted input, reject unknown names, validate arguments and enforce permissions before execution.

**25. How would you explain this architecture in an FDE interview?**
I separate model-facing tool contracts from executable business logic. Pydantic generates parameter schemas and independently validates returned arguments. An application-controlled allowlist and authorization layer will govern execution. For invoice processing, mandatory financial checks remain deterministic, while optional supplier and purchase-order lookups can be requested through tools.

## Current evidence and limitations
The learner implemented three argument models and three tool definitions. Static review found correct structure and two misleading descriptions, now corrected in the companion revision. No live tool call, registry, authorization layer or runtime tests have been verified. Whitespace-only arguments remain a known gap. Next: Step 3, gateway integration and model capability verification.
