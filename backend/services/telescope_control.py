import time
import threading
from datetime import datetime

class TelescopeSimulator:
    def __init__(self, config):
        self.config = config
        self.current_ra = 12.0
        self.current_dec = 0.0
        self.target_ra = 12.0
        self.target_dec = 0.0
        self._is_slewing = False
        self._slew_thread = None
        self._lock = threading.Lock()
    
    def get_current_position(self):
        with self._lock:
            return self.current_ra, self.current_dec
    
    def is_slewing(self):
        with self._lock:
            return self._is_slewing
    
    def slew_to(self, ra, dec):
        if ra < self.config['min_ra'] or ra > self.config['max_ra']:
            raise ValueError(f"RA must be between {self.config['min_ra']} and {self.config['max_ra']}")
        if dec < self.config['min_dec'] or dec > self.config['max_dec']:
            raise ValueError(f"Dec must be between {self.config['min_dec']} and {self.config['max_dec']}")
        
        with self._lock:
            if self._is_slewing:
                self._is_slewing = False
                if self._slew_thread:
                    self._slew_thread.join(timeout=1)
            
            self.target_ra = ra
            self.target_dec = dec
            self._is_slewing = True
        
        self._slew_thread = threading.Thread(target=self._perform_slew)
        self._slew_thread.daemon = True
        self._slew_thread.start()
    
    def _perform_slew(self):
        start_ra, start_dec = self.get_current_position()
        start_time = time.time()
        
        delta_ra = self.target_ra - start_ra
        delta_dec = self.target_dec - start_dec
        
        total_distance = (delta_ra ** 2 + delta_dec ** 2) ** 0.5
        
        if total_distance < 0.001:
            with self._lock:
                self._is_slewing = False
            return
        
        slew_duration = total_distance / self.config['slew_speed']
        
        elapsed = 0
        while elapsed < slew_duration:
            with self._lock:
                if not self._is_slewing:
                    break
            
            elapsed = time.time() - start_time
            progress = min(elapsed / slew_duration, 1.0)
            
            with self._lock:
                self.current_ra = start_ra + delta_ra * progress
                self.current_dec = start_dec + delta_dec * progress
            
            time.sleep(0.1)
        
        with self._lock:
            self.current_ra = self.target_ra
            self.current_dec = self.target_dec
            self._is_slewing = False
    
    def adjust_position(self, delta_ra, delta_dec):
        with self._lock:
            if self._is_slewing:
                return False
            
            new_ra = self.current_ra + delta_ra
            new_dec = self.current_dec + delta_dec
            
            new_ra = max(self.config['min_ra'], min(self.config['max_ra'], new_ra))
            new_dec = max(self.config['min_dec'], min(self.config['max_dec'], new_dec))
            
            self.current_ra = new_ra
            self.current_dec = new_dec
            
            return True
    
    def stop_slew(self):
        with self._lock:
            self._is_slewing = False
        
        if self._slew_thread:
            self._slew_thread.join(timeout=2)
