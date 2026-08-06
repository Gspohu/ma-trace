#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Putting a foreign trace back onto the network, and what it may not borrow from it"""

from core.canopy import Canopy
from core.graph import Graph
from core.matching import SNAP_RADIUS, Network, match
from core.router import tally

# The fixture wood runs from 49.002 to 49.006. 22 metres apart, one under the
# trees and one out of them, both well inside the snaping radius (cible)
INSIDE = 49.0021
OUTSIDE = 49.0019


def way(identifier, lat, **tags):
    tags.setdefault("highway", "track")
    tags.setdefault("surface", "gravel")
    return {"type": "way", "id": identifier, "tags": tags,
            "geometry": [{"lat": lat, "lon": 7.500}, {"lat": lat, "lon": 7.510}]}


def built(ways, wood):
    canopy = Canopy(wood)
    graph = Graph(ways, canopy)
    return Network(graph), canopy


def test_match_tags(northern_wood):
    index, canopy = built([way(1, INSIDE)], northern_wood)
    described = match([(INSIDE, 7.501), (INSIDE, 7.509)], index, canopy)

    assert described[0]["surface"] == "gravel"
    assert described[0]["highway"] == "track"
    assert described[0]["on_network"] is True


def test_off_network(northern_wood):
    index, canopy = built([way(1, INSIDE)], northern_wood)
    described = match([(49.0500, 7.501), (49.0500, 7.509)], index, canopy)

    assert described[0]["on_network"] is False
    assert described[0]["surface"] == "non renseigne"
    assert tally(described)["off_network_metres"] > 0.0


def test_shade_follows_the_trace(northern_wood):
    # The matched way is under the trees, the trace 22 m south of it isn't
    index, canopy = built([way(1, INSIDE)], northern_wood)

    assert canopy.covers_segment((INSIDE, 7.501), (INSIDE, 7.509)) is True

    described = match([(OUTSIDE, 7.501), (OUTSIDE, 7.509)], index, canopy)

    assert described[0]["on_network"] is True
    assert described[0]["surface"] == "gravel"
    assert described[0]["shaded"] is False
    assert described[0]["cover"] == "decouvert"
    assert described[0]["transmittance"] == 1.0


def test_zero_lenght_segment(northern_wood):
    index, canopy = built([way(1, INSIDE)], northern_wood)
    described = match([(INSIDE, 7.501), (INSIDE, 7.501), (INSIDE, 7.509)], index, canopy)

    assert len(described) == 1


def test_the_grid_finds_an_arete_that_spans_several_cells(northern_wood):
    index, canopy = built([way(1, INSIDE)], northern_wood)

    for lon in (7.5005, 7.5045, 7.5095):
        assert index.nearest((INSIDE, lon)) is not None


def test_snap_radius(northern_wood):
    index, _ = built([way(1, INSIDE)], northern_wood)

    beyond = INSIDE + (SNAP_RADIUS + 5.0) / 111132.0
    assert index.nearest((beyond, 7.505)) is None


def test_tally_keys(northern_wood):
    index, canopy = built([way(1, INSIDE)], northern_wood)
    described = match([(INSIDE, 7.501), (INSIDE, 7.509)], index, canopy)

    figures = tally(described)
    expected = {"covers", "difficulties", "exposure_pct", "faint_metres", "highways",
                "metres", "road_metres", "segments", "shade_pct", "shaded_metres",
                "steepest_pct", "surfaces", "visibilities", "off_network_metres"}

    assert expected <= set(figures)
    assert figures["metres"] > 0.0
    assert len(figures["segments"]) == len(described)


def test_segment_keys(northern_wood):
    index, canopy = built([way(1, INSIDE)], northern_wood)
    described = match([(INSIDE, 7.501), (INSIDE, 7.509)], index, canopy)

    expected = {"a", "b", "cover", "incline", "length", "on_network", "sac_scale",
                "shaded", "surface", "transmittance", "visibility", "highway"}

    assert expected <= set(described[0])
