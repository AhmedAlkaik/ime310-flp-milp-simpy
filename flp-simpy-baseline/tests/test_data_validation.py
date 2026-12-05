"""Unit tests for data loading, schema integrity, and evidence preservation."""

import sys
from pathlib import Path

import pandas as pd
import pytest

MODULE_ROOT = Path(__file__).resolve().parent.parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from simpy_baseline.data_loader import DataValidationError, load_data_pack

DATA_DIR = MODULE_ROOT / "data"


def test_load_data_pack_succeeds():
    pack = load_data_pack(DATA_DIR)
    assert len(pack.stations) == 15
    assert len(pack.resources) == 15
    assert len(pack.buffers) == 5
    assert len(pack.transport_links) == 10
    assert len(pack.routing_nodes) == 24
    assert len(pack.routing_edges) == 26
    assert len(pack.departments) == 10


def test_missing_values_not_silently_zeroed():
    pack = load_data_pack(DATA_DIR)
    assert pack.stations["actual_processing_time_table4_min"].isna().sum() == 11
    assert pack.buffers["capacity_units"].isna().all()
    assert pack.branching_rules["probability"].isna().all()


def test_painted_tanks_storage_not_a_station():
    pack = load_data_pack(DATA_DIR)
    assert "painted_tanks_storage" not in set(pack.stations["station_id"])
    assert "painted_tanks_storage" in set(pack.buffers["buffer_id"])


def test_table4_values_preserved_separately_from_derived():
    pack = load_data_pack(DATA_DIR)
    ff = pack.stations[pack.stations["station_id"] == "fin_folding"].iloc[0]
    assert pytest.approx(ff["actual_processing_time_table4_min"], abs=1e-6) == 52.2
    assert pytest.approx(ff["derived_service_time_from_figures_min"], abs=1e-4) == 47.4783


def test_transport_a4_and_speed40_kept_distinct():
    pack = load_data_pack(DATA_DIR)
    wh = pack.transport_links[pack.transport_links["from_area_id"] == "WAREHOUSE"].iloc[0]
    assert pytest.approx(wh["reported_transport_time_table_A4_min"], abs=1e-4) == 9.53
    assert pytest.approx(wh["time_if_speed_40_m_per_min"], abs=1e-4) == 3.575


def test_invalid_table4_unit_raises(tmp_path):
    for p in DATA_DIR.iterdir():
        if p.is_file():
            (tmp_path / p.name).write_bytes(p.read_bytes())
    df = pd.read_csv(tmp_path / "stations.csv")
    df.loc[df["station_id"] == "fin_folding", "actual_processing_time_table4_min"] = 999.0
    df.to_csv(tmp_path / "stations.csv", index=False)

    with pytest.raises(DataValidationError):
        load_data_pack(tmp_path)
