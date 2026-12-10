import pytest
from cadia_link import CadIALink
from cadwork_plugin.src.plugin import process_command
import json

def test_cadia_link_init():
    link = CadIALink("http://localhost:8000")
    assert link.api_base_url == "http://localhost:8000"
    assert link.paired is False

def test_plugin_hello():
    cmd = json.dumps({"action": "hello"})
    res_str = process_command(cmd)
    res = json.loads(res_str)
    assert res["status"] == "ok"
    assert "create_beam" in res["capabilities"]

def test_plugin_create_beam():
    cmd = json.dumps({
        "action": "create_beam",
        "params": {"length": 8000, "width": 200, "height": 400}
    })
    res_str = process_command(cmd)
    res = json.loads(res_str)
    assert res["success"] is True
    assert 9999 in res["created_ids"]
