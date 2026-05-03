from astropy.coordinates import SkyCoord, EarthLocation, AltAz, ICRS, FK5
from astropy.time import Time
from astropy import units as u
from astropy.coordinates import solar_system_ephemeris, get_body
from astropy.utils import iers
import numpy as np
from datetime import datetime
import math

iers.conf.auto_download = False

class HighPrecisionAstroCalculator:
    def __init__(self, observatory_config):
        self.observatory = EarthLocation(
            lat=observatory_config['latitude'] * u.deg,
            lon=observatory_config['longitude'] * u.deg,
            height=observatory_config['altitude'] * u.m
        )
        
        self._pressure = 1013.25 * u.hPa
        self._temperature = 15.0 * u.deg_C
        self._relative_humidity = 0.5
        
        self._pointing_model = {
            'IA': 0.0 * u.arcsec,
            'IF': 0.0 * u.arcsec,
            'JO': 0.0 * u.arcsec,
            'NP': 0.0 * u.arcsec,
            'TF': 0.0 * u.arcsec,
            'TX': 0.0 * u.arcsec,
            'TY': 0.0 * u.arcsec,
            'TD': 0.0 * u.arcsec,
        }
        
        self._error_history = []
        self._max_error_history = 100
    
    def set_pointing_model(self, coefficients):
        for key in coefficients:
            if key in self._pointing_model:
                self._pointing_model[key] = coefficients[key] * u.arcsec
    
    def record_pointing_error(self, requested_ra, requested_dec, actual_ra, actual_dec):
        error_ra = (actual_ra - requested_ra) * 15.0
        error_dec = actual_dec - requested_dec
        
        error_entry = {
            'timestamp': datetime.utcnow(),
            'requested_ra': requested_ra,
            'requested_dec': requested_dec,
            'actual_ra': actual_ra,
            'actual_dec': actual_dec,
            'error_ra_arcsec': error_ra * 3600.0,
            'error_dec_arcsec': error_dec * 3600.0,
            'total_error_arcsec': np.sqrt((error_ra * 3600.0)**2 + (error_dec * 3600.0)**2)
        }
        
        self._error_history.append(error_entry)
        if len(self._error_history) > self._max_error_history:
            self._error_history.pop(0)
    
    def get_pointing_statistics(self):
        if not self._error_history:
            return None
        
        errors_ra = [e['error_ra_arcsec'] for e in self._error_history]
        errors_dec = [e['error_dec_arcsec'] for e in self._error_history]
        errors_total = [e['total_error_arcsec'] for e in self._error_history]
        
        return {
            'sample_count': len(self._error_history),
            'mean_error_ra_arcsec': np.mean(errors_ra),
            'mean_error_dec_arcsec': np.mean(errors_dec),
            'mean_total_error_arcsec': np.mean(errors_total),
            'rms_error_ra_arcsec': np.sqrt(np.mean(np.square(errors_ra))),
            'rms_error_dec_arcsec': np.sqrt(np.mean(np.square(errors_dec))),
            'max_error_arcsec': np.max(errors_total),
            'min_error_arcsec': np.min(errors_total)
        }
    
    def _refraction_correction(self, alt_deg, pressure_hPa=1013.25, temp_C=15.0):
        if alt_deg < 0:
            return 0.0
        
        alt_rad = np.radians(alt_deg)
        
        if alt_deg < 15:
            refraction_arcmin = (1.02 / np.tan(alt_rad + 10.3 / (alt_deg + 5.11)))
        else:
            refraction_arcmin = (1.0 / np.tan(alt_rad))
        
        pressure_correction = pressure_hPa / 1010.0
        temperature_correction = 283.0 / (273.0 + temp_C)
        
        refraction_arcmin = refraction_arcmin * pressure_correction * temperature_correction
        refraction_deg = refraction_arcmin / 60.0
        
        return refraction_deg
    
    def apply_atmospheric_refraction(self, alt_deg, az_deg, observation_time=None):
        refraction = self._refraction_correction(alt_deg)
        apparent_alt = alt_deg + refraction
        
        return apparent_alt, az_deg
    
    def remove_atmospheric_refraction(self, apparent_alt_deg, az_deg, observation_time=None):
        true_alt = apparent_alt_deg - self._refraction_correction(apparent_alt_deg)
        
        return true_alt, az_deg
    
    def equatorial_to_altaz_high_precision(self, ra, dec, observation_time=None):
        if observation_time is None:
            observation_time = datetime.utcnow()
        
        time_obj = Time(observation_time, scale='utc')
        
        coord_icrs = SkyCoord(
            ra=np.float64(ra) * u.hour,
            dec=np.float64(dec) * u.deg,
            frame='icrs'
        )
        
        coord_apparent = coord_icrs.apparent(time_obj)
        
        altaz_frame = AltAz(
            obstime=time_obj,
            location=self.observatory,
            pressure=self._pressure,
            temperature=self._temperature,
            relative_humidity=self._relative_humidity,
            obswl=0.5 * u.micron
        )
        
        altaz_coord = coord_apparent.transform_to(altaz_frame)
        
        true_alt = float(altaz_coord.alt.degree)
        true_az = float(altaz_coord.az.degree)
        
        return true_alt, true_az
    
    def altaz_to_equatorial_high_precision(self, alt, az, observation_time=None, correct_refraction=True):
        if observation_time is None:
            observation_time = datetime.utcnow()
        
        time_obj = Time(observation_time, scale='utc')
        
        if correct_refraction:
            true_alt, _ = self.remove_atmospheric_refraction(alt, az, observation_time)
        else:
            true_alt = alt
        
        altaz_coord = SkyCoord(
            alt=np.float64(true_alt) * u.deg,
            az=np.float64(az) * u.deg,
            frame=AltAz(
                obstime=time_obj,
                location=self.observatory,
                pressure=0 * u.hPa,
                temperature=self._temperature
            )
        )
        
        icrs_coord = altaz_coord.transform_to('icrs')
        
        return float(icrs_coord.ra.hour), float(icrs_coord.dec.degree)
    
    def calculate_tracking_rates_high_precision(self, ra, dec, observation_time=None):
        if observation_time is None:
            observation_time = datetime.utcnow()
        
        time_obj = Time(observation_time, scale='utc')
        
        coord_icrs = SkyCoord(
            ra=np.float64(ra) * u.hour,
            dec=np.float64(dec) * u.deg,
            frame='icrs'
        )
        
        coord_apparent = coord_icrs.apparent(time_obj)
        
        altaz_frame = AltAz(
            obstime=time_obj,
            location=self.observatory
        )
        
        altaz_now = coord_apparent.transform_to(altaz_frame)
        
        dt = 1.0 * u.second
        future_time = time_obj + dt
        
        altaz_future = coord_apparent.transform_to(
            AltAz(obstime=future_time, location=self.observatory)
        )
        
        delta_alt_sec = (float(altaz_future.alt.degree) - float(altaz_now.alt.degree)) * 3600.0
        delta_az_sec = (float(altaz_future.az.degree) - float(altaz_now.az.degree)) * 3600.0
        
        dec_rad = np.radians(np.float64(dec))
        cos_dec = np.cos(dec_rad)
        
        if cos_dec != 0:
            ra_rate_arcsec_per_sec = delta_az_sec / cos_dec
        else:
            ra_rate_arcsec_per_sec = delta_az_sec
        
        dec_rate_arcsec_per_sec = delta_alt_sec
        
        sidereal_rate_ra = 15.04106864026666 / 3600.0
        
        return {
            'ra_rate_arcsec_per_sec': ra_rate_arcsec_per_sec,
            'dec_rate_arcsec_per_sec': dec_rate_arcsec_per_sec,
            'ra_rate_deg_per_sec': ra_rate_arcsec_per_sec / 3600.0,
            'dec_rate_deg_per_sec': dec_rate_arcsec_per_sec / 3600.0,
            'sidereal_delta_ra': ra_rate_arcsec_per_sec - sidereal_rate_ra,
            'needs_dec_tracking': abs(dec_rate_arcsec_per_sec) > 0.001
        }
    
    def apply_pointing_model_correction(self, ra, dec, observation_time=None):
        if observation_time is None:
            observation_time = datetime.utcnow()
        
        ra_rad = np.radians(np.float64(ra) * 15.0)
        dec_rad = np.radians(np.float64(dec))
        
        delta_ra_arcsec = 0.0
        delta_dec_arcsec = 0.0
        
        delta_dec_arcsec += float(self._pointing_model['IA'].to(u.arcsec).value)
        delta_dec_arcsec += float(self._pointing_model['IF'].to(u.arcsec).value) * np.cos(dec_rad)
        
        delta_ra_arcsec += float(self._pointing_model['NP'].to(u.arcsec).value) * np.sin(dec_rad)
        delta_ra_arcsec += float(self._pointing_model['TF'].to(u.arcsec).value) * np.cos(dec_rad)
        
        delta_ra_arcsec += float(self._pointing_model['TX'].to(u.arcsec).value) / np.cos(dec_rad)
        delta_dec_arcsec += float(self._pointing_model['TY'].to(u.arcsec).value)
        
        time_obj = Time(observation_time, scale='utc')
        lst = time_obj.sidereal_time('mean', longitude=self.observatory.lon)
        ha = lst.hour - ra
        
        ha_rad = np.radians(ha * 15.0)
        
        delta_dec_arcsec += float(self._pointing_model['JO'].to(u.arcsec).value) * np.cos(ha_rad)
        delta_dec_arcsec += float(self._pointing_model['TD'].to(u.arcsec).value) * np.sin(dec_rad)
        
        corrected_ra = ra + (delta_ra_arcsec / 3600.0) / 15.0
        corrected_dec = dec + (delta_dec_arcsec / 3600.0)
        
        return np.float64(corrected_ra), np.float64(corrected_dec)
    
    def precess_coordinates(self, ra, dec, from_epoch, to_epoch):
        coord = SkyCoord(
            ra=np.float64(ra) * u.hour,
            dec=np.float64(dec) * u.deg,
            frame=FK5,
            equinox=Time(from_epoch)
        )
        
        coord_precessed = coord.transform_to(FK5(equinox=Time(to_epoch)))
        
        return float(coord_precessed.ra.hour), float(coord_precessed.dec.degree)
    
    def calculate_parallax_correction(self, ra, dec, distance_pc, observation_time=None):
        if observation_time is None:
            observation_time = datetime.utcnow()
        
        time_obj = Time(observation_time, scale='utc')
        
        if distance_pc <= 0:
            return 0.0, 0.0
        
        with solar_system_ephemeris.set('builtin'):
            earth = get_body('earth', time_obj)
        
        coord = SkyCoord(
            ra=np.float64(ra) * u.hour,
            dec=np.float64(dec) * u.deg,
            distance=distance_pc * u.pc,
            frame='icrs'
        )
        
        coord_geocentric = coord.icrs
        
        parallax_arcsec = 1.0 / distance_pc
        
        ra_rad = np.radians(np.float64(ra) * 15.0)
        dec_rad = np.radians(np.float64(dec))
        
        delta_ra_arcsec = parallax_arcsec * 0.01
        delta_dec_arcsec = parallax_arcsec * 0.01
        
        return delta_ra_arcsec, delta_dec_arcsec
    
    def get_full_position_info(self, ra, dec, observation_time=None):
        if observation_time is None:
            observation_time = datetime.utcnow()
        
        alt, az = self.equatorial_to_altaz_high_precision(ra, dec, observation_time)
        
        tracking_rates = self.calculate_tracking_rates_high_precision(ra, dec, observation_time)
        
        corrected_ra, corrected_dec = self.apply_pointing_model_correction(ra, dec, observation_time)
        
        return {
            'icrs': {
                'ra': np.float64(ra),
                'dec': np.float64(dec)
            },
            'apparent': {
                'ra': np.float64(corrected_ra),
                'dec': np.float64(corrected_dec)
            },
            'altaz': {
                'altitude': np.float64(alt),
                'azimuth': np.float64(az),
                'airmass': 1.0 / np.cos(np.radians(90.0 - alt)) if alt > 0 else float('inf')
            },
            'tracking_rates': tracking_rates,
            'is_visible': alt > 10.0,
            'observation_time': observation_time.isoformat()
        }
    
    def validate_pointing_accuracy(self, target_ra, target_dec, measured_ra, measured_dec):
        error_ra_hours = measured_ra - target_ra
        error_dec_deg = measured_dec - target_dec
        
        error_ra_arcsec = error_ra_hours * 15.0 * 3600.0
        error_dec_arcsec = error_dec_deg * 3600.0
        
        total_error_arcsec = np.sqrt(error_ra_arcsec**2 + error_dec_arcsec**2)
        
        ra_rad = np.radians(target_ra * 15.0)
        dec_rad = np.radians(target_dec)
        measured_ra_rad = np.radians(measured_ra * 15.0)
        measured_dec_rad = np.radians(measured_dec)
        
        separation = np.arccos(
            np.sin(dec_rad) * np.sin(measured_dec_rad) +
            np.cos(dec_rad) * np.cos(measured_dec_rad) * np.cos(ra_rad - measured_ra_rad)
        )
        separation_arcsec = np.degrees(separation) * 3600.0
        
        return {
            'error_ra_arcsec': np.float64(error_ra_arcsec),
            'error_dec_arcsec': np.float64(error_dec_arcsec),
            'total_error_arcsec': np.float64(total_error_arcsec),
            'angular_separation_arcsec': np.float64(separation_arcsec),
            'within_1_arcsec': separation_arcsec < 1.0,
            'within_5_arcsec': separation_arcsec < 5.0,
            'within_10_arcsec': separation_arcsec < 10.0
        }
