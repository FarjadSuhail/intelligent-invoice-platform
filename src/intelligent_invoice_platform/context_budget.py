def fits_context_window(
    input_tokens: int,
    reserved_output_tokens: int,
    context_window: int,
    safety_margin: int = 0,
) -> bool:
    if input_tokens < 0:
        raise ValueError("Input tokens cannot be negative")

    if reserved_output_tokens < 0:
        raise ValueError("Reserved output tokens cannot be negative")

    if context_window <= 0:
        raise ValueError("Context window must be positive")

    if safety_margin < 0:
        raise ValueError("Safety margin cannot be negative")

    total_tokens = (
        input_tokens
        + reserved_output_tokens
        + safety_margin
    )

    return total_tokens <= context_window