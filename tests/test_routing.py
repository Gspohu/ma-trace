#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""End to end : waypoints in, a described loop out, over a world we control entirely"""

import pytest

from conftest import Shelf
from core import landmarks
from core.canopy import Canopy
from core.graph import Graph, node_key
from core.pipeline import plan
from core.router import NoRouteError, describe

A = {"name": "Depart", "lat": 49.000, "lon": 7.500}
B = {"name": "Arrivee", "lat": 49.000, "lon": 7.520}

NEAR = node_key(49.000, 7.500)
FAR = node_key(49.000, 7.510)


def quiet(message):
    return None


@pytest.fixture
def world(shelf):
    return shelf


def test_shaded_detour(world):
    routed = plan([A, B], sun_penalty=4.0, road_penalty=1.0, close_loop=False,
                  with_elevation=False, source=world, log=quiet)

    northern = [p for p in routed["points"] if p["lat"] > 49.002]
    assert northern, "le routeur a ignore le couvert"
    assert routed["stats"]["shade_pct"] > 50.0


def test_no_penalty(world):
    routed = plan([A, B], sun_penalty=1.0, road_penalty=1.0, close_loop=False,
                  with_elevation=False, source=world, log=quiet)

    northern = [p for p in routed["points"] if p["lat"] > 49.002]
    assert not northern
    assert routed["stats"]["shade_pct"] == 0.0


def test_the_loop_comes_back_by_the_other_route(world): 
    routed = plan([A, B], sun_penalty=4.0, road_penalty=1.0, close_loop=True,
                  with_elevation=False, source=world, log=quiet)

    latitudes = {round(p["lat"], 3) for p in routed["points"]}
    assert 49.004 in latitudes and 49.0 in latitudes

    assert routed["points"][0]["lat"] == pytest.approx(routed["points"][-1]["lat"])
    assert routed["points"][0]["lon"] == pytest.approx(routed["points"][-1]["lon"])


def test_distances_and_segments_line_up(world):
    routed = plan([A, B], close_loop=False, with_elevation=False, source=world, log=quiet)

    points = routed["points"]
    assert len(routed["shade"]) == len(points) - 1
    assert len(routed["seg_surface"]) == len(points) - 1

    # The running distance has to grow, a flat or falling km column is a real bug
    kilometres = [p["km"] for p in points]
    assert kilometres == sorted(kilometres)
    assert kilometres[0] == 0.0
    assert routed["stats"]["km"] == pytest.approx(kilometres[-1], abs=0.01)


def test_nothing_off_the_network(world):
    routed = plan([A, B], close_loop=False, with_elevation=False, source=world, log=quiet)
    assert routed["stats"]["off_network_metres"] == 0


def test_one_waypoint(world):
    with pytest.raises(ValueError):
        plan([A], source=world, log=quiet)


def test_two_islands_cannot_be_joined(northern_wood):
    # 2 disconnected paths. It must say so and never invent a link
    far = [
        {"type": "way", "id": 1, "tags": {"highway": "path"},
         "geometry": [{"lat": 49.0, "lon": 7.50}, {"lat": 49.0, "lon": 7.501}]},
        {"type": "way", "id": 2, "tags": {"highway": "path"},
         "geometry": [{"lat": 49.0, "lon": 7.52}, {"lat": 49.0, "lon": 7.521}]},
    ]

    with pytest.raises(NoRouteError):
        plan([A, B], close_loop=False, with_elevation=False, 
             source=Shelf(far, northern_wood), log=quiet)


def test_empty_network(northern_wood):
    with pytest.raises(ValueError):
        plan([A, B], close_loop=False, with_elevation=False,
             source=Shelf([], northern_wood), log=quiet)


def test_describe_keys(two_ways, northern_wood):
    # Same record as the one match() fills in
    expected = {"a", "b", "cover", "incline", "length", "on_network", "sac_scale",
                "shaded", "surface", "transmittance", "visibility", "highway"}

    graph = Graph(two_ways, Canopy(northern_wood), sun_penalty=4.0, road_penalty=1.0)
    described = describe(NEAR, FAR, 120.0, graph.edge(NEAR, FAR))

    assert expected <= set(described)


def test_repere_keys():
    repere = landmarks.describe({"amenity": "drinking_water", "name": "Source"},
                                49.0, 7.5)

    assert set(repere) == {"name", "kind", "lat", "lon", "fee", "drinkable"}
    assert repere["kind"] == "drinking_water"
    assert repere["drinkable"] is True
    assert repere["fee"] is None
