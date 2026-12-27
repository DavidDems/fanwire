"""Runs the authorizer's inline source with a fake AWS and prints what it did.

origin-verify-authorizer.test.ts takes the source from the synthesized template
and passes it here as JSON on stdin: {source, env, now, answer, events}.
`answer` is {status, body}, plus {raises: <OSError text>, at: connect|read} for
a network failure of every request, or of the first `times` requests only.
Standard library only: CI's infra job has Python but no botocore.
"""

import calendar
import http.client
import io
import json
import os
import ssl
import sys
import time
import traceback

job = json.load(sys.stdin.buffer)
answer = job["answer"]
connections = []


def fail(at):
    if answer.get("at") == at and len(connections) <= answer.get("times", len(connections)):
        raise OSError(answer["raises"])


class FakeResponse(io.BytesIO):
    status = answer.get("status")
    reason = ""

    def read(self, *args):
        fail("read")
        return super().read(*args)


class FakeConnection:
    def __init__(self, host, port=None, *, timeout=None, context=None, **_):
        self.seen = {
            "host": host,
            "port": port,
            "timeout": timeout,
            "verifiesCertificate": context is not None and context.verify_mode == ssl.CERT_REQUIRED,
            "verifiesHostName": context is not None and context.check_hostname,
            "requests": [],
        }
        connections.append(self.seen)

    def request(self, method, url, body=None, headers=None, **_):
        body = body.decode() if isinstance(body, bytes) else body
        self.seen["requests"].append(
            {"method": method, "url": url, "body": body, "headers": {k.lower(): v for k, v in (headers or {}).items()}}
        )
        fail("connect")

    def getresponse(self):
        return FakeResponse(answer.get("body", "").encode())

    def close(self):
        pass


http.client.HTTPSConnection = FakeConnection
fixed = calendar.timegm(time.strptime(job["now"], "%Y%m%dT%H%M%SZ"))
real_gmtime = time.gmtime
time.gmtime = lambda seconds=None: real_gmtime(fixed if seconds is None else seconds)
for name in [n for n in os.environ if n.startswith("AWS_")]:
    del os.environ[name]
os.environ.update(job["env"])

before = set(sys.modules)
module = {"__name__": "index"}
error = None
try:
    exec(compile(job["source"], "index.py", "exec"), module)
except Exception:
    error = traceback.format_exc()

at_load = sum(len(c["requests"]) for c in connections)
results = [] if error else [module["handler"](event, None) for event in job["events"]]

json.dump(
    {
        "error": error,
        "hasExpected": "_expected" in module,
        "connections": connections,
        "requestsAtLoad": at_load,
        "requestsAfterHandler": sum(len(c["requests"]) for c in connections),
        "results": results,
        "importedSdk": sorted(m for m in set(sys.modules) - before if m.split(".")[0] in ("boto3", "botocore")),
    },
    sys.stdout,
)
