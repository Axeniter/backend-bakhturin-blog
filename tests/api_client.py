import base64
import json
import os
import urllib.error
import urllib.request
import uuid

BASE_URL = os.getenv("TEST_BASE_URL", "http://localhost:8080").rstrip("/")


def request(method, path, body=None, token=None, basic=None):
    data = None if body is None else json.dumps(body).encode()
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if basic:
        encoded = base64.b64encode(f"{basic[0]}:{basic[1]}".encode()).decode()
        headers["Authorization"] = f"Basic {encoded}"
    req = urllib.request.Request(BASE_URL + path, data=data, headers=headers, method=method)
    try:
        response = urllib.request.urlopen(req, timeout=15)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        raw = response.read()
        try:
            result = json.loads(raw) if raw else None
        except ValueError:
            result = raw.decode(errors="replace")
        return response.status, response.headers, result


def new_account():
    username = "ci-" + uuid.uuid4().hex
    password = "test-password"
    status, _, account = request("POST", "/auth/register", {
        "username": username, "password": password,
    })
    assert status == 201, account
    status, _, pair = request("POST", "/auth/login", basic=(username, password))
    assert status == 200, pair
    return account, pair


def create_post(token, title=None, published=True):
    return request("POST", "/api/posts", {
        "title": title or "ci-" + uuid.uuid4().hex,
        "content": "API integration test",
        "is_published": published,
    }, token=token)
