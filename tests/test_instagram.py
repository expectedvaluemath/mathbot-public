"""python tests/test_instagram.py   (no network: YouTube, Instagram and gh are faked)"""
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import instagram, youtube

PAST, FUTURE = "2020-01-01T00:00:00+00:00", "2999-01-01T00:00:00+00:00"
CFG = {"channel_name": "Test", "hashtags": ["#math"]}


def entry(i, due=PAST):
    return {"slug": i, "short_title": i, "yt_short_id": i, "ig_due": due, "ig_status": "pending"}


def run(videos, public=True, publish=None):
    state = {"videos": [{"slug": "old, no Reel"}] + videos}
    with mock.patch.object(youtube, "is_public", return_value=public), mock.patch.object(instagram, "_gh") as gh, \
            mock.patch.object(instagram, "publish_reel", side_effect=publish or (lambda *a: "id")) as pub:
        failed = instagram.publish_due(state, CFG, lambda s: None)
    return failed, [v["ig_status"] for v in videos], pub.call_count, [c.args[0] for c in gh.call_args_list]


# not due yet: untouched
assert run([entry("a", FUTURE)]) == (0, ["pending"], 0, [])
# held back on YouTube: never posted, stored video removed
f, s, n, gh = run([entry("a")], public=False)
assert n == 0 and s[0].startswith("skipped") and gh == ["delete"]
# a backlog goes out two at a time, oldest first
assert run([entry("a"), entry("b"), entry("c")])[1] == ["published", "published", "pending"]
# a failure stays pending, keeps its video and is counted
assert run([entry("a")], publish=RuntimeError("x")) == (1, ["pending"], 1, ["download"])


# the token never reaches a URL or an error message
class Bad:
    ok, status_code = False, 400

    def json(self):
        return {"error": {"message": "expired"}}


os.environ["IG_ACCESS_TOKEN"] = "SECRET"
with mock.patch.object(instagram.requests, "request", return_value=Bad()) as req:
    try:
        instagram._call("GET", "https://example.com", params={"fields": "id"})
        raise AssertionError("should have failed")
    except RuntimeError as e:
        assert "expired" in str(e) and "SECRET" not in str(e)
    assert "SECRET" not in str(req.call_args.args) + str(req.call_args.kwargs["params"])

# publish_reel's whole exchange, including a lost answer to the final publish call
def api(method, url, **kw):
    calls.append(url)
    if url.endswith("assigned_instagram_accounts"):
        return {"data": [{"id": "1"}]}
    if url.endswith("/media_publish"):
        raise RuntimeError("timeout")
    if url.endswith("/media"):
        return {"id": "9"}
    return {"status_code": "PUBLISHED" if any(u.endswith("/media_publish") for u in calls) else "FINISHED"}


calls = []
with mock.patch.object(instagram, "_call", side_effect=api):
    assert instagram.publish_reel(__file__, "caption") is None
print("ok")
