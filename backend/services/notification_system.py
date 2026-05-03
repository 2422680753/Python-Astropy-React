import threading
import time
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Any, List, Optional, Callable, TypeVar, Tuple
from collections import deque
import functools
import json
import os
import traceback
import sys

T = TypeVar('T')

class NotificationType(Enum):
    INFO = 'info'
    SUCCESS = 'success'
    WARNING = 'warning'
    ERROR = 'error'
    CRITICAL = 'critical'

class NotificationChannel(Enum):
    CONSOLE = 'console'
    LOG = 'log'
    FRONTEND = 'frontend'
    EMAIL = 'email'
    SMS = 'sms'

@dataclass
class Notification:
    notification_id: str
    type: NotificationType
    title: str
    message: str
    timestamp: datetime
    channel: NotificationChannel = NotificationChannel.FRONTEND
    read: bool = False
    acknowledged: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)
    retry_count: int = 0
    max_retries: int = 3

class RetryPolicy:
    def __init__(
        self,
        max_attempts: int = 3,
        initial_delay: float = 1.0,
        backoff_multiplier: float = 2.0,
        max_delay: float = 30.0,
        jitter: bool = True,
        retry_exceptions: Tuple[type, ...] = (Exception,)
    ):
        self.max_attempts = max_attempts
        self.initial_delay = initial_delay
        self.backoff_multiplier = backoff_multiplier
        self.max_delay = max_delay
        self.jitter = jitter
        self.retry_exceptions = retry_exceptions
    
    def calculate_delay(self, attempt: int) -> float:
        delay = self.initial_delay * (self.backoff_multiplier ** (attempt - 1))
        
        if self.jitter:
            import random
            delay = delay * (0.5 + random.random())
        
        return min(delay, self.max_delay)

class NotificationManager:
    def __init__(
        self,
        max_notifications: int = 1000,
        log_dir: str = 'notifications'
    ):
        self._notifications: deque = deque(maxlen=max_notifications)
        self._lock = threading.Lock()
        self._log_dir = log_dir
        
        self._frontend_callbacks: List[Callable] = []
        self._email_callbacks: List[Callable] = []
        
        os.makedirs(log_dir, exist_ok=True)
    
    def add_frontend_callback(self, callback: Callable[[Notification], None]):
        with self._lock:
            self._frontend_callbacks.append(callback)
    
    def remove_frontend_callback(self, callback: Callable[[Notification], None]):
        with self._lock:
            if callback in self._frontend_callbacks:
                self._frontend_callbacks.remove(callback)
    
    def _create_notification(
        self,
        notification_type: NotificationType,
        title: str,
        message: str,
        channel: NotificationChannel = NotificationChannel.FRONTEND,
        metadata: Dict[str, Any] = None,
        max_retries: int = 3
    ) -> Notification:
        import uuid
        
        notification = Notification(
            notification_id=str(uuid.uuid4()),
            type=notification_type,
            title=title,
            message=message,
            timestamp=datetime.now(),
            channel=channel,
            metadata=metadata or {},
            max_retries=max_retries
        )
        
        with self._lock:
            self._notifications.append(notification)
        
        return notification
    
    def _notify_frontend(self, notification: Notification):
        with self._lock:
            for callback in self._frontend_callbacks:
                try:
                    callback(notification)
                except Exception as e:
                    print(f'Error in frontend notification callback: {e}')
    
    def _notify_console(self, notification: Notification):
        timestamp = notification.timestamp.strftime('%Y-%m-%d %H:%M:%S')
        
        type_prefix = {
            NotificationType.INFO: '[INFO]',
            NotificationType.SUCCESS: '[SUCCESS]',
            NotificationType.WARNING: '[WARNING]',
            NotificationType.ERROR: '[ERROR]',
            NotificationType.CRITICAL: '[CRITICAL]',
        }
        
        prefix = type_prefix.get(notification.type, '[NOTIFICATION]')
        
        output = f'{timestamp} {prefix} {notification.title}: {notification.message}'
        
        if notification.type in [NotificationType.ERROR, NotificationType.CRITICAL]:
            print(output, file=sys.stderr)
        else:
            print(output)
    
    def _notify_log(self, notification: Notification):
        today = datetime.now().strftime('%Y-%m-%d')
        log_file = os.path.join(self._log_dir, f'notifications_{today}.log')
        
        try:
            with open(log_file, 'a', encoding='utf-8') as f:
                log_entry = {
                    'notification_id': notification.notification_id,
                    'type': notification.type.value,
                    'title': notification.title,
                    'message': notification.message,
                    'timestamp': notification.timestamp.isoformat(),
                    'metadata': notification.metadata,
                    'retry_count': notification.retry_count,
                }
                f.write(json.dumps(log_entry, ensure_ascii=False) + '\n')
        except Exception as e:
            print(f'Failed to write notification log: {e}')
    
    def notify(
        self,
        notification_type: NotificationType,
        title: str,
        message: str,
        channels: List[NotificationChannel] = None,
        metadata: Dict[str, Any] = None,
        max_retries: int = 3
    ) -> Notification:
        if channels is None:
            channels = [NotificationChannel.CONSOLE, NotificationChannel.LOG, NotificationChannel.FRONTEND]
        
        notification = self._create_notification(
            notification_type, title, message, 
            metadata=metadata, max_retries=max_retries
        )
        
        for channel in channels:
            try:
                if channel == NotificationChannel.CONSOLE:
                    self._notify_console(notification)
                elif channel == NotificationChannel.LOG:
                    self._notify_log(notification)
                elif channel == NotificationChannel.FRONTEND:
                    self._notify_frontend(notification)
            except Exception as e:
                print(f'Failed to send notification to {channel}: {e}')
        
        return notification
    
    def info(self, title: str, message: str, **kwargs):
        return self.notify(NotificationType.INFO, title, message, **kwargs)
    
    def success(self, title: str, message: str, **kwargs):
        return self.notify(NotificationType.SUCCESS, title, message, **kwargs)
    
    def warning(self, title: str, message: str, **kwargs):
        return self.notify(NotificationType.WARNING, title, message, **kwargs)
    
    def error(self, title: str, message: str, **kwargs):
        return self.notify(NotificationType.ERROR, title, message, **kwargs)
    
    def critical(self, title: str, message: str, **kwargs):
        return self.notify(NotificationType.CRITICAL, title, message, **kwargs)
    
    def get_notifications(
        self,
        notification_type: NotificationType = None,
        unread_only: bool = False,
        limit: int = 100
    ) -> List[Notification]:
        with self._lock:
            notifications = list(self._notifications)
            
            if notification_type:
                notifications = [n for n in notifications if n.type == notification_type]
            
            if unread_only:
                notifications = [n for n in notifications if not n.read]
            
            return notifications[-limit:]
    
    def mark_as_read(self, notification_id: str) -> bool:
        with self._lock:
            for notification in self._notifications:
                if notification.notification_id == notification_id:
                    notification.read = True
                    return True
            return False
    
    def mark_as_acknowledged(self, notification_id: str) -> bool:
        with self._lock:
            for notification in self._notifications:
                if notification.notification_id == notification_id:
                    notification.acknowledged = True
                    return True
            return False
    
    def get_status(self) -> Dict[str, Any]:
        with self._lock:
            type_counts = {}
            for notification in self._notifications:
                t = notification.type.value
                type_counts[t] = type_counts.get(t, 0) + 1
            
            unread_count = sum(1 for n in self._notifications if not n.read)
            
            return {
                'total_notifications': len(self._notifications),
                'unread_count': unread_count,
                'type_counts': type_counts,
            }

class RetryWithNotification:
    def __init__(
        self,
        retry_policy: RetryPolicy = None,
        notification_manager: NotificationManager = None,
        operation_name: str = 'operation'
    ):
        self.retry_policy = retry_policy or RetryPolicy()
        self.notification_manager = notification_manager
        self.operation_name = operation_name
    
    def __call__(self, func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            last_exception = None
            
            for attempt in range(1, self.retry_policy.max_attempts + 1):
                try:
                    result = func(*args, **kwargs)
                    
                    if attempt > 1 and self.notification_manager:
                        self.notification_manager.success(
                            f'{self.operation_name} succeeded',
                            f'Operation succeeded on attempt {attempt} after {attempt - 1} retries',
                            metadata={'attempt': attempt, 'operation': self.operation_name}
                        )
                    
                    return result
                    
                except self.retry_policy.retry_exceptions as e:
                    last_exception = e
                    is_last_attempt = attempt == self.retry_policy.max_attempts
                    
                    if self.notification_manager:
                        error_title = f'{self.operation_name} failed'
                        error_msg = f'Attempt {attempt}/{self.retry_policy.max_attempts}: {str(e)}'
                        
                        if is_last_attempt:
                            self.notification_manager.error(
                                error_title,
                                f'{error_msg}. All retries exhausted.',
                                metadata={
                                    'attempt': attempt,
                                    'max_attempts': self.retry_policy.max_attempts,
                                    'operation': self.operation_name,
                                    'traceback': traceback.format_exc()
                                }
                            )
                        else:
                            delay = self.retry_policy.calculate_delay(attempt)
                            self.notification_manager.warning(
                                error_title,
                                f'{error_msg}. Retrying in {delay:.1f}s...',
                                metadata={
                                    'attempt': attempt,
                                    'next_attempt': attempt + 1,
                                    'delay_seconds': delay,
                                    'operation': self.operation_name
                                }
                            )
                    
                    if not is_last_attempt:
                        delay = self.retry_policy.calculate_delay(attempt)
                        time.sleep(delay)
            
            raise last_exception
        
        return wrapper

def retry_with_notification(
    max_attempts: int = 3,
    initial_delay: float = 1.0,
    backoff_multiplier: float = 2.0,
    max_delay: float = 30.0,
    jitter: bool = True,
    notification_manager: NotificationManager = None,
    operation_name: str = None,
    retry_exceptions: Tuple[type, ...] = (Exception,)
):
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        policy = RetryPolicy(
            max_attempts=max_attempts,
            initial_delay=initial_delay,
            backoff_multiplier=backoff_multiplier,
            max_delay=max_delay,
            jitter=jitter,
            retry_exceptions=retry_exceptions
        )
        
        name = operation_name or func.__name__
        
        retry_decorator = RetryWithNotification(
            retry_policy=policy,
            notification_manager=notification_manager,
            operation_name=name
        )
        
        return retry_decorator(func)
    
    return decorator

class GlobalNotificationManager:
    _instance = None
    _lock = threading.Lock()
    
    @classmethod
    def get_instance(cls) -> NotificationManager:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = NotificationManager()
        return cls._instance

def get_notification_manager() -> NotificationManager:
    return GlobalNotificationManager.get_instance()

def info(title: str, message: str, **kwargs):
    return get_notification_manager().info(title, message, **kwargs)

def success(title: str, message: str, **kwargs):
    return get_notification_manager().success(title, message, **kwargs)

def warning(title: str, message: str, **kwargs):
    return get_notification_manager().warning(title, message, **kwargs)

def error(title: str, message: str, **kwargs):
    return get_notification_manager().error(title, message, **kwargs)

def critical(title: str, message: str, **kwargs):
    return get_notification_manager().critical(title, message, **kwargs)
