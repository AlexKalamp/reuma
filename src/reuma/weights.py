"""Fixed city weights for turning five city forecasts into one national figure.

Each region counts towards the city whose weather represents it best. The North and South Aegean
are left out: most of their islands were not connected to the mainland grid in 2024-2025.
"""

# ELSTAT, 2021 census, final resident population by region. Source in docs/data-notes.md.
CENSUS_2021 = {
    "Eastern Macedonia and Thrace": 562_201,
    "Central Macedonia": 1_795_669,
    "Western Macedonia": 254_595,
    "Epirus": 319_991,
    "Thessaly": 688_255,
    "Central Greece": 508_254,
    "Ionian Islands": 204_532,
    "Western Greece": 648_220,
    "Peloponnese": 539_535,
    "Attica": 3_814_064,
    "North Aegean": 194_943,
    "South Aegean": 327_820,
    "Crete": 624_408,
}

CITY_REGIONS = {
    "athens": ("Attica", "Central Greece"),
    "thessaloniki": ("Central Macedonia", "Eastern Macedonia and Thrace", "Western Macedonia"),
    "patras": ("Western Greece", "Peloponnese", "Epirus", "Ionian Islands"),
    "larissa": ("Thessaly",),
    "heraklion": ("Crete",),
}


def city_weights() -> dict[str, float]:
    """Share of the covered population represented by each city."""
    people = {
        city: sum(CENSUS_2021[region] for region in regions)
        for city, regions in CITY_REGIONS.items()
    }
    total = sum(people.values())
    return {city: count / total for city, count in people.items()}
