import json
import shutil

import pytest

from quality_lab.data.diagnostics import export_diagnostic, import_diagnostic
from quality_lab.storage.paths import get_runs_dir, get_diagnostics_dir

RUN_ID = "8f14e45f-ceea-467f-a0e6-1b2c3d4e5f60"
INVALID_RUN_IDS = [
    "",
    ".",
    "..",
    "../voisin",
    "..\\voisin",
    "run_test_api_123",
    f"{RUN_ID}/..",
    f"{{{RUN_ID}}}",
    None,
]


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path, monkeypatch):
    """Ne jamais toucher aux données réelles de l'utilisateur."""
    root = tmp_path / "QualityLab"
    root.mkdir()
    monkeypatch.setattr("quality_lab.storage.paths.get_runtime_root", lambda: root)
    return root


@pytest.fixture
def setup_fake_run():
    run_id = RUN_ID
    run_path = get_runs_dir() / run_id
    run_path.mkdir(exist_ok=True)
    yield run_id
    # Nettoyage après le test
    if run_path.exists():
        shutil.rmtree(run_path)


def test_audio_off_by_default(setup_fake_run):
    run_id = setup_fake_run
    export_path = export_diagnostic(run_id, ["metrics"])

    # L'audio ne doit pas être présent
    assert not (export_path / "audio_samples.zip").exists()


def test_rejects_duplicate_import(setup_fake_run):
    run_id = setup_fake_run
    export_path = export_diagnostic(run_id, ["metrics"])

    # Premier import (doit réussir)
    import_diagnostic(export_path)

    # Deuxième import (doit échouer avec une erreur précise)
    with pytest.raises(FileExistsError, match="déjà été importé"):
        import_diagnostic(export_path)

    # Nettoyage
    imported_dir = get_diagnostics_dir() / f"imported_{run_id}"
    if imported_dir.exists():
        shutil.rmtree(imported_dir)


@pytest.mark.parametrize("run_id", INVALID_RUN_IDS)
def test_export_rejects_invalid_run_id(run_id):
    with pytest.raises(ValueError, match="UUID attendu"):
        export_diagnostic(run_id, ["metrics"])
    assert list(get_diagnostics_dir().iterdir()) == []


@pytest.mark.parametrize("run_id", INVALID_RUN_IDS)
def test_import_rejects_invalid_run_id(tmp_path, run_id):
    package = tmp_path / "package"
    package.mkdir()
    (package / "manifest.json").write_text(json.dumps({"run_id": run_id}))
    with pytest.raises(ValueError, match="UUID attendu"):
        import_diagnostic(package)
    assert list(get_diagnostics_dir().iterdir()) == []
