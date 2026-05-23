from __future__ import annotations


def calculate_breakdown(duration: int) -> dict:
    days = max(1, int(duration or 1))

    hotel_per_night = 7500
    activities_per_day = 3000
    transport_per_day = 1500
    service_fee = 2500

    hotel = hotel_per_night * days
    activities = activities_per_day * days
    transport = transport_per_day * days
    subtotal = hotel + activities + transport + service_fee
    taxes = round(subtotal * 0.05)
    markup = round((subtotal + taxes) * 0.15)
    discount = round(subtotal * 0.05) if days >= 7 else 0
    total = subtotal + taxes + markup - discount

    return {
        "days": days,
        "hotel": hotel,
        "activities": activities,
        "transport": transport,
        "service_fee": service_fee,
        "subtotal": subtotal,
        "taxes": taxes,
        "markup": markup,
        "discount": discount,
        "total": int(total),
    }


def calculate_price(duration: int) -> int:
    return calculate_breakdown(duration)["total"]
