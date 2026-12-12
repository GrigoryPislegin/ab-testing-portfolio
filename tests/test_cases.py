import numpy as np
import pytest

from cases.checkout import analysis as checkout
from cases.cuped import analysis as cuped
from cases.hillstrom import analysis as email
from cases.matching import analysis as psm
from cases.stopping import analysis as stopping
from portfolio.stats import proportions


def test_bad_file() -> None:
    with pytest.raises(ValueError):
        email.verify(b"not the dataset")


@pytest.mark.skipif(
    not email.DATA.exists(), reason="Run python -m portfolio --fetch first"
)
def test_real_trial() -> None:
    result = email.run()
    assert [r["buyers"] for r in result["groups"].values()] == [122, 267, 189]
    a, b, both = result["comparisons"]
    assert a["cr"]["diff"] == pytest.approx(0.006805, abs=1e-6)
    assert a["break_even_at_40pct"] == pytest.approx(0.30793, abs=1e-5)
    assert b["cr"]["holm"] == pytest.approx(0.00031421, abs=1e-8)
    assert both["arpu"]["family_lo"] < 0 < both["arpu"]["lo"]


def test_sql_replay_and_design(tmp_path) -> None:
    path = tmp_path / "synthetic.sqlite"
    checkout.export_database(path)
    with pytest.raises(FileExistsError):
        checkout.export_database(path)
    result = checkout.run()
    assert result["design"]["total"] == 47904
    assert sum(group["n"] for group in result["arms"].values()) == 47904
    assert 20 <= result["aa"]["rejections"] <= 80
    assert result["launch"]


def test_poststratification_uses_pooled_weights() -> None:
    x = np.array([0] * 4 + [200] * 6)
    y = np.array([1, 1, 0, 0, 5, 5, 3, 3, 3, 3])
    b = np.array([True, True, False, False, True, True] + [False] * 4)
    assert cuped.stratify(x, y, b)["diff"] == pytest.approx(1.6)


def test_variance_reduction_depends_on_prediction() -> None:
    strong = cuped.experiment(np.random.default_rng(91), 0.97, 60000)
    weak = cuped.experiment(np.random.default_rng(92), 0.04, 60000)
    assert 0.4 < strong["methods"]["cuped"]["saving"] < 0.6
    assert abs(weak["methods"]["cuped"]["saving"]) < 0.01


def test_peeking_inflates_error() -> None:
    result = stopping.run()
    null, lift = result["null"], result["lift"]
    assert null["fixed"]["users"] == 42000
    assert null["planned"]["rate"] < 0.08 < null["daily"]["rate"]
    assert lift["daily"]["users"] < lift["planned"]["users"] < 42000
    assert all(r["cumulative"][-1] == r["wins"] for r in null.values())


def test_balance_does_not_identify_effect() -> None:
    available, hidden = psm.experiment(False), psm.experiment(True)
    for result in (available, hidden):
        assert np.max(np.abs(result["smd_after"])) < 0.02
        assert result["control_ess"] <= result["distinct_controls"] <= result["matched"]
    assert available["matched_diff"] == pytest.approx(0.04, abs=0.01)
    assert hidden["matched_diff"] < 0


def test_invalid_counts() -> None:
    with pytest.raises(ValueError):
        proportions(3, 2, 1, 2)


def test_download_verifies_before_saving(tmp_path, monkeypatch) -> None:
    import io
    import ssl

    def fake_download(url: str, *, context: ssl.SSLContext, timeout: int) -> io.BytesIO:
        assert url == email.URL
        assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
        assert context.cert_store_stats()["x509_ca"] > 0
        return io.BytesIO(b"corrupt file")

    monkeypatch.setattr(email, "DATA", tmp_path / "archive.gz")
    monkeypatch.setattr(email, "urlopen", fake_download)
    with pytest.raises(ValueError):
        email.fetch()
    assert not email.DATA.exists()
