import os
import subprocess
import time

import pytest

from quality_lab.storage.lifecycle import list_runs, delete_run, prune
from quality_lab.storage.paths import get_runs_dir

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


def test_delete_run_not_found():
    # Tester qu'une suppression d'un faux run renvoie une erreur propre, pas un crash
    result = delete_run(RUN_ID)
    assert result["success"] is False
    assert "n'existe pas" in result["error"]


def test_lifecycle_success():
    # Créer un faux run pour le test
    runs_dir = get_runs_dir()
    test_run = runs_dir / RUN_ID
    test_run.mkdir(exist_ok=True)

    # 1. Vérifier qu'il est bien listé
    liste = list_runs()
    assert liste["success"] is True
    assert RUN_ID in liste["data"]

    # 2. Le supprimer
    delete_res = delete_run(RUN_ID)
    assert delete_res["success"] is True
    assert not test_run.exists()


def test_prune_executes_without_error():
    # S'assurer que la fonction prune ne plante pas, même sans vieux dossiers
    result = prune(days_old=30)
    assert result["success"] is True
    assert isinstance(result["data"], list)


def _storage_with_neighbour(root):
    """Un run existant et un dossier voisin, qui doivent survivre."""
    run_file = get_runs_dir() / RUN_ID / "run.json"
    run_file.parent.mkdir()
    run_file.write_text("{}")
    neighbour_file = root / "voisin" / "important.txt"
    neighbour_file.parent.mkdir()
    neighbour_file.write_text("garder")
    return run_file, neighbour_file


@pytest.mark.parametrize("run_id", INVALID_RUN_IDS)
def test_delete_run_rejects_invalid_id(isolated_storage, run_id):
    run_file, neighbour_file = _storage_with_neighbour(isolated_storage)
    result = delete_run(run_id)
    assert result["success"] is False
    assert run_file.exists()
    assert neighbour_file.exists()


def test_delete_run_rejects_absolute_path(isolated_storage):
    run_file, neighbour_file = _storage_with_neighbour(isolated_storage)
    result = delete_run(str(neighbour_file.parent))
    assert result["success"] is False
    assert run_file.exists()
    assert neighbour_file.exists()


def test_delete_run_rejects_link_outside_runs(isolated_storage):
    _, neighbour_file = _storage_with_neighbour(isolated_storage)
    link = get_runs_dir() / "0cc175b9-c0f1-46b8-831c-399e26977266"
    if os.name == "nt":  # une jonction ne demande aucun privilège
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(neighbour_file.parent)],
            check=True,
            capture_output=True,
        )
    else:
        link.symlink_to(neighbour_file.parent, target_is_directory=True)
    result = delete_run(link.name)
    assert result["success"] is False
    assert "hors du dossier" in result["error"]
    assert neighbour_file.exists()


def test_prune_only_touches_runs(isolated_storage):
    old = time.time() - 60 * 86400
    for name in (RUN_ID, "my notes"):
        folder = get_runs_dir() / name
        folder.mkdir()
        os.utime(folder, (old, old))
    assert prune(30)["data"] == [RUN_ID]
    assert (get_runs_dir() / "my notes").is_dir()
