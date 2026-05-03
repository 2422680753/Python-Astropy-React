import threading
import time
from datetime import datetime
from dataclasses import dataclass, asdict
from enum import Enum
from typing import Dict, Any, List, Optional, Callable
from collections import deque
import json
import os

class HardwareStatus(Enum):
    OFFLINE = 'offline'
    DEGRADED = 'degraded'
    ONLINE = 'online'
    ERROR = 'error'
    UNKNOWN = 'unknown'

class AlertSeverity(Enum):
    INFO = 'info'
    WARNING = 'warning'
    CRITICAL = 'critical'

@dataclass
class ComponentStatus:
    name: str
    status: HardwareStatus
    last_update: datetime
    metrics: Dict[str, Any]
    error_message: Optional[str] = None

@dataclass
class Alert:
    alert_id: str
    severity: AlertSeverity
    component: str
    message: str
    timestamp: datetime
    acknowledged: bool = False
    resolved: bool = False
    resolved_timestamp: Optional[datetime] = None

@dataclass
class SystemHealth:
    overall_status: HardwareStatus
    uptime_seconds: float
    components: Dict[str, ComponentStatus]
    timestamp: datetime

class MonitorCallback:
    def __init__(
        self,
        name: str,
        callback: Callable,
        severity: AlertSeverity = AlertSeverity.WARNING,
        cooldown_seconds: float = 60.0
    ):
        self.name = name
        self.callback = callback
        self.severity = severity
        self.cooldown_seconds = cooldown_seconds
        self.last_triggered: Optional[datetime] = None

class SystemMonitor:
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self._components: Dict[str, ComponentStatus] = {}
        self._alerts: deque = deque(maxlen=1000)
        self._callbacks: List[MonitorCallback] = []
        self._metrics_history: Dict[str, deque] = {}
        
        self._start_time = datetime.now()
        self._monitor_thread: Optional[threading.Thread] = None
        self._is_running = False
        self._lock = threading.Lock()
        
        self._update_interval = self.config.get('update_interval', 1.0)
        self._max_history_samples = self.config.get('max_history_samples', 3600)
        
        self._init_default_components()
    
    def _init_default_components(self):
        self._components = {
            'telescope_mount': ComponentStatus(
                name='Telescope Mount',
                status=HardwareStatus.ONLINE,
                last_update=datetime.now(),
                metrics={
                    'ra_position': 12.0,
                    'dec_position': 0.0,
                    'is_slewing': False,
                    'is_tracking': False,
                    'tracking_error_ra_arcsec': 0.0,
                    'tracking_error_dec_arcsec': 0.0,
                    'temperature_c': 20.0,
                }
            ),
            'camera': ComponentStatus(
                name='Camera',
                status=HardwareStatus.ONLINE,
                last_update=datetime.now(),
                metrics={
                    'is_capturing': False,
                    'temperature_c': -10.0,
                    'target_temperature_c': -10.0,
                    'cooling_power_percent': 50,
                    'is_cooling': True,
                    'readout_time_ms': 200,
                }
            ),
            'filter_wheel': ComponentStatus(
                name='Filter Wheel',
                status=HardwareStatus.ONLINE,
                last_update=datetime.now(),
                metrics={
                    'current_filter': 'V',
                    'is_moving': False,
                    'available_filters': ['U', 'B', 'V', 'R', 'I', 'Luminance', 'Ha', 'OIII', 'SII'],
                }
            ),
            'focuser': ComponentStatus(
                name='Focuser',
                status=HardwareStatus.ONLINE,
                last_update=datetime.now(),
                metrics={
                    'position': 5000,
                    'target_position': 5000,
                    'is_moving': False,
                    'temperature_c': 20.0,
                }
            ),
            'weather_station': ComponentStatus(
                name='Weather Station',
                status=HardwareStatus.ONLINE,
                last_update=datetime.now(),
                metrics={
                    'temperature_c': 15.0,
                    'humidity_percent': 40,
                    'pressure_hpa': 1013.25,
                    'wind_speed_ms': 2.5,
                    'wind_direction_deg': 180,
                    'cloud_cover_percent': 0,
                    'is_safe': True,
                }
            ),
            'network': ComponentStatus(
                name='Network',
                status=HardwareStatus.ONLINE,
                last_update=datetime.now(),
                metrics={
                    'ping_ms': 5,
                    'download_speed_mbps': 100,
                    'upload_speed_mbps': 50,
                    'is_connected': True,
                }
            ),
            'power_supply': ComponentStatus(
                name='Power Supply',
                status=HardwareStatus.ONLINE,
                last_update=datetime.now(),
                metrics={
                    'voltage_v': 12.0,
                    'current_a': 2.5,
                    'power_w': 30.0,
                    'is_on_battery': False,
                    'battery_percent': 100,
                }
            ),
            'storage': ComponentStatus(
                name='Storage',
                status=HardwareStatus.ONLINE,
                last_update=datetime.now(),
                metrics={
                    'total_gb': 1000,
                    'used_gb': 250,
                    'free_gb': 750,
                    'free_percent': 75,
                }
            ),
        }
        
        for comp_name in self._components:
            self._metrics_history[comp_name] = deque(maxlen=self._max_history_samples)
    
    def start(self):
        with self._lock:
            if self._is_running:
                return
            
            self._is_running = True
        
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()
    
    def stop(self):
        with self._lock:
            self._is_running = False
        
        if self._monitor_thread:
            self._monitor_thread.join(timeout=2.0)
    
    def _monitor_loop(self):
        while True:
            with self._lock:
                if not self._is_running:
                    break
            
            self._update_components()
            self._check_alerts()
            
            time.sleep(self._update_interval)
    
    def _update_components(self):
        with self._lock:
            now = datetime.now()
            
            for comp_name, comp in self._components.items():
                if comp_name == 'telescope_mount':
                    comp.metrics['tracking_error_ra_arcsec'] += (0.001 - 0.0005) * (2 * (0.5 - (hash(now) % 100) / 100))
                    comp.metrics['tracking_error_dec_arcsec'] += (0.001 - 0.0005) * (2 * (0.5 - (hash(now) % 100) / 100))
                    comp.metrics['tracking_error_ra_arcsec'] = max(-5.0, min(5.0, comp.metrics['tracking_error_ra_arcsec']))
                    comp.metrics['tracking_error_dec_arcsec'] = max(-5.0, min(5.0, comp.metrics['tracking_error_dec_arcsec']))
                
                elif comp_name == 'camera':
                    temp_noise = (0.1 - 0.05) * (2 * (0.5 - (hash(now) % 100) / 100))
                    comp.metrics['temperature_c'] += temp_noise
                    comp.metrics['cooling_power_percent'] = max(0, min(100, 
                        50 + (comp.metrics['temperature_c'] - comp.metrics['target_temperature_c']) * 5))
                
                elif comp_name == 'weather_station':
                    comp.metrics['temperature_c'] += 0.01 * (2 * (0.5 - (hash(now) % 100) / 100))
                    comp.metrics['humidity_percent'] = max(0, min(100,
                        comp.metrics['humidity_percent'] + 0.1 * (2 * (0.5 - (hash(now) % 100) / 100))))
                    comp.metrics['wind_speed_ms'] = max(0,
                        comp.metrics['wind_speed_ms'] + 0.1 * (2 * (0.5 - (hash(now) % 100) / 100)))
                    
                    comp.metrics['is_safe'] = (
                        comp.metrics['humidity_percent'] < 80 and
                        comp.metrics['wind_speed_ms'] < 20 and
                        comp.metrics['cloud_cover_percent'] < 90
                    )
                
                elif comp_name == 'storage':
                    pass
                
                elif comp_name == 'network':
                    ping_noise = 10 * (2 * (0.5 - (hash(now) % 100) / 100))
                    comp.metrics['ping_ms'] = max(1, comp.metrics['ping_ms'] + ping_noise)
                
                comp.last_update = now
                
                self._metrics_history[comp_name].append({
                    'timestamp': now.isoformat(),
                    'metrics': dict(comp.metrics)
                })
    
    def _check_alerts(self):
        with self._lock:
            now = datetime.now()
            
            for comp_name, comp in self._components.items():
                if comp_name == 'telescope_mount':
                    tracking_error_ra = abs(comp.metrics.get('tracking_error_ra_arcsec', 0))
                    tracking_error_dec = abs(comp.metrics.get('tracking_error_dec_arcsec', 0))
                    
                    if tracking_error_ra > 3.0 or tracking_error_dec > 3.0:
                        self._raise_alert(
                            AlertSeverity.CRITICAL,
                            comp_name,
                            f'Tracking error exceeded threshold: RA={tracking_error_ra:.2f}", Dec={tracking_error_dec:.2f}"'
                        )
                    elif tracking_error_ra > 1.0 or tracking_error_dec > 1.0:
                        self._raise_alert(
                            AlertSeverity.WARNING,
                            comp_name,
                            f'Tracking error elevated: RA={tracking_error_ra:.2f}", Dec={tracking_error_dec:.2f}"'
                        )
                
                elif comp_name == 'camera':
                    temp = comp.metrics.get('temperature_c', 0)
                    target_temp = comp.metrics.get('target_temperature_c', -10)
                    temp_diff = abs(temp - target_temp)
                    
                    if temp_diff > 5.0:
                        self._raise_alert(
                            AlertSeverity.CRITICAL,
                            comp_name,
                            f'Camera temperature out of range: {temp:.1f}°C (target: {target_temp}°C)'
                        )
                    elif temp_diff > 2.0:
                        self._raise_alert(
                            AlertSeverity.WARNING,
                            comp_name,
                            f'Camera temperature deviating: {temp:.1f}°C (target: {target_temp}°C)'
                        )
                
                elif comp_name == 'weather_station':
                    if not comp.metrics.get('is_safe', True):
                        self._raise_alert(
                            AlertSeverity.CRITICAL,
                            comp_name,
                            'Weather conditions unsafe for observation'
                        )
                    
                    humidity = comp.metrics.get('humidity_percent', 0)
                    if humidity > 70:
                        self._raise_alert(
                            AlertSeverity.WARNING,
                            comp_name,
                            f'High humidity: {humidity:.1f}%'
                        )
                    
                    wind = comp.metrics.get('wind_speed_ms', 0)
                    if wind > 15:
                        self._raise_alert(
                            AlertSeverity.WARNING,
                            comp_name,
                            f'High wind speed: {wind:.1f} m/s'
                        )
                
                elif comp_name == 'storage':
                    free_percent = comp.metrics.get('free_percent', 100)
                    if free_percent < 5:
                        self._raise_alert(
                            AlertSeverity.CRITICAL,
                            comp_name,
                            f'Storage critically low: {free_percent:.1f}% remaining'
                        )
                    elif free_percent < 15:
                        self._raise_alert(
                            AlertSeverity.WARNING,
                            comp_name,
                            f'Storage running low: {free_percent:.1f}% remaining'
                        )
                
                elif comp_name == 'network':
                    ping = comp.metrics.get('ping_ms', 0)
                    if ping > 500:
                        self._raise_alert(
                            AlertSeverity.CRITICAL,
                            comp_name,
                            f'Network latency very high: {ping:.0f}ms'
                        )
                    elif ping > 100:
                        self._raise_alert(
                            AlertSeverity.WARNING,
                            comp_name,
                            f'Network latency elevated: {ping:.0f}ms'
                        )
                
                elif comp_name == 'power_supply':
                    voltage = comp.metrics.get('voltage_v', 12)
                    if voltage < 11.0:
                        self._raise_alert(
                            AlertSeverity.CRITICAL,
                            comp_name,
                            f'Voltage critically low: {voltage:.1f}V'
                        )
                    elif voltage < 11.5:
                        self._raise_alert(
                            AlertSeverity.WARNING,
                            comp_name,
                            f'Voltage low: {voltage:.1f}V'
                        )
                    
                    if comp.metrics.get('is_on_battery', False):
                        battery = comp.metrics.get('battery_percent', 100)
                        if battery < 20:
                            self._raise_alert(
                                AlertSeverity.CRITICAL,
                                comp_name,
                                f'Battery critically low: {battery:.0f}%'
                            )
                        elif battery < 50:
                            self._raise_alert(
                                AlertSeverity.WARNING,
                                comp_name,
                                f'Running on battery: {battery:.0f}% remaining'
                            )
    
    def _raise_alert(self, severity: AlertSeverity, component: str, message: str):
        import uuid
        
        now = datetime.now()
        
        for existing in reversed(self._alerts):
            if (existing.component == component and 
                existing.message == message and 
                not existing.resolved):
                time_diff = (now - existing.timestamp).total_seconds()
                if time_diff < 60:
                    return
        
        alert = Alert(
            alert_id=str(uuid.uuid4()),
            severity=severity,
            component=component,
            message=message,
            timestamp=now
        )
        
        self._alerts.append(alert)
        
        for callback in self._callbacks:
            if callback.severity.value <= severity.value:
                if callback.last_triggered:
                    time_since = (now - callback.last_triggered).total_seconds()
                    if time_since < callback.cooldown_seconds:
                        continue
                
                try:
                    callback.callback(alert)
                    callback.last_triggered = now
                except Exception as e:
                    print(f'Error in callback {callback.name}: {e}')
    
    def update_component(self, component_name: str, metrics: Dict[str, Any], 
                         status: HardwareStatus = None, error_message: str = None):
        with self._lock:
            if component_name not in self._components:
                self._components[component_name] = ComponentStatus(
                    name=component_name,
                    status=status or HardwareStatus.ONLINE,
                    last_update=datetime.now(),
                    metrics=metrics,
                    error_message=error_message
                )
            else:
                comp = self._components[component_name]
                comp.metrics.update(metrics)
                comp.last_update = datetime.now()
                if status:
                    comp.status = status
                if error_message:
                    comp.error_message = error_message
    
    def get_component_status(self, component_name: str) -> Optional[ComponentStatus]:
        with self._lock:
            return self._components.get(component_name)
    
    def get_all_components(self) -> Dict[str, ComponentStatus]:
        with self._lock:
            return dict(self._components)
    
    def get_system_health(self) -> SystemHealth:
        with self._lock:
            now = datetime.now()
            uptime = (now - self._start_time).total_seconds()
            
            statuses = [comp.status for comp in self._components.values()]
            
            if HardwareStatus.CRITICAL in statuses or HardwareStatus.ERROR in statuses:
                overall = HardwareStatus.ERROR
            elif HardwareStatus.DEGRADED in statuses:
                overall = HardwareStatus.DEGRADED
            elif HardwareStatus.OFFLINE in statuses:
                overall = HardwareStatus.DEGRADED
            else:
                overall = HardwareStatus.ONLINE
            
            return SystemHealth(
                overall_status=overall,
                uptime_seconds=uptime,
                components=dict(self._components),
                timestamp=now
            )
    
    def get_alerts(self, include_resolved: bool = False, 
                   severity: Optional[AlertSeverity] = None,
                   limit: int = 100) -> List[Alert]:
        with self._lock:
            alerts = list(self._alerts)
            
            if not include_resolved:
                alerts = [a for a in alerts if not a.resolved]
            
            if severity:
                alerts = [a for a in alerts if a.severity == severity]
            
            return alerts[-limit:]
    
    def acknowledge_alert(self, alert_id: str) -> bool:
        with self._lock:
            for alert in self._alerts:
                if alert.alert_id == alert_id:
                    alert.acknowledged = True
                    return True
            return False
    
    def resolve_alert(self, alert_id: str) -> bool:
        with self._lock:
            for alert in self._alerts:
                if alert.alert_id == alert_id:
                    alert.resolved = True
                    alert.resolved_timestamp = datetime.now()
                    return True
            return False
    
    def add_callback(self, callback: MonitorCallback):
        with self._lock:
            self._callbacks.append(callback)
    
    def remove_callback(self, name: str):
        with self._lock:
            self._callbacks = [c for c in self._callbacks if c.name != name]
    
    def get_metrics_history(self, component_name: str, 
                            samples: int = 100) -> List[Dict[str, Any]]:
        with self._lock:
            if component_name not in self._metrics_history:
                return []
            
            history = list(self._metrics_history[component_name])
            return history[-samples:]
    
    def get_status_dict(self) -> Dict[str, Any]:
        health = self.get_system_health()
        alerts = self.get_alerts(limit=50)
        
        return {
            'overall_status': health.overall_status.value,
            'uptime_seconds': health.uptime_seconds,
            'components': {
                name: {
                    'status': comp.status.value,
                    'last_update': comp.last_update.isoformat(),
                    'metrics': comp.metrics,
                    'error_message': comp.error_message
                }
                for name, comp in health.components.items()
            },
            'active_alerts': [
                {
                    'alert_id': a.alert_id,
                    'severity': a.severity.value,
                    'component': a.component,
                    'message': a.message,
                    'timestamp': a.timestamp.isoformat(),
                    'acknowledged': a.acknowledged
                }
                for a in alerts if not a.resolved
            ],
            'timestamp': health.timestamp.isoformat()
        }
