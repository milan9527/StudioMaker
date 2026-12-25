"""Corrections as edits: a model that improves its own code sends the changed passages instead of writing all of it again."""
import re

from .models import ModelError

HOW = """Send your changes as edits, not the whole code, unless most of it changes. Each edit is a block of exactly this form, with enough unchanged text in SEARCH to occur only once:
<<<<<<< SEARCH
lines exactly as they are now
=======
lines as they should be
>>>>>>> REPLACE
If you do rewrite everything, reply with the complete code in a single code block instead."""

_EDIT = re.compile(r"^<{5,9} ?SEARCH\s*?\n(.*?)^={5,9}\s*?\n(.*?)^>{5,9} ?REPLACE", re.S | re.M)


class EditError(ValueError):
    """The edits do not fit the code; the message is meant for the model."""


def present(text: str) -> bool:
    return bool(_EDIT.search(text))


def apply(code: str, text: str) -> str:
    """The code after all edits in a reply."""
    for number, (old, new) in enumerate(_EDIT.findall(text), 1):
        old, new = old.rstrip("\n"), new.rstrip("\n")
        if not old.strip():
            raise EditError(f"edit {number}: SEARCH is empty")
        found = code.count(old)
        if found != 1:       # forgive differences in trailing spaces
            loose = re.compile(r"[ \t]*\n".join(re.escape(line.rstrip()) for line in old.split("\n")) + r"[ \t]*(?=\n|\Z)")
            matches = list(loose.finditer(code))
            if len(matches) != 1:
                raise EditError(f"edit {number}: SEARCH occurs {max(found, len(matches))} times in the code instead of once: {old.strip().splitlines()[0][:120]}")
            code = code[:matches[0].start()] + new + code[matches[0].end():]
        else:
            code = code.replace(old, new)
    return code


def whole(ask, messages: list, text: str, extract) -> tuple[list, str]:
    """The complete document in a reply. A reply without one, such as a plan or a promise, is asked for once more."""
    try:
        return messages, extract(text)
    except ModelError as exc:
        messages, text = ask(messages + [{"role": "user", "content": f"{exc}: your last reply did not contain the complete code. Reply with nothing but the complete code in a single code block."}])
        return messages, extract(text)


def revise(ask, messages: list, code: str, extract, may_approve: bool = False) -> tuple[list, str | None]:
    """Ask for a correction of code. Returns (conversation, new code), or None for the code if the model approves it as it is.

    ask(messages) returns (conversation with the reply, text of the reply); extract(text) reads a complete document from a reply.
    """
    messages, text = ask(messages)
    if may_approve and not present(text) and "```" not in text and "APPROVED" in text:
        return messages, None
    if not present(text):
        return whole(ask, messages, text, extract)
    try:
        return messages, apply(code, text)
    except EditError as exc:
        messages, text = ask(messages + [{"role": "user", "content": f"{exc}. Nothing was changed. Reply with the complete new code in a single code block, without edits."}])
        return messages, extract(text)
