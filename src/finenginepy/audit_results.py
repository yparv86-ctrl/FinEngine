"""Result rules for the local ledger smoke test."""
from enum import StrEnum


class Result(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    ERROR = "ERROR"
    SKIP = "SKIP"


def denied_attempt(operation, *, filtered=False, control=False):
    if not control:
        return Result.SKIP
    try:
        rows = operation()
    except Exception as exc:
        return Result.PASS if getattr(exc, "code", None) == "42501" else Result.ERROR
    if not isinstance(rows, list):
        return Result.ERROR
    return Result.PASS if filtered and not rows else Result.FAIL


def isolation(owner, reader, owner_before, reader_rows, owner_after):
    if owner == reader or not owner_before or not owner_after:
        return Result.SKIP
    return Result.FAIL if reader_rows else Result.PASS


def exit_status(results):
    return int(any(result != Result.PASS for result in results))
