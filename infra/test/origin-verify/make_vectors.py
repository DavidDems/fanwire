"""Writes vectors.json: what botocore signs for the authorizer's request.

Run it only to add a case. It needs botocore, which the infra CI job lacks:

    docker run --rm --network none -v "<repo>/infra/test/origin-verify:/w" \\
        --entrypoint python public.ecr.aws/lambda/python:3.15 /w/make_vectors.py

It first checks botocore itself against `post-vanilla` of AWS's published
Signature Version 4 test suite. All credentials are AWS's documentation examples.
"""

import datetime
import json
import pathlib
from unittest import mock

import botocore
from botocore import auth
from botocore.awsrequest import AWSRequest
from botocore.credentials import Credentials

SECRET_KEY = "wJalrXUtnFEMI/K7MDENG+bPxRfiCYEXAMPLEKEY"
ARN = "arn:aws:secretsmanager:{}:123456789012:secret:OriginVerify-a1b2c3"
AWS_POST_VANILLA = (
    "AWS4-HMAC-SHA256 Credential=AKIDEXAMPLE/20150830/us-east-1/service/aws4_request, "
    "SignedHeaders=host;x-amz-date, "
    "Signature=5da7c1a2acd57cee7505fc6676e4e544621c30862966e37dddb68e92efbe5d6b"
)


def sign(now, url, service, region, key_id, token=None, data=b"", headers=None):
    at = datetime.datetime.strptime(now, "%Y%m%dT%H%M%SZ").replace(tzinfo=datetime.timezone.utc)
    request = AWSRequest("POST", url, data=data, headers=headers or {})
    with mock.patch.object(auth, "get_current_datetime", lambda *a, **k: at):
        auth.SigV4Auth(Credentials(key_id, SECRET_KEY, token), service, region).add_auth(request)
    return request.headers["Authorization"]


def case(name, now, region, token):
    body = json.dumps({"SecretId": ARN.format(region)})
    return {
        "name": name,
        "now": now,
        "env": {
            "AWS_REGION": region,
            "AWS_ACCESS_KEY_ID": "AKIAIOSFODNN7EXAMPLE",
            "AWS_SECRET_ACCESS_KEY": SECRET_KEY,
            **({"AWS_SESSION_TOKEN": token} if token else {}),
            "ORIGIN_VERIFY_SECRET_ARN": ARN.format(region),
        },
        "body": body,
        "authorization": sign(
            now,
            f"https://secretsmanager.{region}.amazonaws.com/",
            "secretsmanager",
            region,
            "AKIAIOSFODNN7EXAMPLE",
            token,
            body.encode(),
            {"Content-Type": "application/x-amz-json-1.1", "X-Amz-Target": "secretsmanager.GetSecretValue"},
        ),
    }


vanilla = sign("20150830T123600Z", "https://example.amazonaws.com/", "service", "us-east-1", "AKIDEXAMPLE")
assert vanilla == AWS_POST_VANILLA, vanilla

TOKEN = "IQoJb3JpZ2luX2VjEXAMPLE//////////wEaDGNhLWNlbnRyYWwtMSJ+TOKEN/with+every/base64==character"
vectors = {
    "botocore": botocore.__version__,
    "awsPostVanilla": vanilla,
    "cases": [
        case("with a session token, as in Lambda", "20261227T120000Z", "ca-central-1", TOKEN),
        case("without a session token", "20261227T120000Z", "ca-central-1", None),
        case("another region, one-digit month, day and time", "20270102T030405Z", "us-east-1", TOKEN),
    ],
}
path = pathlib.Path(__file__).with_name("vectors.json")
path.write_text(json.dumps(vectors, indent=2) + "\n", encoding="utf-8", newline="\n")
print(f"botocore {botocore.__version__}: {len(vectors['cases'])} cases")
