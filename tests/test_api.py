"""Integration tests for the M0 API flow: project → import → see text with offsets."""

from __future__ import annotations


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_parsers_lists_builtin_loaders(client):
    names = {p["name"] for p in client.get("/api/parsers").json()}
    assert {"text", "markdown"} <= names
    # Each plugin self-describes a JSON Schema for its config.
    for plugin in client.get("/api/parsers").json():
        assert isinstance(plugin["config_schema"], dict)


def test_default_experiment_is_prefilled_with_a_why(client):
    body = client.get("/api/default-experiment").json()
    assert body["config"]["chunker"]["name"] == "recursive"
    assert body["config"]["retriever"]["top_k"] == 10
    assert body["why"]


def test_project_crud(client):
    created = client.post("/api/projects", json={"name": "My Corpus"})
    assert created.status_code == 201
    pid = created.json()["id"]

    assert client.get("/api/projects").json()[0]["id"] == pid
    assert client.get(f"/api/projects/{pid}").json()["name"] == "My Corpus"
    assert client.get("/api/projects/does-not-exist").status_code == 404


def test_empty_project_name_rejected(client):
    assert client.post("/api/projects", json={"name": "   "}).status_code == 400


def test_import_txt_and_read_text_with_offsets(client):
    pid = client.post("/api/projects", json={"name": "p"}).json()["id"]
    content = b"Hello world.\nSecond line here."

    up = client.post(
        f"/api/projects/{pid}/documents",
        files={"file": ("hello.txt", content, "text/plain")},
    )
    assert up.status_code == 201
    doc = up.json()
    assert doc["filename"] == "hello.txt"
    assert doc["parser"] == "text"
    assert doc["num_chars"] == len(content)

    text = client.get(f"/api/documents/{doc['id']}/text").json()["text"]
    assert text == content.decode("utf-8")
    # Offsets are meaningful: slicing the returned text by char index works.
    assert text[0:5] == "Hello"


def test_import_markdown_records_headings(client):
    pid = client.post("/api/projects", json={"name": "p"}).json()["id"]
    md = b"# Title\n\nbody\n\n## Section\n\nmore"
    doc = client.post(
        f"/api/projects/{pid}/documents",
        files={"file": ("d.md", md, "text/markdown")},
    ).json()

    headings = doc["structure"]["headings"]
    assert [(h["level"], h["text"]) for h in headings] == [(1, "Title"), (2, "Section")]


def test_list_documents(client):
    pid = client.post("/api/projects", json={"name": "p"}).json()["id"]
    for i in range(3):
        client.post(
            f"/api/projects/{pid}/documents",
            files={"file": (f"f{i}.txt", b"x", "text/plain")},
        )
    docs = client.get(f"/api/projects/{pid}/documents").json()
    assert len(docs) == 3


def test_unsupported_file_type_is_a_400(client):
    pid = client.post("/api/projects", json={"name": "p"}).json()["id"]
    resp = client.post(
        f"/api/projects/{pid}/documents",
        files={"file": ("image.png", b"\x89PNG", "image/png")},
    )
    assert resp.status_code == 400


def test_missing_document_is_a_404(client):
    assert client.get("/api/documents/nope").status_code == 404
    assert client.get("/api/documents/nope/text").status_code == 404


def test_spa_fallback_serves_index_and_protects_api(client):
    root = client.get("/")
    assert root.status_code == 200
    assert "Assay" in root.text
    # Unknown API paths must 404 (not be swallowed by the SPA fallback).
    assert client.get("/api/totally-unknown").status_code == 404
