import os
import time
from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS
import pandas as pd
import folium
from geopy.geocoders import Nominatim

IMAGE_FOLDER = "foto"
OUTPUT_HTML = "photo_report.html"

geolocator = Nominatim(user_agent="photo_exif_report")


def get_exif_data(image):
    exif = {}
    info = image._getexif()

    if not info:
        return exif

    for tag, value in info.items():
        decoded = TAGS.get(tag, tag)

        if decoded == "GPSInfo":
            gps_data = {}
            for t in value:
                sub_decoded = GPSTAGS.get(t, t)
                gps_data[sub_decoded] = value[t]
            exif["GPSInfo"] = gps_data
        else:
            exif[decoded] = value

    return exif


def convert_to_degrees(value):
    d = value[0]
    m = value[1]
    s = value[2]
    return d + (m / 60.0) + (s / 3600.0)


def get_coordinates(gps_info):

    lat = convert_to_degrees(gps_info["GPSLatitude"])
    lon = convert_to_degrees(gps_info["GPSLongitude"])

    if gps_info["GPSLatitudeRef"] != "N":
        lat = -lat

    if gps_info["GPSLongitudeRef"] != "E":
        lon = -lon

    return lat, lon


rows = []

for file in os.listdir(IMAGE_FOLDER):

    if not file.lower().endswith((".jpg", ".jpeg", ".png")):
        continue

    path = os.path.join(IMAGE_FOLDER, file)

    img = Image.open(path)
    exif = get_exif_data(img)

    make = exif.get("Make")
    model = exif.get("Model")

    timestamps = {
        "original": exif.get("DateTimeOriginal"),
        "digitized": exif.get("DateTimeDigitized"),
        "modified": exif.get("DateTime")
    }

    lat, lon = None, None
    address = None
    map_html = ""

    if "GPSInfo" in exif:

        lat, lon = get_coordinates(exif["GPSInfo"])

        try:
            location = geolocator.reverse((lat, lon), language="en")
            if location:
                address = location.address
        except:
            address = None

        # rispetto rate limit nominatim
        time.sleep(1)

        m = folium.Map(location=[lat, lon], zoom_start=15)

        folium.Marker(
            [lat, lon],
            popup=f"{file}<br>{make} {model}"
        ).add_to(m)

        map_html = m._repr_html_()

    rows.append({
        "file": file,
        "make": make,
        "model": model,
        "datetime_original": timestamps["original"],
        "datetime_digitized": timestamps["digitized"],
        "datetime_modified": timestamps["modified"],
        "latitude": lat,
        "longitude": lon,
        "address": address,
        "map": map_html
    })


df = pd.DataFrame(rows)


# genera report html
html = """
<html>
<head>
<meta charset="utf-8">
<style>

body { font-family: Arial; }

table {
border-collapse: collapse;
width: 100%;
}

th, td {
border: 1px solid #ccc;
padding: 8px;
text-align: left;
vertical-align: top;
}

iframe {
width: 300px;
height: 200px;
border: none;
}

</style>
</head>
<body>

<h2>Photo EXIF Report</h2>

<table>
<tr>
<th>File</th>
<th>Camera</th>
<th>Timestamps</th>
<th>Coordinates</th>
<th>Address</th>
<th>Map</th>
</tr>
"""

for _, r in df.iterrows():

    timestamps = f"""
    original: {r['datetime_original']}<br>
    digitized: {r['datetime_digitized']}<br>
    modified: {r['datetime_modified']}
    """

    coords = f"{r['latitude']}, {r['longitude']}" if pd.notna(r["latitude"]) else ""

    html += f"""
<tr>
<td>
<b>{r['file']}</b><br>
<img src="{IMAGE_FOLDER}/{r['file']}" style="max-width:200px;">
</td>
<td>{r['make']} {r['model']}</td>
<td>{timestamps}</td>
<td>{coords}</td>
<td>{r['address']}</td>
<td>{r['map']}</td>
</tr>
"""

html += "</table></body></html>"


with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
    f.write(html)

print("Report generato:", OUTPUT_HTML)