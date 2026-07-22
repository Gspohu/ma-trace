#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""JSON bridge for the web front. Reads a request on stdin, writes the plan on stdout"""

import contextlib
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cli.engine import EXPECTED, plan_from_request


def _run(request):
    """Plan the loop while nothing at all is allowed to reach the real stdout.

    The caller parses stdout as json, and a single stray print anywhere down the call
    stack would corrupt the answer. No library is trusted to stay quiet : stdout is
    swapped for a buffer, then forwarded to stderr once the trace is writen"""
    captured = io.StringIO()

    with contextlib.redirect_stdout(captured):
        result = plan_from_request(
            request, log=lambda message: print(message, file=sys.stderr))

    noise = captured.getvalue()
    if (noise):
        sys.stderr.write(noise)

    return result


MAX_STDIN = 16 * 1024 * 1024


def main():
    raw = sys.stdin.read(MAX_STDIN + 1)
    if (len(raw) > MAX_STDIN):
        json.dump({"error": "requete trop volumineuse"}, sys.stdout)
        return 1

    try:
        request = json.loads(raw)
    except ValueError as exc:
        json.dump({"error": "requete illisible : %s" % exc}, sys.stdout)
        return 1

    try:
        result = _run(request)
    except EXPECTED as exc:
        json.dump({"error": str(exc)}, sys.stdout)
        return 1

    json.dump(result, sys.stdout, ensure_ascii=False)
    return 0


if (__name__ == "__main__"):
    raise SystemExit(main())
