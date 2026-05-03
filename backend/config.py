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
    "default_frame_exposure": 30.0,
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
    "max_tracking_error_arcsec": 1.0,
    "warning_tracking_error_arcsec": 0.5,
}

DATABASE_CONFIG = {
    "path": "observations.db",
}

MONITOR_CONFIG = {
    "update_interval": 1.0,
    "max_history_samples": 3600,
    "alert_cooldown_seconds": 60.0,
}

RECOVERY_CONFIG = {
    "max_recovery_attempts": 3,
    "circuit_breaker_failure_threshold": 5,
    "circuit_breaker_recovery_timeout": 30.0,
    "retry_initial_delay": 1.0,
    "retry_backoff_multiplier": 2.0,
    "max_retry_delay": 30.0,
}

HIGH_PRECISION_CONFIG = {
    "enable_atmospheric_refraction": True,
    "enable_pointing_model": True,
    "enable_parallax": False,
    "enable_precession_nutation": True,
    "default_air_pressure_hpa": 1013.25,
    "default_temperature_c": 15.0,
    "default_relative_humidity": 0.5,
}
