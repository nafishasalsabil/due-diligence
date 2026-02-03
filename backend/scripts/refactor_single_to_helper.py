from __future__ import annotations

from pathlib import Path
import re
import sys

TARGET = Path("backend/src/api/answers.py")

SINGLE_FN_NAMES = [
    "generate_single_answer",
    "generate_single",
    "generate_answer",
]

HELPER_NAME = "_generate_single_answer_core"


def find_top_level_def(lines: list[str], fn_names: list[str]) -> tuple[int, str] | None:
    """
    Return (def_line_index, fn_name) for the first top-level `def <name>(` match.
    """
    for i, line in enumerate(lines):
        if not line.startswith("def "):
            continue
        m = re.match(r"^def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(", line)
        if not m:
            continue
        name = m.group(1)
        if name in fn_names:
            return i, name
    return None


def find_block_end(lines: list[str], start_def_idx: int) -> int:
    """
    Find the end of a top-level function block by scanning forward until the next
    top-level decorator '@' or top-level 'def '.
    Return the index (exclusive) of the block.
    """
    for j in range(start_def_idx + 1, len(lines)):
        if lines[j].startswith("@") or lines[j].startswith("def "):
            return j
    return len(lines)


def get_signature_line(lines: list[str], def_idx: int) -> str:
    return lines[def_idx]


def infer_params(sig_line: str) -> tuple[bool, bool]:
    """
    Returns (has_payload, has_request) based on signature text.
    We keep it simple: presence of 'payload' and 'request' tokens.
    """
    has_payload = "payload" in sig_line
    has_request = "request" in sig_line
    return has_payload, has_request


def replace_function_body_with_wrapper(lines: list[str], def_idx: int, end_idx: int, fn_name: str) -> list[str]:
    """
    Replace the body of the route function with a one-liner wrapper calling HELPER_NAME.
    Keep the original def line as-is.
    """
    sig_line = lines[def_idx]
    has_payload, has_request = infer_params(sig_line)

    indent = " " * 4  # standard
    if has_payload and has_request:
        wrapper = [f"{indent}return {HELPER_NAME}(payload, request)"]
    elif has_payload and not has_request:
        wrapper = [f"{indent}return {HELPER_NAME}(payload)"]
    elif (not has_payload) and has_request:
        wrapper = [f"{indent}return {HELPER_NAME}(request=request)"]
    else:
        wrapper = [f"{indent}return {HELPER_NAME}()"]

    # Preserve decorators above def (already in lines)
    # Keep def line and then overwrite everything until end_idx (exclusive)
    new_lines = []
    new_lines.extend(lines[:def_idx + 1])
    new_lines.extend(wrapper)
    # Ensure a blank line after function for readability
    new_lines.append("")
    new_lines.extend(lines[end_idx:])
    return new_lines


def insert_helper(lines: list[str], insert_at: int, body_lines: list[str], def_sig_line: str) -> list[str]:
    """
    Insert helper function before the route function.
    Helper signature matches route signature params (payload/request).
    Body is exactly the old route body (same indent preserved).
    """
    has_payload, has_request = infer_params(def_sig_line)

    if has_payload and has_request:
        helper_sig = f"def {HELPER_NAME}(payload, request):"
    elif has_payload and not has_request:
        helper_sig = f"def {HELPER_NAME}(payload):"
    elif (not has_payload) and has_request:
        helper_sig = f"def {HELPER_NAME}(*, request):"
    else:
        helper_sig = f"def {HELPER_NAME}():"

    helper = []
    helper.append("")
    helper.append(helper_sig)
    helper.append('    """Shared core for /generate-single-answer and /generate-all-answers."""')

    # Body lines already include 4-space indentation in most cases.
    # If the original body is empty or malformed, guard.
    if not body_lines:
        helper.append("    raise RuntimeError('Empty route body; cannot refactor automatically')")
    else:
        # Ensure helper has a blank line then body
        helper.append("")
        helper.extend(body_lines)

    helper.append("")
    return lines[:insert_at] + helper + lines[insert_at:]


def main() -> int:
    if not TARGET.exists():
        print(f"ERROR: {TARGET} not found. Run from repo root.", file=sys.stderr)
        return 1

    raw = TARGET.read_text(encoding="utf-8")
    lines = raw.splitlines()

    if any(line.startswith(f"def {HELPER_NAME}(") for line in lines):
        print(f"SKIP: {HELPER_NAME} already exists in {TARGET}")
        return 0

    found = find_top_level_def(lines, SINGLE_FN_NAMES)
    if not found:
        print(f"ERROR: Could not find single-answer function among: {SINGLE_FN_NAMES}", file=sys.stderr)
        return 1

    def_idx, fn_name = found
    end_idx = find_block_end(lines, def_idx)

    sig_line = get_signature_line(lines, def_idx)

    # Extract original body lines (exclude def line, stop before next top-level block)
    original_body = lines[def_idx + 1 : end_idx]

    # Remove leading blank line inside function body
    while original_body and original_body[0].strip() == "":
        original_body = original_body[1:]

    # Insert helper right before the route function def
    lines = insert_helper(lines, def_idx, original_body, sig_line)

    # After insertion, the original def has shifted downward by len(helper)
    # Re-find def location for the same function name.
    new_def_idx = None
    for i, line in enumerate(lines):
        if line.startswith(f"def {fn_name}("):
            new_def_idx = i
            break
    if new_def_idx is None:
        print("ERROR: After insert, could not re-find route function def", file=sys.stderr)
        return 1

    new_end_idx = find_block_end(lines, new_def_idx)

    # Replace route body with wrapper
    lines = replace_function_body_with_wrapper(lines, new_def_idx, new_end_idx, fn_name)

    TARGET.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"OK: Refactored {fn_name} -> {HELPER_NAME} in {TARGET}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
