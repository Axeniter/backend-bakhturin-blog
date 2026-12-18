import json
import os
import time
import unittest
import urllib.request
import uuid

from api_client import BASE_URL, create_post, new_account, request


class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.account, cls.pair = new_account()
        cls.token = cls.pair["access_token"]

    def post(self, **kwargs):
        status, _, post = create_post(self.token, **kwargs)
        self.assertEqual(status, 201, post)
        self.addCleanup(request, "DELETE", f"/api/posts/{post['id']}", token=self.token)
        return post

    def test_create_and_read(self):
        title = "ci-search-" + uuid.uuid4().hex
        post = self.post(title=title)
        self.assertEqual(post["author_id"], self.account["id"])
        status, _, saved = request("GET", f"/api/posts/{post['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(saved, post)
        status, _, posts = request(
            "GET",
            f"/api/posts?q={title}&author_id={self.account['id']}&limit=1&offset=0",
        )
        self.assertEqual(status, 200)
        self.assertEqual([item["id"] for item in posts], [post["id"]])

    def test_missing_post(self):
        status, _, _ = request("GET", "/api/posts/2147483647")
        self.assertEqual(status, 404)

    def test_unauthorized_creation(self):
        status, _, _ = create_post(None)
        self.assertEqual(status, 401)

    def test_validation(self):
        status, _, _ = request(
            "POST", "/api/posts", {"title": "", "content": "test"}, token=self.token
        )
        self.assertEqual(status, 400)
        post = self.post()
        status, _, _ = request(
            "PATCH", f"/api/posts/{post['id']}", {"title": None}, token=self.token
        )
        self.assertEqual(status, 400)
        status, _, body = request(
            "POST", "/api/posts", {"title": "   ", "content": "test"}, token=self.token
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["field"], "title")

    def test_ownership_and_comments(self):
        post = self.post(published=False)
        path = f"/api/posts/{post['id']}"
        _, other = new_account()
        status, _, _ = request(
            "PATCH", path, {"title": "new"}, token=other["access_token"]
        )
        self.assertEqual(status, 404)
        status, _, _ = request("DELETE", path, token=other["access_token"])
        self.assertEqual(status, 404)
        status, _, _ = request(
            "POST", path + "/comments", {"text": "test"}, token=self.token
        )
        self.assertEqual(status, 409)
        status, _, _ = request("PATCH", path, {"is_published": True}, token=self.token)
        self.assertEqual(status, 200)
        self.assertEqual(
            request("PATCH", path, {"title": "new"}, token=other["access_token"])[0],
            403,
        )
        self.assertEqual(request("DELETE", path, token=other["access_token"])[0], 403)
        status, _, comment = request(
            "POST", path + "/comments", {"text": "test"}, token=self.token
        )
        self.assertEqual(status, 201)
        status, _, comments = request("GET", path + "/comments")
        self.assertEqual(status, 200)
        self.assertEqual(comments, [comment])

    def test_draft_privacy(self):
        title = "private-" + uuid.uuid4().hex
        _, other = new_account()
        strangers = [
            {},
            {"token": other["access_token"]},
            {
                "basic": (
                    os.getenv("ADMIN_USERNAME", "admin"),
                    os.getenv("ADMIN_PASSWORD", "pass"),
                )
            },
        ]
        _, _, before = request("GET", "/api/posts/stats")
        post = self.post(title=title, published=False)
        path = f"/api/posts/{post['id']}"
        query = "/api/posts?q=" + title + "&author_id=" + str(self.account["id"])
        for credentials in strangers:
            self.assertEqual(request("GET", path, **credentials)[0], 404)
            self.assertEqual(request("GET", path + "/comments", **credentials)[0], 404)
            self.assertEqual(request("GET", query, **credentials)[2], [])
            self.assertEqual(
                request("GET", "/api/posts/stats", **credentials)[2], before
            )

        self.assertEqual(request("GET", path, token=self.token)[0], 200)
        self.assertEqual(
            request("GET", query + "&is_published=false", token=self.token)[2], [post]
        )
        _, headers, own = request("GET", "/api/posts/stats", token=self.token)
        self.assertEqual(own["total_posts"], before["total_posts"] + 1)
        self.assertEqual(
            request("GET", "/api/posts/stats", token=self.token)[1]["X-Cache"], "HIT"
        )
        self.assertEqual(request("GET", "/api/posts/stats")[2], before)
        self.assertEqual(request("GET", path + "/comments", token=self.token)[0], 200)

        admin = strangers[-1]
        self.assertEqual(request("PATCH", path, {"title": "new"}, **admin)[0], 404)
        self.assertEqual(request("DELETE", path, **admin)[0], 404)

        self.assertEqual(
            request("PATCH", path, {"is_published": True}, token=self.token)[0], 200
        )
        self.assertEqual(request("GET", path)[0], 200)
        self.assertEqual(request("PATCH", path, {"title": title}, **admin)[0], 200)
        self.assertEqual(
            request("PATCH", path, {"is_published": False}, **admin)[0], 403
        )
        status, _, comment = request(
            "POST", path + "/comments", {"text": "test"}, token=self.token
        )
        self.assertEqual(status, 201)
        self.assertEqual(
            request("PATCH", path, {"is_published": False}, token=self.token)[0], 200
        )
        for credentials in strangers:
            self.assertEqual(request("GET", path, **credentials)[0], 404)
            self.assertEqual(request("GET", path + "/comments", **credentials)[0], 404)
        self.assertEqual(
            request("GET", path + "/comments", token=self.token)[2], [comment]
        )

    def test_private_sse(self):
        title = "private-sse-" + uuid.uuid4().hex
        with urllib.request.urlopen(BASE_URL + "/api/events", timeout=15) as stream:
            while stream.readline().strip():
                pass
            self.post(title=title, published=False)
            deadline = time.monotonic() + 15
            name = None
            while time.monotonic() < deadline:
                line = stream.readline()
                self.assertTrue(line, "SSE disconnected")
                self.assertNotIn(title.encode(), line)
                if line.startswith(b"event:"):
                    name = line.decode().split(":", 1)[1].strip()
                if line.startswith(b"data:") and name == "post.changed":
                    self.assertEqual(json.loads(line.decode().split(":", 1)[1]), {})
                    break
            else:
                self.fail("Private SSE invalidation not received")

    def test_cache_invalidation(self):
        post = self.post(published=False)
        path = f"/api/posts/{post['id']}"
        status, headers, initial = request("GET", "/api/posts/stats")
        self.assertEqual(status, 200)
        self.assertEqual(headers["X-Cache"], "MISS")
        status, headers, cached = request("GET", "/api/posts/stats")
        self.assertEqual(status, 200)
        self.assertEqual(headers["X-Cache"], "HIT")
        self.assertEqual(initial, cached)

        self.assertEqual(
            request("PATCH", path, {"is_published": True}, token=self.token)[0], 200
        )
        _, headers, after_patch = request("GET", "/api/posts/stats")
        self.assertEqual(headers["X-Cache"], "MISS")
        self.assertEqual(after_patch["published_posts"], initial["published_posts"] + 1)

        self.assertEqual(
            request(
                "POST", path + "/comments", {"text": "cache check"}, token=self.token
            )[0],
            201,
        )
        _, headers, after_comment = request("GET", "/api/posts/stats")
        self.assertEqual(headers["X-Cache"], "MISS")
        self.assertEqual(
            after_comment["total_comments"], after_patch["total_comments"] + 1
        )

        self.assertEqual(request("DELETE", path, token=self.token)[0], 204)
        _, headers, after_delete = request("GET", "/api/posts/stats")
        self.assertEqual(headers["X-Cache"], "MISS")
        self.assertEqual(after_delete["total_posts"], after_comment["total_posts"] - 1)
        self.assertEqual(
            after_delete["total_comments"], after_comment["total_comments"] - 1
        )

    def test_session(self):
        account, pair = new_account()
        status, _, me = request("GET", "/auth/me", token=pair["access_token"])
        self.assertEqual(status, 200)
        self.assertEqual(account, me)
        status, _, rotated = request(
            "POST", "/auth/refresh", {"refresh_token": pair["refresh_token"]}
        )
        self.assertEqual(status, 200)
        self.assertNotEqual(pair["refresh_token"], rotated["refresh_token"])
        self.assertEqual(
            request(
                "POST", "/auth/logout", {"refresh_token": rotated["refresh_token"]}
            )[0],
            204,
        )
        self.assertEqual(
            request(
                "POST", "/auth/refresh", {"refresh_token": rotated["refresh_token"]}
            )[0],
            401,
        )

    def test_sse(self):
        with urllib.request.urlopen(BASE_URL + "/api/events", timeout=15) as stream:
            self.assertIn("text/event-stream", stream.headers["Content-Type"])
            while stream.readline().strip():
                pass
            post = self.post()
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                line = stream.readline()
                self.assertTrue(line, "SSE disconnected")
                if line.startswith(b"data:") and f'"id": {post["id"]}'.encode() in line:
                    break
            else:
                self.fail("SSE event not received")

    def test_frontend_and_health(self):
        status, headers, page = request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("Content-Security-Policy", headers)
        self.assertIn('type="module"', page)
        self.assertEqual(headers["Cache-Control"], "no-cache")
        self.assertIn("/static/v2/app.js", page)
        status, headers, script = request("GET", "/static/v2/js/api.js")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-cache")
        self.assertIn("Bearer ", script)
        self.assertNotIn("Basic ", script)
        status, headers, data = request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual(data, {"status": "ok"})
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")


if __name__ == "__main__":
    unittest.main()
