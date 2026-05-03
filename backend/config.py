TELESCOPE_CONFIG = {
    "min_ra": 0.0,
    "max_ra": 24.0,
    "min_dec": -90.0,
    "max_dec": 90.0,
    "slew_speed": 0.5,
    "tracking_speed": 15.0,
}

CAMERA_CONFIG = {
    "min_exposure": 0.1,
    "max_exposure": 3600.0,
    "default_exposure": 5.0,
    "available_filters": ["U", "B", "V", "R", "I", "Luminance", "Ha", "OIII", "SII"],
    "default_filter": "V",
    "image_width": 1024,
    "image_height": 1024,
}

OBSERVATORY_CONFIG = {
    "latitude": 34.0,
    "longitude": -118.0,
    "altitude": 100.0,
    "timezone": "UTC",
}

TRACKING_CONFIG = {
    "update_interval": 1.0,
    "correction_threshold": 0.01,
}

DATABASE_CONFIG = {
    "path": "observations.db",
}
