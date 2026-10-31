from app import analysis


def test_engine_wait_detail_is_forwarded_until_completion(tmp_path, monkeypatch):
    path = tmp_path / "synthetic.pdf"
    path.write_bytes(b"synthetic test data")
    waiting = {"phase": "rate_limited", "provider": "test", "retry_at": "2026-10-18T20:00:00+00:00"}
    jobs = iter([
        {"status": "running", "done": 7, "total": 30, "detail": waiting},
        {"status": "done", "done": 30, "total": 30, "result": {"ok": True}},
    ])
    class Response:
        def __init__(self, data): self.data = data
        def raise_for_status(self): return self
        def json(self): return self.data
    class Client:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def post(self, *args, **kwargs): return Response({"id": "synthetic-job"})
        def get(self, *args): return Response(next(jobs))
    monkeypatch.setattr(analysis.httpx, "Client", Client)
    monkeypatch.setattr(analysis.time, "sleep", lambda _: None)
    details, progress = [], []
    result = analysis._run_engine_job("/analyze", [path], None,
                                      lambda done, total: progress.append((done, total)), details.append)
    assert result == {"ok": True}
    assert details == [waiting, {}]
    assert progress == [(7, 30), (30, 30)]
