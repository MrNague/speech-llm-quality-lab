import platform
import uuid
from pathlib import Path


def get_runtime_root() -> Path:
    """Retourne le dossier racine spécifique au système pour les données utilisateur."""
    if platform.system() == "Darwin":  # macOS
        base_dir = Path.home() / "Library" / "Application Support" / "QualityLab"
    elif platform.system() == "Windows":
        base_dir = Path.home() / "AppData" / "Local" / "QualityLab"
    else:  # Linux
        base_dir = Path.home() / ".local" / "share" / "QualityLab"

    base_dir.mkdir(parents=True, exist_ok=True)
    return base_dir


def get_runs_dir() -> Path:
    runs_dir = get_runtime_root() / "runs"
    runs_dir.mkdir(exist_ok=True)
    return runs_dir


def validate_run_id(run_id: str) -> str:
    """Accepte uniquement un UUID canonique, le format créé par le runner."""
    try:
        valid = isinstance(run_id, str) and str(uuid.UUID(run_id)) == run_id
    except ValueError:
        valid = False
    if not valid:
        raise ValueError("Identifiant de run invalide : UUID attendu.")
    return run_id


def get_run_dir(run_id: str) -> Path:
    """Retourne le dossier d'un run, toujours enfant direct du dossier des runs."""
    runs_dir = get_runs_dir()
    target = runs_dir / validate_run_id(run_id)
    # Un lien ou une jonction peut pointer hors du dossier des runs.
    if target.exists() and target.resolve() != runs_dir.resolve() / run_id:
        raise ValueError("Le dossier du run pointe hors du dossier des runs.")
    return target


def get_diagnostics_dir() -> Path:
    diag_dir = get_runtime_root() / "diagnostics"
    diag_dir.mkdir(exist_ok=True)
    return diag_dir
