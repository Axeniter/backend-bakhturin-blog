import subprocess
import time
import uuid

from api_client import create_post, new_account, request


def compose(*args):
    return subprocess.run(
        ["docker", "compose", *args], check=True, text=True, capture_output=True
    ).stdout


def main():
    _, pair = new_account()
    token = pair["access_token"]
    status, _, post = create_post(token)
    assert status == 201, post
    path = f"/api/posts/{post['id']}"
    tag = "ci-broker-" + uuid.uuid4().hex
    outage_path = None
    try:
        status, _, body = request("POST", path + "/comments", {"text": tag}, token=token)
        assert status == 201, body
        for _ in range(20):
            if tag in compose("logs", "--no-color", "notifier"):
                break
            time.sleep(1)
        else:
            raise AssertionError("Notifier did not log the event")

        compose("stop", "content-check")
        try:
            assert request("GET", "/api/posts/stats")[0] == 200
            status, headers, before = request("GET", "/api/posts/stats")
            assert status == 200 and headers["X-Cache"] == "HIT"

            status, _, outage_post = create_post(token)
            assert status == 201, outage_post
            outage_path = f"/api/posts/{outage_post['id']}"
            status, headers, after = request("GET", "/api/posts/stats")
            assert status == 200 and headers["X-Cache"] == "MISS"
            assert after["total_posts"] == before["total_posts"] + 1

            status, _, updated = request("PATCH", outage_path, {"title": "Updated during outage"}, token=token)
            assert status == 200, updated
            status, _, invalid = request("PATCH", outage_path, {"title": "   "}, token=token)
            assert status == 400 and invalid["field"] == "title", invalid

            status, _, body = request("POST", outage_path + "/comments", {"text": "outage"}, token=token)
            assert status == 503, body
            assert request("GET", outage_path + "/comments")[2] == []
            assert request("GET", path)[0] == 200
        finally:
            compose("up", "-d", "--wait", "--wait-timeout", "90", "content-check")

        assert request("POST", outage_path + "/comments", {"text": "recovered"}, token=token)[0] == 201

        compose("down")
        compose("up", "-d", "--wait", "--wait-timeout", "120")
        status, _, saved = request("GET", path)
        assert status == 200 and saved["id"] == post["id"]
        assert any(comment["text"] == tag for comment in request("GET", path + "/comments")[2])
        print("Broker, second-service failure and recovery, volume persistence: OK")
    finally:
        if outage_path is not None:
            request("DELETE", outage_path, token=token)
        request("DELETE", path, token=token)


if __name__ == "__main__":
    main()
