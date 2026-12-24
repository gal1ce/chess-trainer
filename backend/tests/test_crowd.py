from fastapi.testclient import TestClient

from app import crowd, db
from app.main import app

client = TestClient(app, base_url="http://127.0.0.1:8765")


def test_a_folder_of_faces(tmp_path):
    db.init()
    assert client.post("/api/crowd/folder", json={"dir": str(tmp_path / "none")}).status_code == 400
    assert client.post("/api/crowd/folder", json={"dir": str(tmp_path)}).status_code == 400
    (tmp_path / "secret.txt").write_text("no")
    (tmp_path / ".hidden.png").write_bytes(b"x")
    for i in range(40):
        (tmp_path / f"{i}.JPG").write_bytes(b"\xff\xd8%d" % i)
    a = client.post("/api/crowd/folder", json={"dir": str(tmp_path)}).json()
    assert a["n"] == 40 and a["v"]
    assert len({client.get(f"/api/crowd/{w}").content for w in a["some"]}) == len(a["some"]) == 7
    who = [f"l-p{i}" for i in range(60)]
    faces = {w: client.get(f"/api/crowd/{w}").content for w in who}
    assert len(set(faces.values())) > 15 and all(client.get(f"/api/crowd/{w}").content == f for w, f in faces.items())
    r = client.get("/api/crowd/..%2Fsecret.txt")          # leads out of /api/crowd: the app's own page answers
    assert r.content != b"no" and "text/html" in r.headers["content-type"]
    assert crowd.picture("../secret.txt") is None and crowd.picture("secret.txt") is None
    (tmp_path / "new.png").write_bytes(b"new")
    assert sum(client.get(f"/api/crowd/{w}").content != f for w, f in faces.items()) < 12
    b = client.post("/api/crowd/mix", json={}).json()
    assert b["v"] != a["v"] and sum(client.get(f"/api/crowd/{w}").content != f for w, f in faces.items()) > 40
    assert client.post("/api/crowd/mix", json={}, headers={"origin": "https://evil.example"}).status_code == 403
    assert client.post("/api/crowd/folder", json={"dir": ""}).json()["v"] is None and client.get("/api/crowd/l-p1").status_code == 404
