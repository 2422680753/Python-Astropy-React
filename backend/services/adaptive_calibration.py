import threading
import time
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Any, List, Optional, Callable, Tuple
from collections import deque
import numpy as np
import json
import os

class CalibrationState(Enum):
    IDLE = 'idle'
    LEARNING = 'learning'
    CALIBRATING = 'calibrating'
    CONVERGED = 'converged'
    DRIFTING = 'drifting'

@dataclass
class PIDConfig:
    kp: float = 0.5
    ki: float = 0.1
    kd: float = 0.05
    max_integral: float = 10.0
    dead_zone_arcsec: float = 0.1
    max_correction_arcsec: float = 5.0

@dataclass
class ErrorSample:
    timestamp: datetime
    target_ra: float
    target_dec: float
    actual_ra: float
    actual_dec: float
    error_ra_arcsec: float
    error_dec_arcsec: float
    correction_ra_arcsec: float = 0.0
    correction_dec_arcsec: float = 0.0
    temperature: Optional[float] = None
    altitude: Optional[float] = None

@dataclass
class CalibrationModel:
    offset_ra_arcsec: float = 0.0
    offset_dec_arcsec: float = 0.0
    scale_ra: float = 1.0
    scale_dec: float = 1.0
    skew: float = 0.0
    temperature_coeff_ra: float = 0.0
    temperature_coeff_dec: float = 0.0
    altitude_coeff_ra: float = 0.0
    altitude_coeff_dec: float = 0.0
    last_updated: Optional[datetime] = None
    sample_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'offset_ra_arcsec': self.offset_ra_arcsec,
            'offset_dec_arcsec': self.offset_dec_arcsec,
            'scale_ra': self.scale_ra,
            'scale_dec': self.scale_dec,
            'skew': self.skew,
            'temperature_coeff_ra': self.temperature_coeff_ra,
            'temperature_coeff_dec': self.temperature_coeff_dec,
            'altitude_coeff_ra': self.altitude_coeff_ra,
            'altitude_coeff_dec': self.altitude_coeff_dec,
            'last_updated': self.last_updated.isoformat() if self.last_updated else None,
            'sample_count': self.sample_count,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CalibrationModel':
        model = cls()
        model.offset_ra_arcsec = data.get('offset_ra_arcsec', 0.0)
        model.offset_dec_arcsec = data.get('offset_dec_arcsec', 0.0)
        model.scale_ra = data.get('scale_ra', 1.0)
        model.scale_dec = data.get('scale_dec', 1.0)
        model.skew = data.get('skew', 0.0)
        model.temperature_coeff_ra = data.get('temperature_coeff_ra', 0.0)
        model.temperature_coeff_dec = data.get('temperature_coeff_dec', 0.0)
        model.altitude_coeff_ra = data.get('altitude_coeff_ra', 0.0)
        model.altitude_coeff_dec = data.get('altitude_coeff_dec', 0.0)
        if data.get('last_updated'):
            model.last_updated = datetime.fromisoformat(data['last_updated'])
        model.sample_count = data.get('sample_count', 0)
        return model

class PIDController:
    def __init__(self, config: PIDConfig = None):
        self.config = config or PIDConfig()
        
        self._integral_ra = 0.0
        self._integral_dec = 0.0
        self._last_error_ra = 0.0
        self._last_error_dec = 0.0
        self._last_time: Optional[float] = None
        
        self._lock = threading.Lock()
    
    def reset(self):
        with self._lock:
            self._integral_ra = 0.0
            self._integral_dec = 0.0
            self._last_error_ra = 0.0
            self._last_error_dec = 0.0
            self._last_time = None
    
    def calculate_correction(
        self, 
        error_ra_arcsec: float, 
        error_dec_arcsec: float,
        current_time: Optional[float] = None
    ) -> Tuple[float, float]:
        with self._lock:
            if current_time is None:
                current_time = time.time()
            
            if self._last_time is None:
                self._last_time = current_time
                self._last_error_ra = error_ra_arcsec
                self._last_error_dec = error_dec_arcsec
                return 0.0, 0.0
            
            dt = current_time - self._last_time
            if dt <= 0:
                dt = 0.001
            
            if abs(error_ra_arcsec) > self.config.dead_zone_arcsec:
                self._integral_ra += error_ra_arcsec * dt
                self._integral_ra = np.clip(
                    self._integral_ra, 
                    -self.config.max_integral, 
                    self.config.max_integral
                )
            
            if abs(error_dec_arcsec) > self.config.dead_zone_arcsec:
                self._integral_dec += error_dec_arcsec * dt
                self._integral_dec = np.clip(
                    self._integral_dec, 
                    -self.config.max_integral, 
                    self.config.max_integral
                )
            
            derivative_ra = (error_ra_arcsec - self._last_error_ra) / dt if dt > 0 else 0.0
            derivative_dec = (error_dec_arcsec - self._last_error_dec) / dt if dt > 0 else 0.0
            
            correction_ra = (
                self.config.kp * error_ra_arcsec +
                self.config.ki * self._integral_ra +
                self.config.kd * derivative_ra
            )
            
            correction_dec = (
                self.config.kp * error_dec_arcsec +
                self.config.ki * self._integral_dec +
                self.config.kd * derivative_dec
            )
            
            correction_ra = np.clip(
                correction_ra, 
                -self.config.max_correction_arcsec, 
                self.config.max_correction_arcsec
            )
            correction_dec = np.clip(
                correction_dec, 
                -self.config.max_correction_arcsec, 
                self.config.max_correction_arcsec
            )
            
            self._last_error_ra = error_ra_arcsec
            self._last_error_dec = error_dec_arcsec
            self._last_time = current_time
            
            return correction_ra, correction_dec
    
    def get_state(self) -> Dict[str, Any]:
        with self._lock:
            return {
                'integral_ra': self._integral_ra,
                'integral_dec': self._integral_dec,
                'last_error_ra': self._last_error_ra,
                'last_error_dec': self._last_error_dec,
                'config': {
                    'kp': self.config.kp,
                    'ki': self.config.ki,
                    'kd': self.config.kd,
                }
            }

class AdaptiveCalibrator:
    def __init__(
        self,
        pid_config: PIDConfig = None,
        max_samples: int = 1000,
        calibration_dir: str = 'calibration'
    ):
        self.pid = PIDController(pid_config)
        self._samples: deque = deque(maxlen=max_samples)
        self._calibration_model = CalibrationModel()
        self._state = CalibrationState.IDLE
        self._calibration_dir = calibration_dir
        
        self._target_ra: Optional[float] = None
        self._target_dec: Optional[float] = None
        self._is_tracking: bool = False
        
        self._lock = threading.Lock()
        self._calibration_thread: Optional[threading.Thread] = None
        self._stop_calibration = False
        
        self._convergence_threshold_arcsec = 0.5
        self._drift_threshold_arcsec = 2.0
        self._learning_rate = 0.1
        
        os.makedirs(calibration_dir, exist_ok=True)
        self._load_calibration()
    
    def _load_calibration(self):
        model_path = os.path.join(self._calibration_dir, 'calibration_model.json')
        if os.path.exists(model_path):
            try:
                with open(model_path, 'r') as f:
                    data = json.load(f)
                    self._calibration_model = CalibrationModel.from_dict(data)
            except Exception as e:
                print(f'Failed to load calibration model: {e}')
    
    def _save_calibration(self):
        model_path = os.path.join(self._calibration_dir, 'calibration_model.json')
        try:
            with open(model_path, 'w') as f:
                json.dump(self._calibration_model.to_dict(), f, indent=2)
        except Exception as e:
            print(f'Failed to save calibration model: {e}')
    
    def start_tracking(self, target_ra: float, target_dec: float):
        with self._lock:
            self._target_ra = target_ra
            self._target_dec = target_dec
            self._is_tracking = True
            self._state = CalibrationState.CALIBRATING
            self.pid.reset()
        
        self._stop_calibration = False
        self._calibration_thread = threading.Thread(target=self._calibration_loop, daemon=True)
        self._calibration_thread.start()
    
    def stop_tracking(self):
        with self._lock:
            self._is_tracking = False
            self._state = CalibrationState.IDLE
            self._stop_calibration = True
        
        if self._calibration_thread:
            self._calibration_thread.join(timeout=2.0)
    
    def _calibration_loop(self):
        while not self._stop_calibration:
            with self._lock:
                if not self._is_tracking:
                    break
            
            time.sleep(0.5)
    
    def update_position_feedback(
        self,
        actual_ra: float,
        actual_dec: float,
        temperature: Optional[float] = None,
        altitude: Optional[float] = None
    ) -> Dict[str, Any]:
        with self._lock:
            if self._target_ra is None or self._target_dec is None:
                return {
                    'correction_ra_arcsec': 0.0,
                    'correction_dec_arcsec': 0.0,
                    'needs_correction': False,
                }
            
            error_ra_arcsec = (actual_ra - self._target_ra) * 15.0 * 3600.0
            error_dec_arcsec = (actual_dec - self._target_dec) * 3600.0
            
            total_error_arcsec = np.sqrt(error_ra_arcsec**2 + error_dec_arcsec**2)
            
            if total_error_arcsec < self._convergence_threshold_arcsec:
                self._state = CalibrationState.CONVERGED
            elif total_error_arcsec > self._drift_threshold_arcsec:
                self._state = CalibrationState.DRIFTING
            else:
                self._state = CalibrationState.CALIBRATING
            
            sample = ErrorSample(
                timestamp=datetime.now(),
                target_ra=self._target_ra,
                target_dec=self._target_dec,
                actual_ra=actual_ra,
                actual_dec=actual_dec,
                error_ra_arcsec=error_ra_arcsec,
                error_dec_arcsec=error_dec_arcsec,
                temperature=temperature,
                altitude=altitude
            )
            self._samples.append(sample)
            
            if self._state in [CalibrationState.CALIBRATING, CalibrationState.DRIFTING]:
                correction_ra, correction_dec = self.pid.calculate_correction(
                    error_ra_arcsec, error_dec_arcsec
                )
                
                sample.correction_ra_arcsec = correction_ra
                sample.correction_dec_arcsec = correction_dec
                
                if len(self._samples) >= 10:
                    self._update_calibration_model()
                
                return {
                    'correction_ra_arcsec': correction_ra,
                    'correction_dec_arcsec': correction_dec,
                    'correction_ra_hours': correction_ra / (15.0 * 3600.0),
                    'correction_dec_deg': correction_dec / 3600.0,
                    'error_ra_arcsec': error_ra_arcsec,
                    'error_dec_arcsec': error_dec_arcsec,
                    'total_error_arcsec': total_error_arcsec,
                    'state': self._state.value,
                    'needs_correction': abs(total_error_arcsec) > self.pid.config.dead_zone_arcsec,
                    'pid_state': self.pid.get_state(),
                }
            
            return {
                'correction_ra_arcsec': 0.0,
                'correction_dec_arcsec': 0.0,
                'error_ra_arcsec': error_ra_arcsec,
                'error_dec_arcsec': error_dec_arcsec,
                'total_error_arcsec': total_error_arcsec,
                'state': self._state.value,
                'needs_correction': False,
            }
    
    def _update_calibration_model(self):
        if len(self._samples) < 20:
            return
        
        recent = list(self._samples)[-50:]
        
        errors_ra = [s.error_ra_arcsec for s in recent]
        errors_dec = [s.error_dec_arcsec for s in recent]
        
        mean_error_ra = np.mean(errors_ra)
        mean_error_dec = np.mean(errors_dec)
        
        self._calibration_model.offset_ra_arcsec = (
            self._calibration_model.offset_ra_arcsec * (1 - self._learning_rate) +
            mean_error_ra * self._learning_rate
        )
        
        self._calibration_model.offset_dec_arcsec = (
            self._calibration_model.offset_dec_arcsec * (1 - self._learning_rate) +
            mean_error_dec * self._learning_rate
        )
        
        temps = [s.temperature for s in recent if s.temperature is not None]
        alts = [s.altitude for s in recent if s.altitude is not None]
        
        if len(temps) >= 10:
            temp_array = np.array(temps)
            error_ra_array = np.array([s.error_ra_arcsec for s in recent if s.temperature is not None])
            error_dec_array = np.array([s.error_dec_arcsec for s in recent if s.temperature is not None])
            
            if np.std(temp_array) > 0.5:
                corr_ra = np.corrcoef(temp_array, error_ra_array)[0, 1]
                corr_dec = np.corrcoef(temp_array, error_dec_array)[0, 1]
                
                if not np.isnan(corr_ra) and abs(corr_ra) > 0.3:
                    slope, _ = np.polyfit(temp_array, error_ra_array, 1)
                    self._calibration_model.temperature_coeff_ra = (
                        self._calibration_model.temperature_coeff_ra * 0.9 + slope * 0.1
                    )
                
                if not np.isnan(corr_dec) and abs(corr_dec) > 0.3:
                    slope, _ = np.polyfit(temp_array, error_dec_array, 1)
                    self._calibration_model.temperature_coeff_dec = (
                        self._calibration_model.temperature_coeff_dec * 0.9 + slope * 0.1
                    )
        
        if len(alts) >= 10:
            alt_array = np.array(alts)
            error_ra_array = np.array([s.error_ra_arcsec for s in recent if s.altitude is not None])
            error_dec_array = np.array([s.error_dec_arcsec for s in recent if s.altitude is not None])
            
            if np.std(alt_array) > 5:
                corr_ra = np.corrcoef(alt_array, error_ra_array)[0, 1]
                corr_dec = np.corrcoef(alt_array, error_dec_array)[0, 1]
                
                if not np.isnan(corr_ra) and abs(corr_ra) > 0.3:
                    slope, _ = np.polyfit(alt_array, error_ra_array, 1)
                    self._calibration_model.altitude_coeff_ra = (
                        self._calibration_model.altitude_coeff_ra * 0.9 + slope * 0.1
                    )
                
                if not np.isnan(corr_dec) and abs(corr_dec) > 0.3:
                    slope, _ = np.polyfit(alt_array, error_dec_array, 1)
                    self._calibration_model.altitude_coeff_dec = (
                        self._calibration_model.altitude_coeff_dec * 0.9 + slope * 0.1
                    )
        
        self._calibration_model.sample_count = len(self._samples)
        self._calibration_model.last_updated = datetime.now()
        self._save_calibration()
    
    def get_predicted_correction(
        self,
        target_ra: float,
        target_dec: float,
        temperature: Optional[float] = None,
        altitude: Optional[float] = None
    ) -> Dict[str, float]:
        model = self._calibration_model
        
        pred_ra = model.offset_ra_arcsec
        pred_dec = model.offset_dec_arcsec
        
        if temperature is not None:
            pred_ra += model.temperature_coeff_ra * temperature
            pred_dec += model.temperature_coeff_dec * temperature
        
        if altitude is not None:
            pred_ra += model.altitude_coeff_ra * altitude
            pred_dec += model.altitude_coeff_dec * altitude
        
        return {
            'predicted_correction_ra_arcsec': pred_ra,
            'predicted_correction_dec_arcsec': pred_dec,
            'corrected_ra': target_ra - (pred_ra / (15.0 * 3600.0)),
            'corrected_dec': target_dec - (pred_dec / 3600.0),
        }
    
    def get_statistics(self) -> Dict[str, Any]:
        with self._lock:
            if not self._samples:
                return {
                    'sample_count': 0,
                    'state': self._state.value,
                }
            
            recent = list(self._samples)[-100:]
            errors_ra = [s.error_ra_arcsec for s in recent]
            errors_dec = [s.error_dec_arcsec for s in recent]
            total_errors = [np.sqrt(e**2 + d**2) for e, d in zip(errors_ra, errors_dec)]
            
            return {
                'sample_count': len(self._samples),
                'state': self._state.value,
                'recent_errors': {
                    'mean_ra_arcsec': float(np.mean(errors_ra)),
                    'mean_dec_arcsec': float(np.mean(errors_dec)),
                    'rms_ra_arcsec': float(np.sqrt(np.mean(np.square(errors_ra)))),
                    'rms_dec_arcsec': float(np.sqrt(np.mean(np.square(errors_dec)))),
                    'max_total_arcsec': float(np.max(total_errors)),
                    'min_total_arcsec': float(np.min(total_errors)),
                },
                'calibration_model': self._calibration_model.to_dict(),
                'is_tracking': self._is_tracking,
                'target': {
                    'ra': self._target_ra,
                    'dec': self._target_dec,
                } if self._target_ra else None,
            }
    
    def reset_calibration(self):
        with self._lock:
            self._samples.clear()
            self._calibration_model = CalibrationModel()
            self.pid.reset()
            self._state = CalibrationState.IDLE
            self._save_calibration()
    
    def set_pid_parameters(self, kp: float = None, ki: float = None, kd: float = None):
        with self._lock:
            if kp is not None:
                self.pid.config.kp = kp
            if ki is not None:
                self.pid.config.ki = ki
            if kd is not None:
                self.pid.config.kd = kd
            
            self.pid.reset()
    
    def get_state(self) -> CalibrationState:
        with self._lock:
            return self._state
