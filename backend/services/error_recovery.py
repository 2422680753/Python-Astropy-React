import threading
import time
from datetime import datetime
from dataclasses import dataclass, asdict
from enum import Enum
from typing import Dict, Any, List, Optional, Callable, TypeVar, Generic
from collections import deque
import functools
import traceback

T = TypeVar('T')

class RecoveryAction(Enum):
    RETRY = 'retry'
    RESET = 'reset'
    RECONNECT = 'reconnect'
    ABORT = 'abort'
    NOTIFY = 'notify'

class ErrorCategory(Enum):
    TRANSIENT = 'transient'
    CONFIGURATION = 'configuration'
    HARDWARE = 'hardware'
    SOFTWARE = 'software'
    NETWORK = 'network'
    POWER = 'power'
    UNKNOWN = 'unknown'

@dataclass
class ErrorInfo:
    error_id: str
    category: ErrorCategory
    message: str
    component: str
    timestamp: datetime
    stack_trace: Optional[str] = None
    recovery_attempted: int = 0
    max_recovery_attempts: int = 3
    resolved: bool = False
    resolved_action: Optional[RecoveryAction] = None

@dataclass
class RecoveryResult:
    success: bool
    action_taken: RecoveryAction
    message: str
    new_state: Optional[Dict[str, Any]] = None

class CircuitBreakerState(Enum):
    CLOSED = 'closed'
    OPEN = 'open'
    HALF_OPEN = 'half_open'

@dataclass
class CircuitBreakerConfig:
    failure_threshold: int = 5
    recovery_timeout_seconds: float = 30.0
    expected_exception_types: tuple = (Exception,)

class CircuitBreaker:
    def __init__(self, name: str, config: CircuitBreakerConfig = None):
        self.name = name
        self.config = config or CircuitBreakerConfig()
        self._state = CircuitBreakerState.CLOSED
        self._failure_count = 0
        self._last_failure_time: Optional[datetime] = None
        self._lock = threading.Lock()
    
    def call(self, func: Callable[..., T], *args, **kwargs) -> T:
        with self._lock:
            if self._state == CircuitBreakerState.OPEN:
                if self._last_failure_time:
                    elapsed = (datetime.now() - self._last_failure_time).total_seconds()
                    if elapsed >= self.config.recovery_timeout_seconds:
                        self._state = CircuitBreakerState.HALF_OPEN
                    else:
                        raise CircuitBreakerOpenException(
                            f'Circuit breaker {self.name} is open. '
                            f'Wait {self.config.recovery_timeout_seconds - elapsed:.1f}s more.'
                        )
                else:
                    raise CircuitBreakerOpenException(f'Circuit breaker {self.name} is open')
        
        try:
            result = func(*args, **kwargs)
            
            with self._lock:
                if self._state == CircuitBreakerState.HALF_OPEN:
                    self._state = CircuitBreakerState.CLOSED
                    self._failure_count = 0
                elif self._state == CircuitBreakerState.CLOSED:
                    self._failure_count = 0
            
            return result
            
        except self.config.expected_exception_types as e:
            with self._lock:
                self._failure_count += 1
                self._last_failure_time = datetime.now()
                
                if self._state == CircuitBreakerState.HALF_OPEN:
                    self._state = CircuitBreakerState.OPEN
                elif self._failure_count >= self.config.failure_threshold:
                    self._state = CircuitBreakerState.OPEN
            
            raise
    
    def get_state(self) -> CircuitBreakerState:
        with self._lock:
            return self._state
    
    def reset(self):
        with self._lock:
            self._state = CircuitBreakerState.CLOSED
            self._failure_count = 0
            self._last_failure_time = None

class CircuitBreakerOpenException(Exception):
    pass

class RetryConfig:
    def __init__(
        self,
        max_attempts: int = 3,
        initial_delay_seconds: float = 1.0,
        backoff_multiplier: float = 2.0,
        max_delay_seconds: float = 30.0,
        retry_exceptions: tuple = (Exception,),
        jitter: bool = True
    ):
        self.max_attempts = max_attempts
        self.initial_delay_seconds = initial_delay_seconds
        self.backoff_multiplier = backoff_multiplier
        self.max_delay_seconds = max_delay_seconds
        self.retry_exceptions = retry_exceptions
        self.jitter = jitter

def with_retry(config: RetryConfig = None):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            cfg = config or RetryConfig()
            last_exception = None
            
            for attempt in range(cfg.max_attempts):
                try:
                    return func(*args, **kwargs)
                except cfg.retry_exceptions as e:
                    last_exception = e
                    
                    if attempt == cfg.max_attempts - 1:
                        break
                    
                    delay = cfg.initial_delay_seconds * (cfg.backoff_multiplier ** attempt)
                    delay = min(delay, cfg.max_delay_seconds)
                    
                    if cfg.jitter:
                        import random
                        delay *= 0.5 + random.random()
                    
                    time.sleep(delay)
            
            raise last_exception
        
        return wrapper
    return decorator

class ErrorRecoveryManager:
    def __init__(self):
        self._error_history: deque = deque(maxlen=1000)
        self._recovery_handlers: Dict[str, Callable[[ErrorInfo], RecoveryResult]] = {}
        self._circuit_breakers: Dict[str, CircuitBreaker] = {}
        self._lock = threading.Lock()
        
        self._register_default_handlers()
    
    def _register_default_handlers(self):
        self._recovery_handlers['network_timeout'] = self._handle_network_timeout
        self._recovery_handlers['connection_lost'] = self._handle_connection_lost
        self._recovery_handlers['hardware_error'] = self._handle_hardware_error
        self._recovery_handlers['tracking_error'] = self._handle_tracking_error
        self._recovery_handlers['camera_readout_error'] = self._handle_camera_readout
    
    def _handle_network_timeout(self, error: ErrorInfo) -> RecoveryResult:
        if error.recovery_attempted < 2:
            return RecoveryResult(
                success=False,
                action_taken=RecoveryAction.RETRY,
                message='Retrying network operation...'
            )
        return RecoveryResult(
            success=False,
            action_taken=RecoveryAction.RECONNECT,
            message='Attempting to reconnect...'
        )
    
    def _handle_connection_lost(self, error: ErrorInfo) -> RecoveryResult:
        if error.recovery_attempted < 3:
            return RecoveryResult(
                success=False,
                action_taken=RecoveryAction.RECONNECT,
                message='Reconnecting to device...'
            )
        return RecoveryResult(
            success=False,
            action_taken=RecoveryAction.NOTIFY,
            message='Could not reconnect. Manual intervention required.'
        )
    
    def _handle_hardware_error(self, error: ErrorInfo) -> RecoveryResult:
        return RecoveryResult(
            success=False,
            action_taken=RecoveryAction.RESET,
            message='Attempting hardware reset...'
        )
    
    def _handle_tracking_error(self, error: ErrorInfo) -> RecoveryResult:
        if error.recovery_attempted < 3:
            return RecoveryResult(
                success=False,
                action_taken=RecoveryAction.RETRY,
                message='Re-acquiring target...'
            )
        return RecoveryResult(
            success=False,
            action_taken=RecoveryAction.ABORT,
            message='Tracking lost. Aborting observation sequence.'
        )
    
    def _handle_camera_readout(self, error: ErrorInfo) -> RecoveryResult:
        if error.recovery_attempted < 2:
            return RecoveryResult(
                success=False,
                action_taken=RecoveryAction.RETRY,
                message='Retrying image readout...'
            )
        return RecoveryResult(
            success=False,
            action_taken=RecoveryAction.ABORT,
            message='Camera readout failed multiple times.'
        )
    
    def register_circuit_breaker(self, name: str, config: CircuitBreakerConfig = None):
        with self._lock:
            if name not in self._circuit_breakers:
                self._circuit_breakers[name] = CircuitBreaker(name, config)
    
    def get_circuit_breaker(self, name: str) -> Optional[CircuitBreaker]:
        with self._lock:
            return self._circuit_breakers.get(name)
    
    def call_with_circuit_breaker(self, name: str, func: Callable[..., T], *args, **kwargs) -> T:
        cb = self.get_circuit_breaker(name)
        if cb is None:
            cb = CircuitBreaker(name)
            with self._lock:
                self._circuit_breakers[name] = cb
        
        return cb.call(func, *args, **kwargs)
    
    def record_error(
        self,
        message: str,
        component: str,
        category: ErrorCategory = ErrorCategory.UNKNOWN,
        exception: Optional[Exception] = None,
        stack_trace: Optional[str] = None
    ) -> ErrorInfo:
        import uuid
        
        error = ErrorInfo(
            error_id=str(uuid.uuid4()),
            category=category,
            message=message,
            component=component,
            timestamp=datetime.now(),
            stack_trace=stack_trace or traceback.format_exc() if exception else None
        )
        
        with self._lock:
            self._error_history.append(error)
        
        return error
    
    def attempt_recovery(self, error: ErrorInfo) -> RecoveryResult:
        category_handlers = {
            ErrorCategory.TRANSIENT: self._handle_transient_error,
            ErrorCategory.NETWORK: self._handle_network_timeout,
            ErrorCategory.HARDWARE: self._handle_hardware_error,
        }
        
        handler = category_handlers.get(error.category)
        if handler:
            try:
                error.recovery_attempted += 1
                result = handler(error)
                
                if result.success:
                    error.resolved = True
                    error.resolved_action = result.action_taken
                
                return result
            except Exception as e:
                return RecoveryResult(
                    success=False,
                    action_taken=RecoveryAction.NOTIFY,
                    message=f'Recovery attempt failed: {e}'
                )
        
        return RecoveryResult(
            success=False,
            action_taken=RecoveryAction.NOTIFY,
            message='No recovery handler available for this error type'
        )
    
    def _handle_transient_error(self, error: ErrorInfo) -> RecoveryResult:
        if error.recovery_attempted < 3:
            return RecoveryResult(
                success=False,
                action_taken=RecoveryAction.RETRY,
                message='Retrying operation...'
            )
        return RecoveryResult(
            success=False,
            action_taken=RecoveryAction.NOTIFY,
            message='Transient error persisted after multiple retries'
        )
    
    def get_error_statistics(self) -> Dict[str, Any]:
        with self._lock:
            if not self._error_history:
                return {'total_errors': 0}
            
            category_counts = {}
            component_counts = {}
            resolved_count = 0
            
            for error in self._error_history:
                cat = error.category.value
                category_counts[cat] = category_counts.get(cat, 0) + 1
                
                comp = error.component
                component_counts[comp] = component_counts.get(comp, 0) + 1
                
                if error.resolved:
                    resolved_count += 1
            
            cb_states = {
                name: cb.get_state().value
                for name, cb in self._circuit_breakers.items()
            }
            
            return {
                'total_errors': len(self._error_history),
                'resolved_errors': resolved_count,
                'by_category': category_counts,
                'by_component': component_counts,
                'circuit_breakers': cb_states,
            }
    
    def get_recent_errors(self, limit: int = 50) -> List[ErrorInfo]:
        with self._lock:
            return list(self._error_history)[-limit:]
    
    def categorize_error(self, exception: Exception, component: str) -> ErrorCategory:
        error_str = str(exception).lower()
        type_str = type(exception).__name__.lower()
        
        network_keywords = ['timeout', 'connection', 'network', 'socket', 'disconnect']
        if any(kw in error_str or kw in type_str for kw in network_keywords):
            return ErrorCategory.NETWORK
        
        hardware_keywords = ['hardware', 'device', 'motor', 'camera', 'filter']
        if any(kw in error_str or kw in type_str for kw in hardware_keywords):
            return ErrorCategory.HARDWARE
        
        config_keywords = ['config', 'parameter', 'invalid', 'value']
        if any(kw in error_str or kw in type_str for kw in config_keywords):
            return ErrorCategory.CONFIGURATION
        
        software_keywords = ['exception', 'error', 'runtime', 'index', 'key', 'attribute']
        if any(kw in error_str or kw in type_str for kw in software_keywords):
            return ErrorCategory.SOFTWARE
        
        power_keywords = ['power', 'battery', 'voltage', 'current']
        if any(kw in error_str or kw in type_str for kw in power_keywords):
            return ErrorCategory.POWER
        
        transient_keywords = ['temporary', 'busy', 'unavailable', 'try again']
        if any(kw in error_str for kw in transient_keywords):
            return ErrorCategory.TRANSIENT
        
        return ErrorCategory.UNKNOWN

class SafeOperationWrapper:
    def __init__(
        self,
        component_name: str,
        recovery_manager: ErrorRecoveryManager,
        fallback_value: Any = None
    ):
        self.component_name = component_name
        self.recovery_manager = recovery_manager
        self.fallback_value = fallback_value
        self._last_exception: Optional[Exception] = None
    
    def execute(self, operation: Callable[..., T], *args, 
                operation_name: str = 'unknown', **kwargs) -> Optional[T]:
        try:
            return operation(*args, **kwargs)
        except Exception as e:
            self._last_exception = e
            
            category = self.recovery_manager.categorize_error(e, self.component_name)
            
            error = self.recovery_manager.record_error(
                message=f'Operation {operation_name} failed: {e}',
                component=self.component_name,
                category=category,
                exception=e
            )
            
            if category == ErrorCategory.TRANSIENT:
                recovery = self.recovery_manager.attempt_recovery(error)
                
                if recovery.action_taken == RecoveryAction.RETRY:
                    try:
                        return operation(*args, **kwargs)
                    except Exception:
                        pass
            
            return self.fallback_value
    
    def get_last_exception(self) -> Optional[Exception]:
        return self._last_exception

def safe_operation(
    component_name: str,
    recovery_manager: ErrorRecoveryManager,
    fallback_value: Any = None
):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            wrapper_obj = SafeOperationWrapper(
                component_name,
                recovery_manager,
                fallback_value
            )
            return wrapper_obj.execute(func, *args, operation_name=func.__name__, **kwargs)
        return wrapper
    return decorator
