import math

EARTH_RADIUS_KM = 6371.0
AVERAGE_SPEED_KMPH = 20.0
MINIMUM_TRAVEL_MINUTES = 5

# Approximate city-center coordinates for fallback estimates.
CITY_CENTERS = {
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}


def haversine_distance(lat1, lng1, lat2, lng2):
    for lat in (lat1, lat2):
        if not -90 <= lat <= 90:
            raise ValueError("Invalid latitude")

    for lng in (lng1, lng2):
        if not -180 <= lng <= 180:
            raise ValueError("Invalid longitude")

    lat1, lng1, lat2, lng2 = map(
        math.radians, (lat1, lng1, lat2, lng2)
    )

    dlat = lat2 - lat1
    dlng = lng2 - lng1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlng / 2) ** 2
    )

    a = min(1.0, max(0.0, a))

    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def calculate_travel_minutes(distance_km):
    if distance_km < 0:
        raise ValueError("Distance cannot be negative")

    return max(
        MINIMUM_TRAVEL_MINUTES,
        math.ceil(distance_km / AVERAGE_SPEED_KMPH * 60),
    )


def calculate_delivery_eta(
    restaurant_lat,
    restaurant_lng,
    customer_lat,
    customer_lng,
    prep_minutes,
):
    if prep_minutes < 0:
        raise ValueError("Preparation time cannot be negative")

    distance = haversine_distance(
        restaurant_lat,
        restaurant_lng,
        customer_lat,
        customer_lng,
    )

    travel = calculate_travel_minutes(distance)

    return {
        "distance_km": round(distance, 2),
        "prep_minutes": prep_minutes,
        "travel_minutes": travel,
        "delivery_eta_minutes": prep_minutes + travel,
    }


def get_customer_coordinates(city, lat=None, lng=None):
    if (lat is None) != (lng is None):
        raise ValueError(
            "Provide both customer_lat and customer_lng"
        )

    if lat is not None:
        if not -90 <= lat <= 90 or not -180 <= lng <= 180:
            raise ValueError("Invalid customer coordinates")

        return lat, lng, False

    center = CITY_CENTERS.get(city.casefold())

    if center is None:
        raise ValueError(
            "Unknown city. Provide customer coordinates."
        )

    return center[0], center[1], True