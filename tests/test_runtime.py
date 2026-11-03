from decimal import Decimal as D

import pytest

from backend.app.runtime.cobol_rt import SizeError, accept, edit, store


def test_rounding_half_away_from_zero():
    assert store("0.005", 7, 2, rounded=True) == D("0.01")
    assert store("0.005", 7, 2) == D("0.00")


def test_size_error_and_truncation():
    with pytest.raises(SizeError):
        store(10**7, 7, 2, size_error=True)
    assert store(12345678, 7, 0) == D(2345678)


def test_accept_truncates_to_field_size():
    assert accept("12.5", 2, 1) == D("12.0")
    assert accept("7.25", 2, 1) == D("7.2")
    assert accept("12345", 4, 0) == D(1234)


def test_edit():
    assert edit(0.05, "Z,ZZZ,ZZ9.99") == "        0.05"
    assert edit(8641.92, "Z,ZZZ,ZZ9.99") == "    8,641.92"
    assert edit(9999990, "Z,ZZZ,ZZ9.99") == "9,999,990.00"


def test_binary_bytes_and_wrap():
    from backend.app.runtime.cobol_rt import comp_bytes, wrap_binary
    assert comp_bytes(123, 4, 0, False) == bytes([0, 123])  # PIC 9(4) COMP, big endian
    assert comp_bytes(-123, 4, 0, True) == bytes([255, 133])  # PIC S9(4) COMP
    assert comp_bytes(123, 9, 0, False) == bytes([0, 0, 0, 123])
    assert comp_bytes(123, 4, 0, True, native=True) == bytes([123, 0])  # COMP-5 little endian
    assert wrap_binary(70000, 4, 0, True) == D(4464) and wrap_binary(100000, 4, 0, True) == D(-31072)
    assert wrap_binary(255, 3, 0, True, 1) == D(-1)  # BINARY-CHAR
