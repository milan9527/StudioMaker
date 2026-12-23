"""Protection for processes that hold credentials while model-written code runs beside them."""
import ctypes


def hide_environment() -> None:
    """Mark this process non-dumpable, so others can't read its environment or memory through /proc."""
    ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE
