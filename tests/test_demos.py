"""Demo Studio routes: saved demos, the step runner and the upload to depot-mcp. No GIMP needed."""

import functools
import json
import re

import httpx
import pytest
from PIL import Image
from starlette.testclient import TestClient

from gimp_mcp import http_app
from gimp_mcp.demos import runner, store

CLIENT = TestClient(http_app.app)
RESIZE = {
    "label": "Make it small",
    "tool": "gimp_transform_tool",
    "params": {"operation": "resize", "input_path": "{input}", "output_path": "{out}/small.png", "width": 40, "height": 30},
}
FLIP = {
    "label": "Flip it",
    "tool": "gimp_transform_tool",
    "params": {"operation": "flip", "input_path": "{previous}", "output_path": "{out}/flipped.png", "direction": "horizontal"},
}
MEASURE = {"label": "Measure it", "tool": "gimp_analysis_tool", "params": {"operation": "quality", "input_path": "{previous}"}}


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    monkeypatch.setenv("GIMP_MCP_DEMOS_DIR", str(tmp_path / "demos"))
    return tmp_path / "demos"


def draft(*steps, **changes):
    return {"name": "My Demo", "description": "Test", "sample": "cat.jpg", "steps": list(steps or [RESIZE]), **changes}


def save(*steps, **changes):
    reply = CLIENT.post("/api/demos", json=draft(*steps, **changes))
    assert reply.status_code == 201, reply.json()
    return reply.json()["demo"]


def start(demo_id):
    reply = CLIENT.post("/api/demos/runs", json={"demo_id": demo_id})
    assert reply.status_code == 201, reply.json()
    return reply.json()


def step(run, index):
    return CLIENT.post(f"/api/demos/runs/{run['run_id']}/step", json={"index": index})


def saved_ids():
    return [d["id"] for d in CLIENT.get("/api/demos").json()["demos"] if not d["builtin"]]


def test_built_in_demos_are_complete():
    listing = CLIENT.get("/api/demos").json()
    tools = {t["name"]: t["inputSchema"]["properties"] for t in CLIENT.get("/api/tools").json()["tools"]}
    built_in = [d for d in listing["demos"] if d["builtin"]]
    assert len({d["id"] for d in built_in}) == len(built_in) >= 8
    for demo in built_in:
        assert store.clean(demo, tools)["steps"] == demo["steps"]
        for item in demo["steps"]:
            assert item["params"].keys() <= tools[item["tool"]].keys(), demo["id"]
            marks = re.findall(r"\{\w+\}", json.dumps(item["params"]))
            assert set(marks) <= {"{input}", "{previous}", "{out}"}
    for name in listing["samples"]:
        assert CLIENT.get(f"/api/demos/samples/{name}").headers["content-type"] == "image/jpeg"


def test_create_edit_duplicate_delete(folder):
    demo = save()
    assert (demo["id"], demo["builtin"]) == ("my-demo", False)
    assert save()["id"] == "my-demo-2"

    changed = CLIENT.put("/api/demos/my-demo", json=draft(RESIZE, MEASURE, name="Renamed")).json()["demo"]
    assert (changed["id"], changed["name"], len(changed["steps"])) == ("my-demo", "Renamed", 2)
    assert json.loads((folder / "my-demo.json").read_text(encoding="utf-8"))["name"] == "Renamed"

    copy = CLIENT.post("/api/demos/my-demo/duplicate").json()["demo"]
    assert (copy["name"], copy["steps"]) == ("Renamed (copy)", changed["steps"])

    assert CLIENT.delete("/api/demos/my-demo").status_code == 200
    assert sorted(saved_ids()) == ["my-demo-2", "renamed-copy"]
    assert CLIENT.delete("/api/demos/my-demo").status_code == 404
    assert not list(folder.glob("*.tmp"))


def test_built_in_demos_can_only_be_duplicated():
    assert CLIENT.put("/api/demos/meme_generator", json=draft()).status_code == 403
    assert CLIENT.delete("/api/demos/meme_generator").status_code == 403
    copy = CLIENT.post("/api/demos/meme_generator/duplicate").json()["demo"]
    assert saved_ids() == [copy["id"]]
    assert copy["builtin"] is False


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"name": " "}, "name"),
        ({"sample": "../builtin.json"}, "sample"),
        ({"steps": []}, "steps"),
        ({"steps": [{"tool": "rm_rf", "params": {}}]}, "no tool named"),
        ({"steps": [{"tool": "gimp_file_tool", "params": "x"}]}, "params"),
    ],
)
def test_invalid_demos_are_refused(changes, reason, folder):
    reply = CLIENT.post("/api/demos", json=draft(**changes))
    assert reply.status_code == 400
    assert reason in reply.json()["error"]
    assert not folder.exists()


def test_requests_that_are_not_json():
    assert CLIENT.post("/api/demos", content="{").status_code == 400
    assert CLIENT.post("/api/demos", json=[1]).status_code == 400
    assert CLIENT.post("/api/demos/runs", json={}).status_code == 400


def test_a_damaged_file_is_listed_and_can_be_deleted(folder):
    folder.mkdir()
    (folder / "broken.json").write_text("{", encoding="utf-8")
    demo = next(d for d in CLIENT.get("/api/demos").json()["demos"] if d["id"] == "broken")
    assert "Cannot read" in demo["error"]
    assert CLIENT.post("/api/demos/runs", json={"demo_id": "broken"}).status_code == 400
    assert CLIENT.delete("/api/demos/broken").status_code == 200


def test_steps_run_one_at_a_time():
    run = start(save(RESIZE, FLIP, MEASURE)["id"])
    assert CLIENT.get(run["image"]).headers["content-type"] == "image/png"
    assert step(run, 1).status_code == 409, "steps cannot be skipped"
    assert CLIENT.get(f"/api/demos/runs/{run['run_id']}/result").status_code == 409

    first = step(run, 0).json()
    assert first["success"], first
    assert first["before"] == run["image"]
    assert first["after"] != first["before"]
    assert step(run, 0).status_code == 409, "a double click must not run the step twice"

    second = step(run, 1).json()
    assert second["before"] == first["after"]
    assert second["params"]["input_path"] == first["params"]["output_path"]

    third = step(run, 2).json()
    assert (third["success"], third["before"], third["after"]) == (True, second["after"], None)
    assert third["result"]["data"]
    assert step(run, 3).status_code == 409

    result = CLIENT.get(f"/api/demos/runs/{run['run_id']}/result")
    assert "flipped.png" in result.headers["content-disposition"]
    assert CLIENT.get(f"/api/demos/runs/{run['run_id']}/images/out").status_code == 404
    assert CLIENT.get("/api/demos/runs/unknown/images/x.png").status_code == 404


def test_a_failed_step_is_reported_and_can_be_retried(tmp_path):
    late = tmp_path / "late.png"
    demo = save({"label": "Read a file", "tool": "gimp_file_tool", "params": {"operation": "info", "input_path": str(late)}}, RESIZE)
    run = start(demo["id"])
    failed = step(run, 0).json()
    assert failed["success"] is False
    assert failed["error"]
    assert step(run, 1).status_code == 409, "nothing runs after a failed step"
    Image.new("RGB", (8, 8)).save(late)
    assert step(run, 0).json()["success"] is True
    assert step(run, 1).json()["success"] is True


def test_wrong_parameters_fail_the_step():
    run = start(save({"tool": "gimp_transform_tool", "params": {"nonsense": 1}})["id"])
    reply = step(run, 0)
    assert reply.status_code == 200
    assert reply.json()["success"] is False


def test_run_all_stops_at_the_failure():
    broken = {"tool": "gimp_file_tool", "params": {"operation": "info", "input_path": "missing.png"}}
    reply = CLIENT.post("/api/demos/run", json={"demo_id": save(RESIZE, broken, FLIP)["id"]}).json()
    assert (reply["success"], reply["completed"], len(reply["results"])) == (False, 1, 2)
    assert CLIENT.post("/api/demos/run", json={"demo_id": save()["id"]}).json()["success"] is True


def test_missing_input_image():
    demo = save(sample=None, input_path="D:/no/such/picture.png")
    reply = CLIENT.post("/api/demos/runs", json={"demo_id": demo["id"]})
    assert reply.status_code == 400
    assert "not found" in reply.json()["error"]


def test_old_runs_are_forgotten(monkeypatch):
    monkeypatch.setattr(runner, "MAX_RUNS", 1)
    demo_id = save()["id"]
    old, new = start(demo_id), start(demo_id)
    assert step(old, 0).status_code == 404
    assert step(new, 0).status_code == 200


def test_send_to_depot(monkeypatch):
    requests = []

    def depot(request):
        requests.append(request)
        return httpx.Response(200, json={"success": True, "file_id": "f1", "filename": "x.png"})

    def answer_with(handler):
        monkeypatch.setattr(runner.httpx, "AsyncClient", functools.partial(REAL_CLIENT, transport=httpx.MockTransport(handler)))

    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    run = start(save()["id"])
    target = f"/api/demos/runs/{run['run_id']}/depot"
    answer_with(depot)
    assert CLIENT.post(target).status_code == 409, "there is no result yet"
    assert step(run, 0).json()["success"]
    assert CLIENT.post(target).json()["file_id"] == "f1"
    assert requests[0].url.path == "/api/v1/depot/upload"
    assert b"\x89PNG" in requests[0].content
    assert b"gimp-mcp,demo,my-demo" in requests[0].content

    answer_with(refuse)
    offline = CLIENT.post(target)
    assert offline.status_code == 503
    assert "not running" in offline.json()["error"]
    answer_with(lambda _request: httpx.Response(500))
    assert CLIENT.post(target).status_code == 502


REAL_CLIENT = httpx.AsyncClient
