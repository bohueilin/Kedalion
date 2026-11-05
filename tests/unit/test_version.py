from importlib.metadata import version

import kedalion


def test_package_version_matches_distribution_metadata() -> None:
    assert kedalion.__version__ == "0.1.0"
    assert version("kedalion-lab") == kedalion.__version__
