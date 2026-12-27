# Inline source of the origin-verify authorizer (app-stack.ts). At most 4,096 characters.
# It signs its one AWS request itself (Signature Version 4): importing boto3 and building
# a client was most of the cold start. Tests: infra/test/origin-verify-authorizer.test.ts.
import hashlib
import hmac
import http.client
import json
import os
import ssl
import time

_status = None
try:
    _region = os.environ['AWS_REGION']
    _host = f'secretsmanager.{_region}.amazonaws.com'
    _body = json.dumps({'SecretId': os.environ['ORIGIN_VERIFY_SECRET_ARN']}).encode()
    _now = time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())
    _headers = {
        'content-type': 'application/x-amz-json-1.1',
        'host': _host,
        'x-amz-date': _now,
        'x-amz-target': 'secretsmanager.GetSecretValue',
    }
    if os.environ.get('AWS_SESSION_TOKEN'):
        _headers['x-amz-security-token'] = os.environ['AWS_SESSION_TOKEN']

    _names = sorted(_headers)
    _signed = ';'.join(_names)
    _lines = [f'{_name}:{_headers[_name]}' for _name in _names]
    _request = '\n'.join(['POST', '/', '', *_lines, '', _signed, hashlib.sha256(_body).hexdigest()])
    _scope = f'{_now[:8]}/{_region}/secretsmanager/aws4_request'
    _text = '\n'.join(['AWS4-HMAC-SHA256', _now, _scope, hashlib.sha256(_request.encode()).hexdigest()])
    _key = ('AWS4' + os.environ['AWS_SECRET_ACCESS_KEY']).encode()
    for _part in _scope.split('/'):
        _key = hmac.digest(_key, _part.encode(), 'sha256')
    _headers['authorization'] = (
        f"AWS4-HMAC-SHA256 Credential={os.environ['AWS_ACCESS_KEY_ID']}/{_scope}, "
        f"SignedHeaders={_signed}, Signature={hmac.digest(_key, _text.encode(), 'sha256').hex()}"
    )

    # The default context verifies the certificate and the host name.
    _context = ssl.create_default_context()
    for _last in (False, True):
        try:
            _connection = http.client.HTTPSConnection(_host, timeout=2, context=_context)
            _connection.request('POST', '/', _body, _headers)
            _response = _connection.getresponse()
            _status = _response.status
            _answer = _response.read()
            _connection.close()
            break
        except OSError:  # A network failure: once more, then give up.
            if _last:
                raise
    if _status != 200:
        raise ValueError
    _secret = json.loads(_answer)['SecretString']
    if not isinstance(_secret, str) or not _secret.strip():
        raise ValueError
except Exception as _error:
    # Fail the load, so no request is ever compared. The original text could quote a header
    # or the answer, so only its type is logged.
    raise RuntimeError(f'origin-verify secret not read: {type(_error).__name__}, HTTP {_status}') from None

_expected = _secret


def handler(event, context):
    got = (event.get('headers') or {}).get('x-origin-verify', '')
    return {'isAuthorized': hmac.compare_digest(got.encode(), _expected.encode())}
