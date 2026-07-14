"""Unit tests for attachment parsing."""

from __future__ import annotations

import base64

import pytest

from src.core.exceptions import ValidationError
from src.utils.file_parser import parse_attachment


def test_parse_image_returns_base64():
    data = b"\x89PNG\r\n\x1a\n fake image bytes"
    result = parse_attachment(data, "pic.png", "image/png")
    assert result.image_base64 == base64.b64encode(data).decode("ascii")
    assert result.extracted_text is None


def test_unsupported_type_raises():
    with pytest.raises(ValidationError):
        parse_attachment(b"data", "file.exe", "application/x-msdownload")
