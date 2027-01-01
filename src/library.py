"""LIBRARY: made from SOURCE by `fang build --lib`. Needs nothing but Python (CPython 3.8 or later) and the compiled library next to this file.

Slices of numbers take lists, tuples and whatever else gives numbers. What has the buffer protocol (array.array, bytes, NumPy arrays of the same
type of number, one-dimensional and without gaps) is used where it lies, without a copy; where the Fang function takes a `[mut]` slice it has to be
such a thing, and is written into. Lists of numbers come back as `list`, those of `u8` as `bytes`. A mistake inside the library (an index out of
bounds, an overflow, a broken contract, `panic`) raises FangError, and the library can go on being used. Other threads run during a call; calls
from several threads run one after the other.
"""
import array as _array
import builtins as _py
import ctypes as _ct
import operator as _op
import os as _os
import sys as _sys


class FangError(Exception):
    """The library stopped the call because of a mistake in it or in what it was given."""


_file = {"win32": "LIBRARY.dll", "darwin": "libLIBRARY.dylib"}.get(_sys.platform, "libLIBRARY.so")
_lib = _ct.CDLL(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), _file))
_lib.LIBRARY_error.restype = _ct.c_char_p
_lib.LIBRARY_error.argtypes = []
_lib.LIBRARY_free.restype = None
_lib.LIBRARY_free.argtypes = [_ct.c_void_p]
_ref = _ct.byref
_KIND = {"b": _ct.c_int8, "B": _ct.c_uint8, "h": _ct.c_int16, "H": _ct.c_uint16, "i": _ct.c_int32, "I": _ct.c_uint32, "q": _ct.c_int64,
         "Q": _ct.c_uint64, "f": _ct.c_float, "d": _ct.c_double}
# which letters of the buffer protocol stand for the same kind of number, if the size is the same, too
_SAME = {"b": "bhilqn", "B": "BHILQN", "f": "f", "d": "d"}
_SAME.update({c: _SAME["b"] for c in "hiq"})
_SAME.update({c: _SAME["B"] for c in "HIQ"})
_ORDER = "@=" + ("<" if _sys.byteorder == "little" else ">")


class _Buffer(_ct.Structure):  # Py_buffer
    _fields_ = [("buf", _ct.c_void_p), ("obj", _ct.c_void_p), ("len", _ct.c_ssize_t), ("itemsize", _ct.c_ssize_t), ("readonly", _ct.c_int),
                ("ndim", _ct.c_int), ("format", _ct.c_char_p), ("shape", _ct.POINTER(_ct.c_ssize_t)), ("strides", _ct.POINTER(_ct.c_ssize_t)),
                ("suboffsets", _ct.POINTER(_ct.c_ssize_t)), ("internal", _ct.c_void_p)]


_get = _ct.pythonapi.PyObject_GetBuffer
_get.restype = _ct.c_int
_get.argtypes = [_ct.py_object, _ct.c_void_p, _ct.c_int]
_release = _ct.pythonapi.PyBuffer_Release
_release.restype = None
_release.argtypes = [_ct.c_void_p]


def _take(name, types):
    f = _py.getattr(_lib, name)
    f.restype = _ct.c_int
    f.argtypes = types
    return f


def _fail(code):
    why = _lib.LIBRARY_error().decode("utf-8", "replace")
    raise (FangError if code == 1 else ValueError)(why)


def _wrong(what, x, want):
    return TypeError(f"{what}: {want} is needed, not {_py.type(x).__name__}")


def _int(x, low, high, what):
    if _py.type(x) is not _py.int:
        try: x = _op.index(x)
        except TypeError: raise _wrong(what, x, "a whole number") from None
    if low <= x <= high: return x
    raise OverflowError(f"{what}: {x} is not between {low} and {high}")


def _float(x, what):
    if _py.type(x) is _py.float: return x
    if _py.isinstance(x, (_py.str, _py.bytes, _py.bytearray)) or not (_py.hasattr(x, "__float__") or _py.hasattr(x, "__index__")): raise _wrong(what, x, "a number")
    return _py.float(x)


def _bool(x, what):
    if x is True or x is False: return x
    if _py.type(x).__name__ in ("bool", "bool_"): return _py.bool(x)
    raise _wrong(what, x, "True or False")


def _text(x, what):
    if not _py.isinstance(x, _py.str): raise _wrong(what, x, "str")
    b = x.encode()
    return b, _py.len(b)


def _slice(x, code, write, hold, what):
    """Address and length of numbers. What goes into `hold` has to be released after the call."""
    size = _ct.sizeof(_KIND[code])
    if _py.type(x) is not _py.list and _py.type(x) is not _py.tuple:
        b = _Buffer()
        try: _get(x, _ref(b), 0x3D if write else 0x3C)  # without gaps, with its format, and to be written if it has to be
        except (BufferError, TypeError, ValueError):
            if write: raise TypeError(f"{what}: the library writes into it, which needs numbers that lie side by side and may be changed (array.array, a NumPy array), not {_py.type(x).__name__}") from None
        else:
            hold.append(b)
            form = (b.format or b"B").decode("ascii", "replace")
            if form[:1] in ("@", "=", "<", ">", "!") and (form[0] in _ORDER): form = form[1:]
            if b.ndim != 1: raise ValueError(f"{what}: one row of numbers is needed, and this has {b.ndim} dimensions")
            if _py.len(form) == 1 and form in _SAME[code] and b.itemsize == size:
                if b.len == 0 or b.buf % size == 0: return b.buf, b.len // size
                if not write: return _keep(_array.array(code, _ct.string_at(b.buf, b.len)), hold)  # an address that no number has
                raise TypeError(f"{what}: the library writes into it, and it begins at an address that is not a multiple of {size}")
            if write: raise TypeError(f"{what}: the library writes numbers of the kind '{code}' ({size * 8} bits) into it, and this holds '{form}' ({b.itemsize * 8} bits)")
        try: x = _py.iter(x)
        except TypeError: raise _wrong(what, x, "a list or an array of numbers") from None
    elif write: raise TypeError(f"{what}: the library writes into it, which does not work with a {_py.type(x).__name__}: give it an array.array or a NumPy array")
    try: return _keep(_array.array(code, x), hold)
    except (TypeError, OverflowError) as e: raise _py.type(e)(f"{what}: {e}") from None


def _keep(a, hold):  # the buffer keeps the array, too
    b = _Buffer()
    _get(a, _ref(b), 0x3C)
    hold.append(b)
    return b.buf, _py.len(a)


def _read_text(p, n):
    try: return _ct.string_at(p, n).decode()
    finally: _lib.LIBRARY_free(p)


def _read_list(p, n, code):
    try: return _ct.string_at(p, n) if code == "B" else (_KIND[code] * n).from_address(p.value)[:]
    finally: _lib.LIBRARY_free(p)
