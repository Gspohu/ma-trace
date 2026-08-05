#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""What counts as a landmark, and the record both sources hand back for one"""

# Shared landmark kinds between overpass and the local index
LANDMARK_TAGS = (
    ("historic", "castle", "castle"),
    ("amenity", "drinking_water", "drinking_water"),
    ("natural", "spring", "spring"),
    ("man_made", "water_well", "well"),
    ("natural", "water", "water"),
    ("natural", "rock", "rock"),
    ("amenity", "parking", "parking"),
)

WATER_KINDS = frozenset(("drinking_water", "spring", "well"))


def classify(tags):
    for key, value, kind in LANDMARK_TAGS:
        if (tags.get(key) == value):
            return kind

    return None


def describe(tags, lat, lon):
    kind = classify(tags)
    if (kind is None or lat is None or lon is None):
        return None

    return {
        "name": tags.get("name") or "",
        "kind": kind,
        "lat": lat,
        "lon": lon,
        "fee": tags.get("fee"),
        "drinkable": _drinkable(tags, kind),
    }


def _drinkable(tags, kind):
    stated = tags.get("drinking_water")
    if (stated in ("yes", "treated")):
        return True
    elif (stated in ("no", "untreated")):
        return False
    elif (kind == "drinking_water"):
        return True
    else:
        return None


def within(landmark, bbox):
    return (bbox[0] <= landmark["lat"] <= bbox[2]
            and bbox[1] <= landmark["lon"] <= bbox[3])
