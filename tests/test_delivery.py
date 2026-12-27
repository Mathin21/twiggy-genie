import pytest

from backend.delivery import (
    haversine_distance,
    calculate_travel_minutes,
    calculate_delivery_eta,
    get_customer_coordinates,
)


def test_zero_distance():
    distance = haversine_distance(
        12.9716,
        77.5946,
        12.9716,
        77.5946,
    )

    assert distance == pytest.approx(0)


def test_minimum_travel_time():
    assert calculate_travel_minutes(0) == 5


def test_three_km_travel():
    assert calculate_travel_minutes(3) == 9


def test_delivery_eta():
    result = calculate_delivery_eta(
        12.9716,
        77.5946,
        12.9716,
        77.5946,
        18,
    )

    assert result["delivery_eta_minutes"] == 23


def test_city_center_fallback():
    lat, lng, approximate = get_customer_coordinates(
        "Bengaluru"
    )

    assert lat == pytest.approx(12.9716)
    assert lng == pytest.approx(77.5946)
    assert approximate is True


def test_explicit_coordinates():
    lat, lng, approximate = get_customer_coordinates(
        "Bengaluru",
        12.95,
        77.60,
    )

    assert approximate is False
    assert lat == 12.95
    assert lng == 77.60


def test_missing_longitude():
    with pytest.raises(ValueError):
        get_customer_coordinates(
            "Bengaluru",
            lat=12.95,
        )


def test_invalid_coordinates():
    with pytest.raises(ValueError):
        haversine_distance(
            100,
            77.5,
            12.9,
            77.6,
        )