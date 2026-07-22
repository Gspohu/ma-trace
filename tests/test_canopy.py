#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Forest assembly, where a forgotten hole once turned a car park into deep woods"""

from shapely.geometry import box

from core.canopy import Canopy


def test_covered(northern_wood):
    canopy = Canopy(northern_wood)   
    assert canopy.covers_segment((49.004, 7.500), (49.004, 7.510)) is True


def test_not_covered(northern_wood):
    canopy = Canopy(northern_wood)
    assert canopy.covers_segment((49.000, 7.500), (49.000, 7.510)) is False


def test_half_covered(northern_wood):
    canopy = Canopy(northern_wood) 
    assert canopy.covers_segment((49.000, 7.500), (49.004, 7.500)) is False


def test_the_clearing_is_punched_out(wood_with_clearing):
    """The bug that mattered : without the inner ring this returned covered"""
    canopy = Canopy(wood_with_clearing)

    assert canopy.clearing_count == 1
    assert canopy.covers_segment((49.010, 7.508), (49.010, 7.512)) is False


def test_around_clearing(wood_with_clearing):
    canopy = Canopy(wood_with_clearing)
    assert canopy.covers_segment((48.995, 7.508), (48.995, 7.512)) is True


def test_a_line_bridging_the_clearing_is_caught(wood_with_clearing):
    """2 endpoints in the trees with a clairiere between them, the midpoint sees it"""
    canopy = Canopy(wood_with_clearing)
    assert canopy.covers_segment((49.010, 7.500), (49.010, 7.520)) is False


def test_no_forest_at_all_shelters_nothing():
    canopy = Canopy([])
    assert canopy.outer_count == 0
    assert canopy.covers_segment((49.0, 7.5), (49.0, 7.51)) is False


def test_bad_ring():
    broken = [{"type": "way", "id": 1, "tags": {"landuse": "forest"},
               "geometry": [{"lat": 49.0, "lon": 7.5}, {"lat": 49.0, "lon": 7.51}]}]

    canopy = Canopy(broken)
    assert canopy.outer_count == 0


def test_clipped_rings(northern_wood):
    canopy = Canopy(northern_wood)
    rings = canopy.clipped_rings(box(7.495, 48.999, 7.525, 49.007))

    assert rings
    for ring in rings:
        assert len(ring["outer"]) >= 4
        for lat, lon in ring["outer"]:
            assert 48.9 < lat < 49.1
            assert 7.4 < lon < 7.6
