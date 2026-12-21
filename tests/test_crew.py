from machine.crew import ade


def test_ade_redacts_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("SOME_KEY", "abcdefghijklmnop")
    f = tmp_path / "x.json"
    f.write_text('{"a": "abcdefghijklmnop", "b": "ghp_' + "A" * 30 + '"}')
    monkeypatch.setattr(ade, "ROOT", tmp_path)
    monkeypatch.setattr(ade.subprocess, "run", lambda *a, **k: None)
    assert ade.gate(["x.json"]) == ["x.json"]
    assert "abcdefghijklmnop" not in f.read_text() and "ghp_" not in f.read_text()
