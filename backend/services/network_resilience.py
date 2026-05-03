import threading
import time
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Any, List, Optional, Callable
from collections import deque
import json
import os
import platform
import subprocess

class NetworkState(Enum):
    CONNECTED = 'connected'
    DISCONNECTED = 'disconnected'
    DEGRADED = 'degraded'
    UNKNOWN = 'unknown'

class OperationState(Enum):
    IDLE = 'idle'
    RUNNING = 'running'
    PAUSED_NETWORK = 'paused_network'
    PAUSED_MANUAL = 'paused_manual'
    RECOVERING = 'recovering'
    COMPLETED = 'completed'
    ABORTED = 'aborted'

@dataclass
class NetworkStatus:
    state: NetworkState
    ping_ms: Optional[float] = None
    last_check: Optional[datetime] = None
    consecutive_failures: int = 0
    total_failures: int = 0
    total_recoveries: int = 0

@dataclass
class OperationCheckpoint:
    checkpoint_id: str
    operation_type: str
    state: Dict[str, Any]
    created_at: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)

class NetworkMonitor:
    def __init__(
        self,
        check_interval: float = 2.0,
        ping_host: str = '8.8.8.8',
        ping_timeout: float = 1.0,
        failure_threshold: int = 3,
        recovery_threshold: int = 2,
        state_dir: str = 'network_state'
    ):
        self.check_interval = check_interval
        self.ping_host = ping_host
        self.ping_timeout = ping_timeout
        self.failure_threshold = failure_threshold
        self.recovery_threshold = recovery_threshold
        self.state_dir = state_dir
        
        self._status = NetworkStatus(state=NetworkState.UNKNOWN)
        self._consecutive_successes = 0
        self._history: deque = deque(maxlen=1000)
        
        self._lock = threading.Lock()
        self._monitor_thread: Optional[threading.Thread] = None
        self._stop_monitor = False
        
        self._on_disconnect_callbacks: List[Callable] = []
        self._on_reconnect_callbacks: List[Callable] = []
        self._on_state_change_callbacks: List[Callable] = []
        
        os.makedirs(state_dir, exist_ok=True)
    
    def add_on_disconnect_callback(self, callback: Callable):
        with self._lock:
            self._on_disconnect_callbacks.append(callback)
    
    def add_on_reconnect_callback(self, callback: Callable):
        with self._lock:
            self._on_reconnect_callbacks.append(callback)
    
    def add_on_state_change_callback(self, callback: Callable):
        with self._lock:
            self._on_state_change_callbacks.append(callback)
    
    def _ping(self) -> Optional[float]:
        try:
            param = '-n' if platform.system().lower() == 'windows' else '-c'
            timeout_flag = '-w' if platform.system().lower() == 'windows' else '-W'
            timeout_ms = str(int(self.ping_timeout * 1000))
            
            cmd = [
                'ping',
                param, '1',
                timeout_flag, timeout_ms,
                self.ping_host
            ]
            
            start_time = time.time()
            result = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=self.ping_timeout + 0.5
            )
            elapsed = time.time() - start_time
            
            if result.returncode == 0:
                return elapsed * 1000
            else:
                return None
                
        except subprocess.TimeoutExpired:
            return None
        except Exception:
            return None
    
    def _check_network(self) -> bool:
        ping_time = self._ping()
        check_time = datetime.now()
        
        with self._lock:
            old_state = self._status.state
            self._status.last_check = check_time
            
            if ping_time is not None:
                self._status.ping_ms = ping_time
                self._consecutive_successes += 1
                self._status.consecutive_failures = 0
                
                if self._consecutive_successes >= self.recovery_threshold:
                    if old_state in [NetworkState.DISCONNECTED, NetworkState.DEGRADED]:
                        self._status.state = NetworkState.CONNECTED
                        self._status.total_recoveries += 1
                        self._notify_reconnect()
                
                if ping_time > 500:
                    if self._status.state == NetworkState.CONNECTED:
                        self._status.state = NetworkState.DEGRADED
                else:
                    if self._status.state == NetworkState.DEGRADED:
                        self._status.state = NetworkState.CONNECTED
                        
            else:
                self._status.consecutive_failures += 1
                self._consecutive_successes = 0
                
                if self._status.consecutive_failures >= self.failure_threshold:
                    if old_state != NetworkState.DISCONNECTED:
                        self._status.state = NetworkState.DISCONNECTED
                        self._status.total_failures += 1
                        self._notify_disconnect()
            
            self._history.append({
                'timestamp': check_time.isoformat(),
                'state': self._status.state.value,
                'ping_ms': ping_time,
            })
            
            if self._status.state != old_state:
                self._notify_state_change(old_state, self._status.state)
            
            return ping_time is not None
    
    def _notify_disconnect(self):
        for callback in self._on_disconnect_callbacks:
            try:
                callback()
            except Exception as e:
                print(f'Error in disconnect callback: {e}')
    
    def _notify_reconnect(self):
        for callback in self._on_reconnect_callbacks:
            try:
                callback()
            except Exception as e:
                print(f'Error in reconnect callback: {e}')
    
    def _notify_state_change(self, old_state: NetworkState, new_state: NetworkState):
        for callback in self._on_state_change_callbacks:
            try:
                callback(old_state, new_state)
            except Exception as e:
                print(f'Error in state change callback: {e}')
    
    def start(self):
        with self._lock:
            if self._monitor_thread and self._monitor_thread.is_alive():
                return
            
            self._stop_monitor = False
        
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()
    
    def stop(self):
        with self._lock:
            self._stop_monitor = True
        
        if self._monitor_thread:
            self._monitor_thread.join(timeout=5.0)
    
    def _monitor_loop(self):
        while True:
            with self._lock:
                if self._stop_monitor:
                    break
            
            try:
                self._check_network()
            except Exception as e:
                print(f'Error in network monitor: {e}')
            
            time.sleep(self.check_interval)
    
    def get_status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                'state': self._status.state.value,
                'ping_ms': self._status.ping_ms,
                'last_check': self._status.last_check.isoformat() if self._status.last_check else None,
                'consecutive_failures': self._status.consecutive_failures,
                'total_failures': self._status.total_failures,
                'total_recoveries': self._status.total_recoveries,
            }
    
    def is_connected(self) -> bool:
        with self._lock:
            return self._status.state == NetworkState.CONNECTED
    
    def wait_for_connection(self, timeout: float = 60.0) -> bool:
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            if self.is_connected():
                return True
            time.sleep(0.5)
        
        return False

class NetworkResilientOperation:
    def __init__(
        self,
        network_monitor: NetworkMonitor,
        operation_id: str,
        operation_type: str,
        state_dir: str = 'operation_state'
    ):
        self.network_monitor = network_monitor
        self.operation_id = operation_id
        self.operation_type = operation_type
        self.state_dir = state_dir
        
        self._state = OperationState.IDLE
        self._operation_state: Dict[str, Any] = {}
        self._checkpoints: List[OperationCheckpoint] = []
        
        self._lock = threading.Lock()
        self._paused_event = threading.Event()
        self._paused_event.set()
        
        self._on_pause_callbacks: List[Callable] = []
        self._on_resume_callbacks: List[Callable] = []
        self._on_complete_callbacks: List[Callable] = []
        
        os.makedirs(state_dir, exist_ok=True)
        
        self._setup_network_callbacks()
    
    def _setup_network_callbacks(self):
        self.network_monitor.add_on_disconnect_callback(self._on_network_disconnect)
        self.network_monitor.add_on_reconnect_callback(self._on_network_reconnect)
    
    def _on_network_disconnect(self):
        with self._lock:
            if self._state == OperationState.RUNNING:
                print(f'Network disconnected, pausing operation: {self.operation_id}')
                self._state = OperationState.PAUSED_NETWORK
                self._save_checkpoint('network_disconnect')
                self._paused_event.clear()
                
                for callback in self._on_pause_callbacks:
                    try:
                        callback('network')
                    except Exception as e:
                        print(f'Error in pause callback: {e}')
    
    def _on_network_reconnect(self):
        with self._lock:
            if self._state == OperationState.PAUSED_NETWORK:
                print(f'Network reconnected, resuming operation: {self.operation_id}')
                self._state = OperationState.RECOVERING
                
                for callback in self._on_resume_callbacks:
                    try:
                        callback('network')
                    except Exception as e:
                        print(f'Error in resume callback: {e}')
                
                self._state = OperationState.RUNNING
                self._paused_event.set()
    
    def add_on_pause_callback(self, callback: Callable):
        with self._lock:
            self._on_pause_callbacks.append(callback)
    
    def add_on_resume_callback(self, callback: Callable):
        with self._lock:
            self._on_resume_callbacks.append(callback)
    
    def add_on_complete_callback(self, callback: Callable):
        with self._lock:
            self._on_complete_callbacks.append(callback)
    
    def _save_checkpoint(self, reason: str = 'manual'):
        import uuid
        
        checkpoint = OperationCheckpoint(
            checkpoint_id=str(uuid.uuid4()),
            operation_type=self.operation_type,
            state=dict(self._operation_state),
            created_at=datetime.now(),
            metadata={
                'reason': reason,
                'operation_id': self.operation_id,
            }
        )
        
        self._checkpoints.append(checkpoint)
        
        checkpoint_path = os.path.join(
            self.state_dir,
            f'{self.operation_id}_{checkpoint.checkpoint_id}.json'
        )
        
        try:
            with open(checkpoint_path, 'w') as f:
                json.dump({
                    'checkpoint_id': checkpoint.checkpoint_id,
                    'operation_type': checkpoint.operation_type,
                    'state': checkpoint.state,
                    'created_at': checkpoint.created_at.isoformat(),
                    'metadata': checkpoint.metadata,
                }, f, indent=2)
        except Exception as e:
            print(f'Failed to save checkpoint: {e}')
    
    def load_latest_checkpoint(self) -> Optional[Dict[str, Any]]:
        pattern = f'{self.operation_id}_*.json'
        import glob
        
        checkpoints = glob.glob(os.path.join(self.state_dir, pattern))
        
        if not checkpoints:
            return None
        
        checkpoints.sort(key=os.path.getmtime, reverse=True)
        latest_path = checkpoints[0]
        
        try:
            with open(latest_path, 'r') as f:
                data = json.load(f)
                return data.get('state')
        except Exception as e:
            print(f'Failed to load checkpoint: {e}')
            return None
    
    def start(self, initial_state: Dict[str, Any] = None):
        with self._lock:
            if initial_state:
                self._operation_state = initial_state
            self._state = OperationState.RUNNING
            self._save_checkpoint('start')
    
    def pause(self, reason: str = 'manual'):
        with self._lock:
            if self._state == OperationState.RUNNING:
                self._state = OperationState.PAUSED_MANUAL
                self._save_checkpoint(reason)
                self._paused_event.clear()
                
                for callback in self._on_pause_callbacks:
                    try:
                        callback(reason)
                    except Exception as e:
                        print(f'Error in pause callback: {e}')
                
                return True
            return False
    
    def resume(self):
        with self._lock:
            if self._state in [OperationState.PAUSED_MANUAL, OperationState.PAUSED_NETWORK]:
                self._state = OperationState.RUNNING
                self._paused_event.set()
                
                for callback in self._on_resume_callbacks:
                    try:
                        callback('manual')
                    except Exception as e:
                        print(f'Error in resume callback: {e}')
                
                return True
            return False
    
    def update_state(self, **kwargs):
        with self._lock:
            self._operation_state.update(kwargs)
    
    def get_state(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._operation_state)
    
    def wait_if_paused(self, timeout: float = None) -> bool:
        return self._paused_event.wait(timeout=timeout)
    
    def is_running(self) -> bool:
        with self._lock:
            return self._state == OperationState.RUNNING
    
    def is_paused(self) -> bool:
        with self._lock:
            return self._state in [OperationState.PAUSED_NETWORK, OperationState.PAUSED_MANUAL]
    
    def complete(self):
        with self._lock:
            self._state = OperationState.COMPLETED
            self._save_checkpoint('completed')
            
            for callback in self._on_complete_callbacks:
                try:
                    callback()
                except Exception as e:
                    print(f'Error in complete callback: {e}')
    
    def get_operation_status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                'operation_id': self.operation_id,
                'operation_type': self.operation_type,
                'state': self._state.value,
                'operation_state': dict(self._operation_state),
                'checkpoint_count': len(self._checkpoints),
                'latest_checkpoint': self._checkpoints[-1].created_at.isoformat() if self._checkpoints else None,
            }

class ResilientExposureManager:
    def __init__(
        self,
        network_monitor: NetworkMonitor,
        state_dir: str = 'exposure_state'
    ):
        self.network_monitor = network_monitor
        self.state_dir = state_dir
        
        self._operations: Dict[str, NetworkResilientOperation] = {}
        self._lock = threading.Lock()
        
        os.makedirs(state_dir, exist_ok=True)
    
    def create_operation(
        self,
        operation_id: str,
        operation_type: str,
        initial_state: Dict[str, Any] = None
    ) -> NetworkResilientOperation:
        with self._lock:
            op = NetworkResilientOperation(
                self.network_monitor,
                operation_id,
                operation_type,
                self.state_dir
            )
            
            if initial_state:
                op.start(initial_state)
            
            self._operations[operation_id] = op
            return op
    
    def get_operation(self, operation_id: str) -> Optional[NetworkResilientOperation]:
        with self._lock:
            return self._operations.get(operation_id)
    
    def pause_all(self, reason: str = 'system'):
        with self._lock:
            for op in self._operations.values():
                op.pause(reason)
    
    def resume_all(self):
        with self._lock:
            for op in self._operations.values():
                op.resume()
    
    def get_all_status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                'network_status': self.network_monitor.get_status(),
                'operations': {
                    op_id: op.get_operation_status()
                    for op_id, op in self._operations.items()
                },
            }
