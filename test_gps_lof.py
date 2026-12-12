
from gpsmodel import check_gps

tests = [
    ("Normal location", 10, 5, 5),
    ("Normal registration", 20, 8, 10),
    ("Unusual distance", 85, 5, 5),
    ("Unusual registration time", 20, 15, 5),
    ("Unusual combined values", 70, 14, 25),
    ("Very close to classroom", 2, 1, 3)
]

print("IMPROVED GPS LOF TESTING")
print("=" * 65)

for name, distance, minutes, accuracy in tests:

    result = check_gps(distance, minutes, accuracy)

    print(f"\nTest: {name}")
    print(f"Distance: {distance} m")
    print(f"Time: {minutes} min")
    print(f"GPS accuracy: {accuracy} m")
    print(f"AI result: {result}")

print("\nTesting completed.")
