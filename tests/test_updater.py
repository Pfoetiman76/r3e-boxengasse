"""Updater-Tests (PitBoss-Stil, Qt-frei, ohne Netzwerk)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from suite.updater import _ver


def test_ver_parsing():
    assert _ver("v0.2.0.0") == (0, 2, 0, 0)
    assert _ver("0.2.0.0 Beta") == (0, 2, 0, 0)
    assert _ver("v1.2") == (1, 2)
    assert _ver("") == (0,)
    assert _ver(None) == (0,)


def test_ver_compare():
    assert _ver("v0.2.0.0") > _ver("0.1.0.0")
    assert _ver("v0.2.0.0") <= _ver("0.2.0.0")  # gleich -> kein Update
    assert _ver("v0.10.0.0") > _ver("v0.9.9.9")
    assert not (_ver("v0.1.0.0") > _ver("v0.2.0.0"))


def test_repo_set():
    from suite import updater
    assert "/" in updater.GITHUB_REPO
    assert updater.GITHUB_REPO == "Pfoetiman76/r3e-boxengasse"
