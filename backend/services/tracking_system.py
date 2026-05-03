import threading
import time
from datetime import datetime

class TrackingSystem:
    def __init__(self, telescope, astro_calculator, config):
        self.telescope = telescope
        self.astro_calculator = astro_calculator
        self.config = config
        
        self._is_tracking = False
        self._tracking_thread = None
        self._lock = threading.Lock()
        
        self._target_ra = None
        self._target_dec = None
        self._tracking_start_time = None
    
    def is_tracking(self):
        with self._lock:
            return self._is_tracking
    
    def start_tracking(self, target_ra, target_dec):
        with self._lock:
            if self._is_tracking:
                return False
            
            if self.telescope.is_slewing():
                return False
            
            self._target_ra = target_ra
            self._target_dec = target_dec
            self._tracking_start_time = datetime.now()
            self._is_tracking = True
        
        self._tracking_thread = threading.Thread(target=self._tracking_loop)
        self._tracking_thread.daemon = True
        self._tracking_thread.start()
        
        return True
    
    def stop_tracking(self):
        with self._lock:
            if not self._is_tracking:
                return False
            
            self._is_tracking = False
        
        if self._tracking_thread:
            self._tracking_thread.join(timeout=2)
        
        return True
    
    def _tracking_loop(self):
        while True:
            with self._lock:
                if not self._is_tracking:
                    break
            
            current_ra, current_dec = self.telescope.get_current_position()
            
            current_time = datetime.utcnow()
            target_alt, target_az = self.astro_calculator.equatorial_to_altaz(
                self._target_ra, self._target_dec, current_time
            )
            
            ra_rate, dec_rate = self.astro_calculator.calculate_tracking_rates(
                self._target_ra, self._target_dec, current_time
            )
            
            delta_ra = self._target_ra - current_ra
            delta_dec = self._target_dec - current_dec
            
            correction_factor = self.config['update_interval'] / 60.0
            
            if abs(delta_ra) > self.config['correction_threshold']:
                ra_adjustment = ra_rate * correction_factor * 0.1
            else:
                ra_adjustment = ra_rate * correction_factor * 0.01
            
            if abs(delta_dec) > self.config['correction_threshold']:
                dec_adjustment = dec_rate * correction_factor * 0.1
            else:
                dec_adjustment = dec_rate * correction_factor * 0.01
            
            self.telescope.adjust_position(ra_adjustment, dec_adjustment)
            
            time.sleep(self.config['update_interval'])
    
    def get_tracking_status(self):
        with self._lock:
            return {
                'is_tracking': self._is_tracking,
                'target_ra': self._target_ra,
                'target_dec': self._target_dec,
                'tracking_start_time': self._tracking_start_time.isoformat() if self._tracking_start_time else None
            }
    
    def update_target(self, new_ra, new_dec):
        with self._lock:
            if not self._is_tracking:
                return False
            
            self._target_ra = new_ra
            self._target_dec = new_dec
            
            return True
