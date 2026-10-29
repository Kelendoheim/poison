"""Built-in topic taxonomy (v1). A signed remote feed will extend this later."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Topic:
    id: str
    label: str
    category: str


_RAW: dict[str, list[tuple[str, str]]] = {
    "outdoors": [
        ("hiking", "Hiking"),
        ("camping", "Camping"),
        ("birdwatching", "Birdwatching"),
        ("fishing", "Fishing"),
        ("gardening", "Gardening"),
        ("national_parks", "National parks"),
    ],
    "food": [
        ("baking", "Baking"),
        ("bbq", "Barbecue"),
        ("plant_based_cooking", "Plant-based cooking"),
        ("coffee", "Specialty coffee"),
        ("home_brewing", "Home brewing"),
        ("weeknight_recipes", "Weeknight recipes"),
    ],
    "tech": [
        ("pc_building", "PC building"),
        ("smart_home", "Smart home"),
        ("retro_gaming", "Retro gaming"),
        ("mechanical_keyboards", "Mechanical keyboards"),
        ("photography_gear", "Photography gear"),
    ],
    "sports": [
        ("soccer", "Soccer"),
        ("basketball", "Basketball"),
        ("cycling", "Cycling"),
        ("running", "Running"),
        ("golf", "Golf"),
        ("formula_1", "Formula 1"),
    ],
    "arts": [
        ("classical_music", "Classical music"),
        ("jazz", "Jazz"),
        ("film", "Film"),
        ("theater", "Theater"),
        ("poetry", "Poetry"),
        ("anime", "Anime"),
    ],
    "crafts": [
        ("knitting", "Knitting"),
        ("woodworking", "Woodworking"),
        ("pottery", "Pottery"),
        ("model_trains", "Model trains"),
    ],
    "home": [
        ("interior_design", "Interior design"),
        ("diy_repair", "DIY home repair"),
        ("home_organization", "Home organization"),
    ],
    "travel": [
        ("budget_travel", "Budget travel"),
        ("road_trips", "Road trips"),
        ("cruises", "Cruises"),
    ],
    "autos": [
        ("classic_cars", "Classic cars"),
        ("electric_vehicles", "Electric vehicles"),
        ("motorcycles", "Motorcycles"),
    ],
    "pets": [
        ("dogs", "Dogs"),
        ("cats", "Cats"),
        ("aquariums", "Aquariums"),
    ],
    "learning": [
        ("astronomy", "Astronomy"),
        ("world_history", "World history"),
        ("paleontology", "Paleontology"),
        ("language_learning", "Language learning"),
    ],
}

BUILTIN_TAXONOMY: tuple[Topic, ...] = tuple(
    Topic(tid, label, cat) for cat, items in _RAW.items() for tid, label in items
)
