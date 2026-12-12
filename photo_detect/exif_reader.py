from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS

try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
except ImportError:
    pass

EXIF_IFD_ID = 0x8769
GPS_IFD_ID = 0x8825


def _convert_to_degrees(value):
    degrees, minutes, seconds = [float(v) for v in value]
    return degrees + minutes / 60 + seconds / 3600


def _get_gps(gps_ifd):
    if not gps_ifd:
        return None

    gps = {GPSTAGS.get(k, k): v for k, v in gps_ifd.items()}

    lat = gps.get("GPSLatitude")
    lon = gps.get("GPSLongitude")

    if not lat or not lon:
        return None

    latitude = _convert_to_degrees(lat)
    longitude = _convert_to_degrees(lon)
    if gps.get("GPSLatitudeRef", "N") != "N":
        latitude = -latitude
    if gps.get("GPSLongitudeRef", "E") != "E":
        longitude = -longitude

    return latitude, longitude


def read_exif(image_path):
    image = Image.open(image_path)
    raw_exif = image.getexif()
    if not raw_exif:
        return None

    base = {TAGS.get(k, k): v for k, v in raw_exif.items()}
    detailed = {TAGS.get(k, k): v for k, v in raw_exif.get_ifd(EXIF_IFD_ID).items()}
    gps_ifd = raw_exif.get_ifd(GPS_IFD_ID)

    result = {
        "date": detailed.get("DateTimeOriginal") or base.get("DateTime"),
        "camera": f"{base.get('Make', '')} {base.get('Model', '')}".strip() or None,
        "settings": {
            "iso": detailed.get("ISOSpeedRatings"),
            "f_number": detailed.get("FNumber"),
            "exposure": detailed.get("ExposureTime"),
            "focal_length": detailed.get("FocalLength"),
        },
        "gps": _get_gps(gps_ifd),
    }
    return result
