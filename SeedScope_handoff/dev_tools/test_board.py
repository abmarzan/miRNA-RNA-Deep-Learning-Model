"""Seed Runner world board (hf-space/seedscope_account/board.py): opt-in, names, country, plausibility, filters,
privacy (leave, account deletion, export) and owner moderation.

Run: python test_board.py   (set SEEDSCOPE_HF_SPACE to the hf-space folder if it is not next to this repo)
"""
import os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
for cand in (os.environ.get("SEEDSCOPE_HF_SPACE", ""), r"E:\1. Github\3. portfolio-source\hf-space",
             os.path.join(HERE, "..", "..", "..", "portfolio-source", "hf-space")):
    if cand and os.path.isdir(cand):
        sys.path.insert(0, cand)
        break
from seedscope_account import create_app
from seedscope_account.settings import Settings
from seedscope_account.board import suggest_name, check_run
from seedscope_account.service import ServiceError

NOW = [1_790_000_000.0]                     # a fixed clock the test can move forward
clock = lambda: NOW[0]


class FakeGeo:
    table = {"8.8.8.8": "BD", "9.9.9.9": "DE", "1.1.1.1": "ZZ"}
    def country(self, ip): return self.table.get(ip, "ZZ")


IP = ["8.8.8.8"]
s = Settings(session_secret="b" * 40, storage_backend="local", data_dir=tempfile.mkdtemp(), allowed_origins=("https://marzan.org",),
             oauth_client_id="x", oauth_client_secret="y", public_url="https://x.hf.space")
app = create_app(s, clock=clock)
ext = app.extensions["seedscope"]
svc, board = ext["service"], ext["board"]
board.geo = FakeGeo()


inner = app.wsgi_app                       # the Space's middleware puts the visitor's IP here
app.wsgi_app = lambda e, r: (e.__setitem__("seedscope.client_ip", IP[0]), inner(e, r))[1]
c = app.test_client()
O = {"Origin": "https://marzan.org"}


def user(sub, name="", username="", provider="google"):
    prof = svc.upsert_user({"sub": sub, "name": name, "preferred_username": username}, provider=provider)
    tok, _ = svc.create_session(prof["uid"])
    return prof["uid"], {"Authorization": "Bearer " + tok, **O}


# ---------------------------------------------------------------- names and plausibility (pure functions)
assert suggest_name({"name": "Ada Lovelace"}) == "Ada L."
assert suggest_name({"name": "Abdullah Al Marzan"}) == "Abdullah M."
assert suggest_name({"name": "Plato"}) == "Plato"
assert suggest_name({"username": "abmarzan", "name": "Abdullah"}) == "abmarzan"
assert suggest_name({"name": "", "username": ""}) == "Player"
assert suggest_name({"name": "আব্দুল্লাহ আল মারজান"}).startswith("আব্দুল্লাহ")
check_run({"mode": "normal", "score": 900, "level": 3, "seconds": 60})
for bad in ({"mode": "nightmare", "score": 1, "level": 1, "seconds": 5},
            {"mode": "easy", "score": -5, "level": 1, "seconds": 5},
            {"mode": "easy", "score": 10, "level": 1}):
    try:
        check_run(bad); raise AssertionError(bad)
    except ServiceError as e:
        assert e.status == 400, e.code
for bad in ({"mode": "hard", "score": 99_999, "level": 2, "seconds": 30},     # far too many points for 30 s
            {"mode": "hard", "score": 100, "level": 9, "seconds": 30}):       # level 9 needs at least 200 s
    try:
        check_run(bad); raise AssertionError(bad)
    except ServiceError as e:
        assert e.status == 422, e.code

# ---------------------------------------------------------------- the empty board, status, CORS
assert c.get("/account/status").get_json()["game_board"] == {"enabled": True}
r = c.get("/account/game/board", headers=O)
assert r.status_code == 200 and r.headers["Access-Control-Allow-Origin"] == "https://marzan.org"
j = r.get_json()
assert j["entries"] == [] and j["totals"] == {"players": 0, "countries": 0, "runs": 0} and j["me"] is None and "owner" not in j
assert c.get("/account/game/board", headers={"Origin": "https://evil.example"}).status_code == 403
assert c.get("/account/game/board/me", headers=O).status_code == 401
assert c.post("/account/game/board/join", json={}, headers=O).status_code == 401

# ---------------------------------------------------------------- joining
ada, HA = user("ada", name="Ada Lovelace")
assert c.put("/account/game", json={"progress": {"best": {"normal": 500}, "runner": "pkr"}}, headers=HA).status_code == 200
me = c.get("/account/game/board/me", headers=HA).get_json()
assert me["joined"] is False and me["suggested_name"] == "Ada L." and me["country_here"] == "BD", me
for bad, code in (("a", "name_too_short"), ("x" * 30, "name_too_long"), ("<b>hi</b>", "name_characters"),
                  ("visit www.spam.com", "name_not_allowed"), ("SeedScope Admin", "name_not_allowed"), ("me@mail.com", "name_characters"),
                  ("_under", "name_characters"), ("tab\there", None)):
    r = c.post("/account/game/board/join", json={"name": bad}, headers=HA)
    if code:
        assert r.status_code == 400 and r.get_json()["error"] == code, (bad, r.get_json())
r = c.post("/account/game/board/join", json={"name": "আব্দুল্লাহ M."}, headers=HA)
assert r.status_code == 200, r.get_json()                                          # any script is fine
r = c.post("/account/game/board/join", json={}, headers=HA)                        # empty name -> the suggestion
e = r.get_json()["entry"]
assert e["name"] == "Ada L." and e["country"] == "BD" and e["best"] == {}, e        # a synced best (never checked) is not copied in
assert c.get("/account/game/board", headers=O).get_json()["entries"] == []          # joined, but no run yet
assert c.post("/account/game/board/run", json={"mode": "normal", "score": 500, "level": 2, "seconds": 40, "runner": "pkr"}, headers=HA).get_json()["rank"] == 1
j = c.get("/account/game/board", headers=O).get_json()
assert j["entries"][0]["name"] == "Ada L." and j["entries"][0]["score"] == 500 and j["entries"][0]["mode"] == "normal" and j["entries"][0]["runner"] == "pkr"
assert "me" not in j["entries"][0] and len(j["entries"][0]["id"]) == 16

# ---------------------------------------------------------------- runs
bo, HB = user("bo", name="Bo")
assert c.post("/account/game/board/run", json={"mode": "hard", "score": 50, "level": 1, "seconds": 20}, headers=HB).status_code == 409
IP[0] = "9.9.9.9"
assert c.post("/account/game/board/join", json={"name": "Bo"}, headers=HB).get_json()["entry"]["country"] == "DE"
r = c.post("/account/game/board/run", json={"mode": "hard", "score": 1200, "level": 4, "seconds": 90, "runner": "mac"}, headers=HB)
assert r.status_code == 200 and r.get_json()["improved"] and r.get_json()["rank"] == 1, r.get_json()
r = c.post("/account/game/board/run", json={"mode": "hard", "score": 800, "level": 3, "seconds": 70, "runner": "mac"}, headers=HB)
assert r.get_json()["improved"] is False and r.get_json()["best"] == 1200
assert c.post("/account/game/board/run", json={"mode": "hard", "score": 900_000, "level": 2, "seconds": 40}, headers=HB).status_code == 422
IP[0] = "8.8.8.8"
assert c.post("/account/game/board/run", json={"mode": "normal", "score": 650, "level": 3, "seconds": 61}, headers=HA).get_json()["improved"]

j = c.get("/account/game/board", headers=HA).get_json()
assert [(x["name"], x["score"], x["mode"]) for x in j["entries"]] == [("Bo", 1200, "hard"), ("Ada L.", 650, "normal")], j["entries"]
assert j["entries"][1].get("me") is True and j["me"]["rank"] == 2 and j["totals"] == {"players": 2, "countries": 2, "runs": 4}, j
assert j["countries"] == [{"code": "BD", "count": 1}, {"code": "DE", "count": 1}]
assert [x["name"] for x in c.get("/account/game/board?mode=normal", headers=O).get_json()["entries"]] == ["Ada L."]
assert [x["name"] for x in c.get("/account/game/board?country=DE", headers=O).get_json()["entries"]] == ["Bo"]
assert [x["name"] for x in c.get("/account/game/board?country=bd", headers=O).get_json()["entries"]] == ["Ada L."]
assert [x["rank"] for x in c.get("/account/game/board?q=ada", headers=O).get_json()["entries"]] == [2]      # search keeps the true rank
assert len(c.get("/account/game/board?period=day", headers=O).get_json()["entries"]) == 2
assert c.get("/account/game/board?mode=bogus&period=bogus&limit=abc&country=1", headers=O).status_code == 200

# a hidden flag, and an unknown country
cy, HC = user("cy", username="cyrus", provider="huggingface")
IP[0] = "1.1.1.1"
assert c.post("/account/game/board/join", json={"name": "Cy"}, headers=HC).get_json()["entry"]["country"] is None
IP[0] = "9.9.9.9"
assert c.post("/account/game/board/join", json={"name": "Cy", "show_country": False}, headers=HC).get_json()["entry"]["country"] is None
c.post("/account/game/board/run", json={"mode": "easy", "score": 30, "level": 1, "seconds": 15}, headers=HC)
assert c.get("/account/game/board", headers=O).get_json()["totals"]["countries"] == 2

# ---------------------------------------------------------------- time: "this week" and "today" move on
NOW[0] += 2 * 86400
assert len(c.get("/account/game/board?period=day", headers=O).get_json()["entries"]) == 0
assert len(c.get("/account/game/board?period=week", headers=O).get_json()["entries"]) == 3
NOW[0] += 7 * 86400
assert len(c.get("/account/game/board?period=week", headers=O).get_json()["entries"]) == 0
assert len(c.get("/account/game/board", headers=O).get_json()["entries"]) == 3         # all-time keeps the bests
c.post("/account/game/board/run", json={"mode": "easy", "score": 40, "level": 1, "seconds": 20}, headers=HC)
assert len(board.export(cy)["days"]) <= 8

# ---------------------------------------------------------------- owner moderation
bo_id = next(x["id"] for x in c.get("/account/game/board", headers=O).get_json()["entries"] if x["name"] == "Bo")
assert c.delete(f"/account/game/board/entry/{bo_id}", headers=HA).status_code == 404      # not the owner
board.owner_uids = (ada,)
assert c.get("/account/game/board", headers=HA).get_json().get("owner") is True
assert c.get("/account/game/board", headers=HB).get_json().get("owner") is None
assert c.delete(f"/account/game/board/entry/{bo_id}", headers=HA).get_json() == {"removed": True}
assert c.delete("/account/game/board/entry/nothex", headers=HA).get_json() == {"removed": False}
assert "Bo" not in [x["name"] for x in c.get("/account/game/board", headers=O).get_json()["entries"]]

# ---------------------------------------------------------------- privacy: leave, export, account deletion
assert c.get("/account/export", headers=HC).get_json()["world_board"]["name"] == "Cy"
assert c.delete("/account/game/board", headers=HC).get_json() == {"left": True}
assert c.get("/account/export", headers=HC).get_json()["world_board"] is None
assert c.get("/account/game/board/me", headers=HC).get_json()["joined"] is False
r = c.delete("/account/me", json={"confirm": "DELETE"}, headers=HA)
assert r.status_code == 200, r.get_json()
assert c.get("/account/game/board", headers=O).get_json()["entries"] == []
# the stored document never holds an IP address or an e-mail
raw = open(os.path.join(s.data_dir, "board", "players.json"), encoding="utf-8").read() if os.path.exists(os.path.join(s.data_dir, "board", "players.json")) else ""
assert "8.8.8.8" not in raw and "9.9.9.9" not in raw and "@" not in raw

print("test_board: all checks passed")
