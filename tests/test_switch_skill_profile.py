"""Unit test untuk switch_skill_profile.py dan preset profil domain."""
from pathlib import Path
from scripts.ops.switch_skill_profile import (
    load_profiles,
    get_all_workspace_skills,
    estimate_tokens,
)

BASE_DIR = Path(__file__).resolve().parents[1]


def test_profiles_exist_and_valid():
    """Memastikan seluruh profil terdaftar dan valid JSON."""
    profiles = load_profiles()
    expected = {"core", "legal", "ops", "automation", "dev", "full"}
    assert expected.issubset(set(profiles.keys()))

    for name, data in profiles.items():
        assert "profile" in data
        assert "description" in data
        assert "active_skills" in data
        assert "exclude" in data
        assert isinstance(data["active_skills"], list)
        assert isinstance(data["exclude"], list)


def test_skills_partitioning_integrity():
    """Memastikan tidak ada irisan atau skill asing pada profil."""
    all_skills = set(get_all_workspace_skills())
    profiles = load_profiles()

    for name, data in profiles.items():
        active = set(data["active_skills"])
        exclude = set(data["exclude"])
        # Tidak boleh ada skill yang aktif sekaligus di-exclude
        assert active.isdisjoint(exclude), f"Profil {name} memiliki skill aktif sekaligus di-exclude"
        # Gabungan harus mencakup seluruh semesta skill workspace
        assert (active | exclude) == all_skills, f"Profil {name} tidak lengkap memetakan seluruh skill workspace"


def test_token_estimation_monotonic():
    """Estimasi token harus proporsional terhadap jumlah skill aktif."""
    assert estimate_tokens(0) < estimate_tokens(5) < estimate_tokens(15) < estimate_tokens(28)
