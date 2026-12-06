# SPDX-License-Identifier: Apache-2.0
"""Scaffold smoke test — verifies the package is importable."""


def test_import() -> None:
    import gitnl.cli  # noqa: F401
