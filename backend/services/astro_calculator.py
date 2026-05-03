from astropy.coordinates import SkyCoord, EarthLocation, AltAz
from astropy.time import Time
from astropy import units as u
import numpy as np
from datetime import datetime

class AstroCalculator:
    def __init__(self, observatory_config):
        self.observatory = EarthLocation(
            lat=observatory_config['latitude'] * u.deg,
            lon=observatory_config['longitude'] * u.deg,
            height=observatory_config['altitude'] * u.m
        )
        
        self.celestial_objects = [
            {
                'name': 'Andromeda Galaxy (M31)',
                'ra': 0.712775,
                'dec': 41.268750,
                'type': 'Galaxy',
                'magnitude': 3.44,
                'description': 'Nearest major galaxy to the Milky Way'
            },
            {
                'name': 'Orion Nebula (M42)',
                'ra': 5.583333,
                'dec': -5.391111,
                'type': 'Nebula',
                'magnitude': 4.0,
                'description': 'Diffuse nebula in the constellation of Orion'
            },
            {
                'name': 'Pleiades (M45)',
                'ra': 3.783333,
                'dec': 24.116667,
                'type': 'Star Cluster',
                'magnitude': 1.6,
                'description': 'Open star cluster containing middle-aged, hot B-type stars'
            },
            {
                'name': 'Whirlpool Galaxy (M51)',
                'ra': 13.505278,
                'dec': 47.195278,
                'type': 'Galaxy',
                'magnitude': 8.4,
                'description': 'Interacting grand-design spiral galaxy'
            },
            {
                'name': 'Messier 81 (M81)',
                'ra': 9.883333,
                'dec': 69.066667,
                'type': 'Galaxy',
                'magnitude': 6.9,
                'description': 'Grand-design spiral galaxy about 12 million light-years away'
            },
            {
                'name': 'Omega Centauri (NGC 5139)',
                'ra': 13.423333,
                'dec': -47.477778,
                'type': 'Star Cluster',
                'magnitude': 3.9,
                'description': 'Globular cluster in the constellation of Centaurus'
            },
            {
                'name': 'Ring Nebula (M57)',
                'ra': 18.883333,
                'dec': 33.033333,
                'type': 'Nebula',
                'magnitude': 8.8,
                'description': 'Planetary nebula in the northern constellation of Lyra'
            },
            {
                'name': 'Dumbbell Nebula (M27)',
                'ra': 19.991667,
                'dec': 22.727778,
                'type': 'Nebula',
                'magnitude': 7.5,
                'description': 'Planetary nebula in the constellation Vulpecula'
            },
            {
                'name': 'Andromeda II (NGC 147)',
                'ra': 0.616667,
                'dec': 48.550000,
                'type': 'Galaxy',
                'magnitude': 9.4,
                'description': 'Dwarf spheroidal galaxy in the constellation Cassiopeia'
            },
            {
                'name': 'Bodes Galaxy (M82)',
                'ra': 9.933333,
                'dec': 69.683333,
                'type': 'Galaxy',
                'magnitude': 8.4,
                'description': 'Starburst galaxy about 12 million light-years away'
            }
        ]
    
    def get_common_celestial_objects(self):
        return self.celestial_objects
    
    def get_object_by_name(self, name):
        name_lower = name.lower()
        for obj in self.celestial_objects:
            if name_lower in obj['name'].lower():
                return obj
        
        try:
            coord = SkyCoord.from_name(name)
            return {
                'name': name,
                'ra': coord.ra.hour,
                'dec': coord.dec.degree,
                'type': 'Unknown',
                'description': f'Resolved from name: {name}'
            }
        except Exception:
            return None
    
    def equatorial_to_altaz(self, ra, dec, observation_time=None):
        if observation_time is None:
            observation_time = datetime.utcnow()
        
        time_obj = Time(observation_time)
        
        coord = SkyCoord(
            ra=ra * u.hour,
            dec=dec * u.deg,
            frame='icrs'
        )
        
        altaz_frame = AltAz(
            obstime=time_obj,
            location=self.observatory
        )
        
        altaz_coord = coord.transform_to(altaz_frame)
        
        return altaz_coord.alt.degree, altaz_coord.az.degree
    
    def altaz_to_equatorial(self, alt, az, observation_time=None):
        if observation_time is None:
            observation_time = datetime.utcnow()
        
        time_obj = Time(observation_time)
        
        altaz_coord = SkyCoord(
            alt=alt * u.deg,
            az=az * u.deg,
            frame=AltAz(obstime=time_obj, location=self.observatory)
        )
        
        icrs_coord = altaz_coord.transform_to('icrs')
        
        return icrs_coord.ra.hour, icrs_coord.dec.degree
    
    def calculate_tracking_rates(self, ra, dec, observation_time=None):
        if observation_time is None:
            observation_time = datetime.utcnow()
        
        time_obj = Time(observation_time)
        
        coord = SkyCoord(
            ra=ra * u.hour,
            dec=dec * u.deg,
            frame='icrs'
        )
        
        altaz_frame = AltAz(
            obstime=time_obj,
            location=self.observatory
        )
        
        altaz_now = coord.transform_to(altaz_frame)
        
        future_time = time_obj + 1 * u.minute
        altaz_future = coord.transform_to(
            AltAz(obstime=future_time, location=self.observatory)
        )
        
        delta_alt = altaz_future.alt.degree - altaz_now.alt.degree
        delta_az = altaz_future.az.degree - altaz_now.az.degree
        
        dec_rad = np.radians(dec)
        cos_dec = np.cos(dec_rad)
        if cos_dec != 0:
            ra_rate = delta_az / cos_dec
        else:
            ra_rate = delta_az
        
        dec_rate = delta_alt
        
        return ra_rate, dec_rate
    
    def get_object_current_position(self, ra, dec):
        current_time = datetime.utcnow()
        alt, az = self.equatorial_to_altaz(ra, dec, current_time)
        return alt, az
    
    def is_object_visible(self, ra, dec, min_altitude=10):
        alt, _ = self.get_object_current_position(ra, dec)
        return alt > min_altitude
