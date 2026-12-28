"""Integration tests use isolated credentials and synthetic files only."""
from http.client import HTTPConnection
from io import BytesIO
import json
from pathlib import Path
import secrets
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from PIL import Image
import renderer
import server


def picture():
    data = BytesIO()
    Image.new("RGB", (95, 160), "#9555EE").save(data, format="PNG")
    return data.getvalue()


class StudioTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        self.password = secrets.token_urlsafe(24)
        admin = home / "admin.json"
        admin.write_text(json.dumps(server.credential("owner", self.password)))
        admin.chmod(0o600)
        self.app = server.Studio(home)
        self.addCleanup(self.app.close)
        http = server.LocalServer(("127.0.0.1", 0), server.Handler)
        self.addCleanup(http.server_close)
        http.studio = self.app
        self.port = http.server_port
        threading.Thread(target=http.serve_forever, daemon=True).start()
        self.addCleanup(http.shutdown)
        self.addCleanup(self.app.stop.set)
        # Exercise admission separately, without depending on the host's available storage.
        self.guard = patch.object(renderer, "check_space")
        self.guard.start()
        self.addCleanup(self.guard.stop)
        self.admin = self.login("owner")

    def request(self, path, body=None, cookie="", expected=200, **extra):
        client = HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Origin": f"http://127.0.0.1:{self.port}", "X-Studio":"1", "Cookie": cookie, **extra}
        method = "POST" if body is not None else "GET"
        if isinstance(body, dict):
            body = json.dumps(body)
        client.request(method, path, body, headers)
        res = client.getresponse()
        payload = res.read()
        client.close()
        self.assertEqual(res.status, expected, path)
        if res.getheader("Content-Type") == "application/json":
            payload = json.loads(payload)
        return payload, res.getheader("Set-Cookie", "").split(";")[0]

    def login(self, name, expected=200):
        return self.request("/api/login", dict(username=name,password=self.password), expected=expected)[1]

    def test_auth_and_isolation(self):
        self.assertIn(b'data-mode="local"', self.request("/")[0])
        self.assertIsNone(self.request("/api/state")[0]["user"])
        self.request("/api/create", {"title":"Mine"}, expected=401)
        self.request("/api/create", {"title":"Mine"}, self.admin, 403, Origin="https://example.org")
        self.request("/api/state", expected=403, Host="example.org")
        self.request("/admin.json", cookie=self.admin, expected=404)
        self.request("/api/register", dict(username="OWNER",password=self.password), expected=409)
        self.request("/api/register", dict(username="artist",password=self.password))
        self.login("artist",403)
        self.request("/api/approve", dict(username="artist"), self.admin)
        user = self.login("artist")
        self.request("/api/approve", dict(username="another"), user, 403)
        project = self.request("/api/create", {"title":"Test"}, user)[0]["id"]
        scene = self.request("/api/upload/"+project, picture(), user)[0]["id"]
        self.request("/media/"+scene+".png",cookie=self.admin,expected=404)
        self.request("/api/delete", {"id":scene}, self.admin,404)
        self.request("/api/upload/"+project,picture(),self.admin,404)
        self.request("/api/logout",{},user)
        self.request("/media/"+scene+".png",cookie=user,expected=401)
        self.request("/api/register", dict(username="other",password=self.password))
        self.request("/api/reject", dict(username="other"),self.admin)
        self.login("other",401)

    def test_storyboard(self):
        post = lambda action, data, status=200: self.request("/api/"+action,data,self.admin,status)[0]
        pid = post("create", {"title":"Test"})["id"]
        upload = "upload/" + pid
        post(upload,b"not an image",400)
        ids = [post(upload,picture())["id"] for _ in range(10)]
        post(upload,picture(),409)
        record = dict(id=ids[1],prompt="Wind",style="noir")
        post("save",record)
        post("move",dict(id=ids[1],direction=-1))
        project = self.request("/api/state",cookie=self.admin)[0]["projects"][0]
        self.assertEqual(project["scenes"][0]["prompt"], "Wind")
        self.assertEqual(project["scenes"][0]["style"], "noir")
        frame = self.request("/media/"+ids[0]+".png",cookie=self.admin)[0]
        self.assertEqual(Image.open(BytesIO(frame)).size,(384,704))
        post("delete",{"id":ids[-1]})
        post("deleteProject",{"id":pid})
        self.assertEqual(list(self.app.media.iterdir()),[])

    @patch.object(renderer, "ready", return_value=True)
    def test_single_worker_and_media(self, ready):
        post = lambda action, data, status=200: self.request("/api/"+action,data,self.admin,status)[0]
        pid = post("create",dict(title="Test"))["id"]
        shots = [dict(id=post("upload/"+pid,picture())["id"],style="film",prompt=str(i)) for i in range(3)]
        calls = []
        entered = threading.Event()
        def fixture(frame, target, prompt, style, cancelled, lock_fd):
            calls.append(prompt)
            entered.set()
            if prompt == "0":
                for _ in range(200):
                    if cancelled():
                        raise renderer.RenderError("Cancelled")
                    time.sleep(.02)
            target.write_bytes(b"0123456789")
        with patch.object(renderer,"render",side_effect=fixture):
            post("generate",shots[0])
            self.assertTrue(entered.wait(2))
            post("generate",shots[0],409)
            post("generate",shots[1])
            post("generate",shots[2])
            post("deleteProject",dict(id=pid),409)
            post("cancel",shots[1])
            self.assertEqual(calls,["0"])
            post("cancel",shots[0])
            for _ in range(100):
                rows = self.request("/api/state",cookie=self.admin)[0]["projects"][0]["scenes"]
                if rows[2]["status"] == "done":
                    break
                time.sleep(.02)
            self.assertEqual([r["status"] for r in rows],["cancelled","cancelled","done"])
            self.assertEqual(calls,["0","2"])
            url = "/media/"+shots[2]["id"]+".mp4"
            self.assertEqual(self.request(url,cookie=self.admin,expected=206,Range="bytes=2-5")[0],b"2345")
            self.request(url,expected=401)

    @patch.object(renderer, "ready", return_value=True)
    def test_storage_and_wait(self, ready):
        pid = self.request("/api/create", dict(title="Test"), self.admin)[0]["id"]
        with patch.object(server, "MEDIA_BUDGET", 1024):
            self.request("/api/upload/"+pid,picture(),self.admin,409)
        key = self.request("/api/upload/"+pid,picture(),self.admin)[0]["id"]
        self.guard.stop()
        with patch.object(renderer.shutil,"disk_usage") as usage, patch.object(renderer,"render") as gpu:
            usage.return_value.free = 15 * renderer.GIB
            self.request("/api/generate",dict(id=key,style="neon",prompt="Wave"),self.admin)
            def wait_for(status):
                for _ in range(100):
                    data = self.request("/api/state",cookie=self.admin)[0]
                    if data["projects"][0]["scenes"][0]["status"] == status:
                        return
                    time.sleep(.02)
                self.fail(status)
            wait_for("waiting")
            self.request("/api/cancel",dict(id=key),self.admin)
            wait_for("cancelled")
            gpu.assert_not_called()

    def test_space_guard(self):
        self.guard.stop()
        with patch.object(renderer.shutil,"disk_usage") as usage:
            usage.return_value.free = int(11.9*renderer.GIB)
            self.request("/api/create",dict(title="Test"),self.admin,400)
            usage.return_value.free = 15*renderer.GIB
            with self.assertRaises(renderer.RenderError):
                renderer.check_space(self.app.home,renderer.MIN_RENDER_FREE-12)


if __name__ == "__main__":
    unittest.main()
