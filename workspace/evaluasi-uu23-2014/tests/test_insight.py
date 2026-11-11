import importlib.util
import json
import os
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

MODULE_PATH = Path(__file__).resolve().parents[1] / "serve" / "insight.py"


@pytest.fixture(scope="module")
def insight():
    spec = importlib.util.spec_from_file_location("insight_test", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def client(insight, monkeypatch, tmp_path):
    monkeypatch.setenv("UU23_INSIGHT_ANSWERS", str(tmp_path / "answers.jsonl"))
    monkeypatch.delenv("ACCESS_SHARED_SECRET", raising=False)
    app = FastAPI()
    app.include_router(insight.router)
    return TestClient(app)


def test_expected_mode(insight):
    assert insight._expected_mode("row-major") == "row"
    assert insight._expected_mode("row-major-table") == "row"
    assert insight._expected_mode("column-major") == "column"
    assert insight._expected_mode("tree") == "other"


def test_tasks_tersedia(insight):
    reading = insight.reading_tasks()
    cards = insight.card_tasks()
    assert len(reading) >= 5
    assert len(cards) >= 3
    assert all(4 <= len(task["blocks"]) <= 14 for task in reading)
    assert all(task["image"].endswith(".png") for task in reading)
    assert all(task["a_is"] in ("old", "new") for task in cards)


def test_halaman_insight_dan_aset(client, insight):
    for path in ("/insight", "/insight/urutan", "/insight/kartu",
                 "/insight/kutipan", "/insight/ringkasan"):
        assert client.get(path).status_code == 200
    task = insight.reading_tasks()[0]
    image = client.get("/insight/aset/" + task["image"])
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/png"
    assert client.get("/insight/aset/dokumen/p999.png").status_code == 404


def test_kartu_membawa_citra_halaman_sumber(client, insight):
    tasks = insight.card_tasks()
    assert tasks
    for task in tasks:
        assert task["image"].endswith(".png")
        image = client.get("/insight/aset/" + task["image"])
        assert image.status_code == 200
        assert image.headers["content-type"] == "image/png"
    page = client.get("/insight/kartu")
    assert page.text.count('class="page"') >= len(tasks)


def test_kutipan_membawa_contoh_halaman_sumber(client, insight):
    example = insight.quote_example()
    assert example["cols"] >= 3
    assert example["header"]
    assert example["cell_only"] and example["row_join"]
    assert example["cell_only"] != example["row_join"]
    assert client.get("/insight/aset/" + example["image"]).status_code == 200
    text = client.get("/insight/kutipan").text
    assert example["cell_only"] in text
    assert example["row_join"] in text


def test_catatan_panjang_dipertahankan_dan_dibatasi(client, insight):
    assert insight.NOTE_LIMIT >= 4000
    page = client.get("/insight/urutan").text
    assert f'maxlength="{insight.NOTE_LIMIT}"' in page
    assert "counter" in page

    task = insight.reading_tasks()[0]
    note = ("Analisis visual baris 1.\nBaris 2 tentang layout.\n" * 150)[:6000]
    response = client.post("/insight/urutan",
                           data={"task_id": task["id"], "choice": "row", "note": note},
                           follow_redirects=False)
    assert response.status_code == 303
    answers = Path(os.environ["UU23_INSIGHT_ANSWERS"])
    saved = json.loads(answers.read_text(encoding="utf-8").splitlines()[-1])
    assert saved["note"] == note.strip()
    assert "\n" in saved["note"]

    over = "x" * (insight.NOTE_LIMIT + 120)
    client.post("/insight/urutan",
                data={"task_id": task["id"], "choice": "row", "note": over},
                follow_redirects=False)
    saved = json.loads(answers.read_text(encoding="utf-8").splitlines()[-1])
    assert len(saved["note"]) == insight.NOTE_LIMIT


def test_penanda_catatan_dibantu_model(client, insight):
    assert "bantuan model vision" in client.get("/insight/kartu").text
    task = insight.card_tasks()[0]
    answers = Path(os.environ["UU23_INSIGHT_ANSWERS"])
    client.post("/insight/kartu",
                data={"task_id": task["id"], "choice": "a", "reasons": ["data"],
                      "note": "uji provenance", "note_assisted": "1"},
                follow_redirects=False)
    saved = json.loads(answers.read_text(encoding="utf-8").splitlines()[-1])
    assert saved["note_assisted"] is True
    client.post("/insight/kartu",
                data={"task_id": task["id"], "choice": "b"},
                follow_redirects=False)
    saved = json.loads(answers.read_text(encoding="utf-8").splitlines()[-1])
    assert saved["note_assisted"] is False
    assert "Catatan dibantu model vision" in client.get("/insight/ringkasan").text


def test_jawaban_tersimpan_dan_ringkasan(client, insight):
    task = insight.reading_tasks()[0]
    response = client.post("/insight/urutan",
                           data={"task_id": task["id"], "choice": "row", "note": "uji"},
                           follow_redirects=False)
    assert response.status_code == 303
    answers = Path(os.environ["UU23_INSIGHT_ANSWERS"])
    assert answers.exists()
    assert len(answers.read_text(encoding="utf-8").splitlines()) == 1
    summary = client.get("/insight/ringkasan")
    assert summary.status_code == 200
    assert "Urutan dijawab" in summary.text


def test_csrf_ditolak_saat_secret_aktif(client, insight, monkeypatch):
    monkeypatch.setenv("ACCESS_SHARED_SECRET", "rahasia-uji")
    task = insight.reading_tasks()[0]
    response = client.post("/insight/urutan",
                           data={"task_id": task["id"], "choice": "row"},
                           follow_redirects=False)
    assert response.status_code == 403
    token = insight._csrf("internal")
    response = client.post("/insight/urutan",
                           data={"task_id": task["id"], "choice": "row", "csrf": token},
                           follow_redirects=False)
    assert response.status_code == 303
