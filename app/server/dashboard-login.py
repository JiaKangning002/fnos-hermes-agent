#!/usr/bin/env python3
"""Mint a Gateway Webapp window ticket as the application user."""
import contextlib
import json
import os
from pathlib import Path
import sys
import urllib.request


def main():
    port = int(sys.argv[1])
    if not 1 <= port <= 65535:
        raise ValueError("invalid webapp port")
    with contextlib.redirect_stdout(sys.stderr):
        from gateway import host_rendezvous as hr
        from gateway.webapp_listener import TOKEN_PATH
        record = hr.read_record(hr.ROLE_GATEWAY)
        home = Path(os.environ["HERMES_HOME"]).resolve()
        expected_pid = int(sys.argv[2])
        if record is None or record.pid != expected_pid or Path(record.home).resolve() != home:
            raise RuntimeError("Gateway host record is not ready; restart service and retry")
        # Gateway's host credential and browser credential have different scopes.
        # Read the browser token created by the running Gateway; never rotate it here.
        token = (home / TOKEN_PATH).read_text(encoding="utf-8-sig").strip()
        if not token:
            raise RuntimeError("Webapp browser credential is unavailable")
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/webapp/window-ticket",
            method="POST",
            headers={"X-Hermes-Session-Token": token},
        )
        # Loopback credentials must never follow a redirect or an environment proxy.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        with opener.open(request, timeout=8) as response:
            ticket = json.load(response)["ticket"]
    print(json.dumps({"ticket": ticket}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Never return host credentials or upstream response bodies to the caller.
        print(json.dumps({"error": "Webapp 登录票据暂不可用，请重启服务后重试。"}))
        sys.exit(1)
