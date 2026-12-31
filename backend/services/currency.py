"""Indian Rupee (INR) currency and Indian numbering system formatting utilities."""

from __future__ import annotations


def format_indian_number(value: float | int, decimals: int = 0) -> str:
    """Format a number using the Indian numbering system (e.g., 12,34,567)."""
    num = float(value or 0.0)
    neg = num < 0
    num = abs(num)

    if decimals > 0:
        formatted = f"{num:.{decimals}f}"
        int_part, frac_part = formatted.split(".")
    else:
        int_part = f"{round(num):.0f}"
        frac_part = ""

    if len(int_part) > 3:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        grouped = ",".join(reversed(groups)) + "," + last3
    else:
        grouped = int_part

    result = f"{grouped}.{frac_part}" if frac_part else grouped
    return f"-{result}" if neg else result


def format_inr(value: float | int, decimals: int = 2, symbol: str = "₹") -> str:
    """Format a monetary amount in Indian Rupees (e.g., ₹1,23,456.78)."""
    num = float(value or 0.0)
    neg = num < 0
    formatted_num = format_indian_number(abs(num), decimals=decimals)
    return f"-{symbol}{formatted_num}" if neg else f"{symbol}{formatted_num}"
