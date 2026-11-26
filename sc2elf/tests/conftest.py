"""Shared pytest fixtures."""

import shutil

import pytest


@pytest.fixture
def toolchain_ready():
    """Skip the test unless clang and lld are installed."""
    if shutil.which("clang") is None or shutil.which("ld.lld") is None:
        pytest.skip("clang and ld.lld are required for this test")
