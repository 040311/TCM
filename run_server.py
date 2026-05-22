# -*- coding: utf-8 -*-
"""Convenient local launcher for the TCM gynecology system.

Use this file instead of the Flask CLI when the current shell cannot import
the app module because it was launched from another directory.
"""

from __future__ import annotations

from app import app


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
