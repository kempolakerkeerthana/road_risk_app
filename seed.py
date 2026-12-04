"""Sample data for the demo. All places, phone numbers and traffic numbers are SAMPLE data
made up for the project - replace them with real data before any real use."""
import math
import random

from database import q, ex, ex_many

PLACES = [
    ("Telangana", "Hyderabad", ["Madhapur", "Gachibowli", "Kukatpally", "Secunderabad", "Ameerpet", "LB Nagar"]),
    ("Telangana", "Rangareddy", ["Shamshabad", "Ibrahimpatnam"]),
    ("Karnataka", "Bengaluru Urban", ["Whitefield", "Koramangala", "Electronic City"]),
]
# approximate centre of each area (latitude, longitude)
COORDS = {"Madhapur": (17.4486, 78.3908), "Gachibowli": (17.4401, 78.3489), "Kukatpally": (17.4948, 78.3996),
          "Secunderabad": (17.4399, 78.4983), "Ameerpet": (17.4375, 78.4483), "LB Nagar": (17.3457, 78.5522),
          "Shamshabad": (17.2403, 78.4294), "Ibrahimpatnam": (17.2230, 78.6700),
          "Whitefield": (12.9698, 77.7500), "Koramangala": (12.9352, 77.6245), "Electronic City": (12.8452, 77.6602)}
WEATHER = [
    ("Clear", 0, "Normal conditions. Use the fastest route."),
    ("Light Rain", 0, "Roads are slippery. Drive slowly, keep extra distance."),
    ("Heavy Rain", 1, "Water logging is likely. Avoid low-lying and water-logging-prone roads."),
    ("Storm", 1, "Fallen trees and water logging are likely. Avoid prone roads and flyover edges."),
    ("Fog", 0, "Low visibility. Use fog lights and prefer well-lit main roads."),
]
DRIVERS = [("Ravi Kumar", "9876500001", "TS09 AB 1234", "Madhapur"), ("Anita Reddy", "9876500002", "TS08 CD 5678", "Gachibowli"),
           ("Imran Khan", "9876500003", "TS10 EF 9012", "Kukatpally"), ("Suresh Gowda", "9876500004", "KA01 GH 3456", "Whitefield")]


def peak(h, c, w):
    return math.exp(-(((h - c) / w) ** 2))


def delay(day, hour, factor, rnd):
    """Typical delay in minutes: morning and evening peaks on weekdays, lighter at weekends."""
    if day == "Weekday":
        base = 14 * peak(hour, 9, 1.6) + 16 * peak(hour, 18, 1.8) + 3 * peak(hour, 13, 2) + 1
    elif day == "Saturday":
        base = 6 * peak(hour, 12, 2.5) + 10 * peak(hour, 19, 2.2) + 1
    else:
        base = 4 * peak(hour, 11, 3) + 6 * peak(hour, 18, 2.5) + 0.8
    return round(max(0.5, base * factor + rnd.uniform(-0.8, 0.8)), 1)


def run():
    if q("SELECT COUNT(*) AS c FROM locations")[0]["c"]:
        return                                   # already filled
    rnd = random.Random(7)                       # seeded: same sample data on every laptop
    for w in WEATHER:
        ex("INSERT INTO weather_rules(weather, avoid_prone, advice) VALUES (%s,%s,%s)", w)
    ids = {}
    for state, district, areas in PLACES:
        for area in areas:
            alat, alon = COORDS[area]
            lid = ex("INSERT INTO locations(state,district,area,lat,lon) VALUES (%s,%s,%s,%s,%s)", (state, district, area, alat, alon))
            ids[area] = lid
            for jname in (f"{area} Main Junction", f"{area} Market Junction"):      # 2 junctions per area
                jid = ex("INSERT INTO junctions(location_id,name,lat,lon) VALUES (%s,%s,%s,%s)",
                         (lid, jname, round(alat + rnd.uniform(-0.01, 0.01), 5), round(alon + rnd.uniform(-0.01, 0.01), 5)))
                factor = rnd.uniform(0.7, 1.4)
                rows = [(jid, day, hour, delay(day, hour, factor, rnd))
                        for day in ("Weekday", "Saturday", "Sunday") for hour in range(24)]
                ex_many("INSERT INTO traffic_records(junction_id,day_type,`hour`,avg_delay_min) VALUES (%s,%s,%s,%s)", rows)
            prone = 1 if rnd.random() < 0.6 else 0       # the main road floods in some areas
            ex_many("INSERT INTO route_options(location_id,route_name,via,is_main,waterlogging_prone,extra_minutes) VALUES (%s,%s,%s,%s,%s,%s)", [
                (lid, f"{area} Main Road", "Main road through the area", 1, prone, 0),
                (lid, f"{area} Flyover Route", "Flyover and service road", 0, 0, rnd.randint(4, 9)),
                (lid, f"{area} Ring Road Route", "Outer ring road", 0, 0, rnd.randint(10, 18))])
            ex("INSERT INTO police_stations(location_id,name,phone) VALUES (%s,%s,%s)",
               (lid, f"{area} Traffic Police Station", f"90000 {10000 + lid:05d}"))
    for name, phone, vehicle, area in DRIVERS:            # sample drivers so the inbox can be shown
        ex("INSERT INTO drivers(name,phone,vehicle,location_id) VALUES (%s,%s,%s,%s)", (name, phone, vehicle, ids[area]))
    print("Sample data created in MySQL.")
