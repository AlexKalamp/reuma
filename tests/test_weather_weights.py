import pytest

from reuma.sources.open_meteo import CITIES
from reuma.weights import CENSUS_2021, CITY_REGIONS, city_weights


def test_regions_add_up_to_the_official_national_total():
    assert sum(CENSUS_2021.values()) == 10_482_487


def test_each_region_belongs_to_at_most_one_city():
    used = [region for regions in CITY_REGIONS.values() for region in regions]
    assert len(used) == len(set(used))


def test_weights_cover_every_city_and_sum_to_one():
    weights = city_weights()
    assert set(weights) == set(CITIES)
    assert sum(weights.values()) == pytest.approx(1)
    assert weights["athens"] == pytest.approx(0.434, abs=0.001)
