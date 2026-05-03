import os
import time
import threading
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime
import random
import json
import uuid
from enum import Enum
from dataclasses import dataclass, asdict
from typing import List, Optional, Dict, Any
from contextlib import contextmanager

class ExposureState(Enum):
    IDLE = 'idle'
    PREPARING = 'preparing'
    EXPOSING = 'exposing'
    READOUT = 'readout'
    PAUSED = 'paused'
    COMPLETED = 'completed'
    ABORTED = 'aborted'
    ERROR = 'error'
    RECOVERING = 'recovering'

@dataclass
class ExposureFrame:
    frame_id: str
    index: int
    state: ExposureState
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    exposure_seconds: float = 0.0
    actual_exposure_seconds: float = 0.0
    saved_path: Optional[str] = None
    error_message: Optional[str] = None
    temperature: Optional[float] = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

@dataclass
class ExposureSequence:
    sequence_id: str
    target_name: str
    filter_name: str
    total_exposure_seconds: float
    frame_exposure_seconds: float
    frames: List[ExposureFrame]
    state: ExposureState = ExposureState.IDLE
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    pause_time: Optional[datetime] = None
    checkpoint_path: Optional[str] = None
    error_message: Optional[str] = None
    recovery_attempts: int = 0
    max_recovery_attempts: int = 3
    
    def get_completed_frames(self) -> List[ExposureFrame]:
        return [f for f in self.frames if f.state == ExposureState.COMPLETED]
    
    def get_progress_percent(self) -> float:
        completed = len(self.get_completed_frames())
        total = len(self.frames)
        return (completed / total) * 100.0 if total > 0 else 0.0
    
    def get_elapsed_seconds(self) -> float:
        if self.start_time is None:
            return 0.0
        end = self.end_time if self.end_time else datetime.now()
        return (end - self.start_time).total_seconds()
    
    def get_estimated_remaining_seconds(self) -> float:
        completed = len(self.get_completed_frames())
        total = len(self.frames)
        remaining = total - completed
        if remaining <= 0:
            return 0.0
        elapsed = self.get_elapsed_seconds()
        avg_frame_time = elapsed / completed if completed > 0 else self.frame_exposure_seconds + 2.0
        return remaining * avg_frame_time

class AdvancedImageProcessor:
    def __init__(self, config):
        self.config = config
        self.images_dir = 'images'
        self.processed_dir = 'processed_images'
        self.checkpoint_dir = 'checkpoints'
        self.temp_dir = 'temp_frames'
        
        for d in [self.images_dir, self.processed_dir, self.checkpoint_dir, self.temp_dir]:
            os.makedirs(d, exist_ok=True)
        
        self._current_sequence: Optional[ExposureSequence] = None
        self._is_capturing = False
        self._is_paused = False
        self._should_abort = False
        self._lock = threading.Lock()
        self._capture_thread: Optional[threading.Thread] = None
        
        self._dark_frames: Dict[float, np.ndarray] = {}
        self._flat_frames: Dict[str, np.ndarray] = {}
        
        self._temperature = 20.0
        self._camera_connected = True
        self._cooling_enabled = False
    
    def get_status(self) -> Dict[str, Any]:
        with self._lock:
            status = {
                'is_capturing': self._is_capturing,
                'is_paused': self._is_paused,
                'camera_connected': self._camera_connected,
                'temperature': self._temperature,
                'cooling_enabled': self._cooling_enabled,
            }
            
            if self._current_sequence:
                status['sequence'] = {
                    'sequence_id': self._current_sequence.sequence_id,
                    'target_name': self._current_sequence.target_name,
                    'filter_name': self._current_sequence.filter_name,
                    'state': self._current_sequence.state.value,
                    'progress_percent': self._current_sequence.get_progress_percent(),
                    'total_frames': len(self._current_sequence.frames),
                    'completed_frames': len(self._current_sequence.get_completed_frames()),
                    'elapsed_seconds': self._current_sequence.get_elapsed_seconds(),
                    'estimated_remaining_seconds': self._current_sequence.get_estimated_remaining_seconds(),
                    'recovery_attempts': self._current_sequence.recovery_attempts,
                }
            
            return status
    
    def create_exposure_sequence(
        self,
        total_exposure_seconds: float,
        frame_exposure_seconds: float,
        filter_name: str,
        target_name: str = 'Unknown'
    ) -> ExposureSequence:
        num_frames = max(1, int(np.ceil(total_exposure_seconds / frame_exposure_seconds)))
        
        frames = []
        for i in range(num_frames):
            frame = ExposureFrame(
                frame_id=str(uuid.uuid4()),
                index=i,
                state=ExposureState.IDLE,
                exposure_seconds=frame_exposure_seconds
            )
            frames.append(frame)
        
        sequence = ExposureSequence(
            sequence_id=str(uuid.uuid4()),
            target_name=target_name,
            filter_name=filter_name,
            total_exposure_seconds=total_exposure_seconds,
            frame_exposure_seconds=frame_exposure_seconds,
            frames=frames
        )
        
        return sequence
    
    def _save_checkpoint(self, sequence: ExposureSequence):
        checkpoint_data = {
            'sequence_id': sequence.sequence_id,
            'target_name': sequence.target_name,
            'filter_name': sequence.filter_name,
            'total_exposure_seconds': sequence.total_exposure_seconds,
            'frame_exposure_seconds': sequence.frame_exposure_seconds,
            'state': sequence.state.value,
            'start_time': sequence.start_time.isoformat() if sequence.start_time else None,
            'pause_time': sequence.pause_time.isoformat() if sequence.pause_time else None,
            'frames': [
                {
                    'frame_id': f.frame_id,
                    'index': f.index,
                    'state': f.state.value,
                    'start_time': f.start_time.isoformat() if f.start_time else None,
                    'end_time': f.end_time.isoformat() if f.end_time else None,
                    'exposure_seconds': f.exposure_seconds,
                    'actual_exposure_seconds': f.actual_exposure_seconds,
                    'saved_path': f.saved_path,
                    'error_message': f.error_message,
                    'temperature': f.temperature,
                }
                for f in sequence.frames
            ],
            'recovery_attempts': sequence.recovery_attempts,
        }
        
        checkpoint_path = os.path.join(self.checkpoint_dir, f'{sequence.sequence_id}.json')
        with open(checkpoint_path, 'w') as f:
            json.dump(checkpoint_data, f, indent=2)
        
        sequence.checkpoint_path = checkpoint_path
    
    def _load_checkpoint(self, sequence_id: str) -> Optional[ExposureSequence]:
        checkpoint_path = os.path.join(self.checkpoint_dir, f'{sequence_id}.json')
        if not os.path.exists(checkpoint_path):
            return None
        
        with open(checkpoint_path, 'r') as f:
            data = json.load(f)
        
        frames = []
        for f_data in data['frames']:
            frame = ExposureFrame(
                frame_id=f_data['frame_id'],
                index=f_data['index'],
                state=ExposureState(f_data['state']),
                exposure_seconds=f_data['exposure_seconds'],
                actual_exposure_seconds=f_data.get('actual_exposure_seconds', 0.0),
                saved_path=f_data.get('saved_path'),
                error_message=f_data.get('error_message'),
                temperature=f_data.get('temperature'),
            )
            if f_data.get('start_time'):
                frame.start_time = datetime.fromisoformat(f_data['start_time'])
            if f_data.get('end_time'):
                frame.end_time = datetime.fromisoformat(f_data['end_time'])
            frames.append(frame)
        
        sequence = ExposureSequence(
            sequence_id=data['sequence_id'],
            target_name=data['target_name'],
            filter_name=data['filter_name'],
            total_exposure_seconds=data['total_exposure_seconds'],
            frame_exposure_seconds=data['frame_exposure_seconds'],
            frames=frames,
            state=ExposureState(data['state']),
            recovery_attempts=data.get('recovery_attempts', 0),
            checkpoint_path=checkpoint_path
        )
        
        if data.get('start_time'):
            sequence.start_time = datetime.fromisoformat(data['start_time'])
        if data.get('pause_time'):
            sequence.pause_time = datetime.fromisoformat(data['pause_time'])
        
        return sequence
    
    def _generate_single_frame(self, exposure_seconds: float, filter_name: str, frame_index: int) -> np.ndarray:
        width = self.config['image_width']
        height = self.config['image_height']
        
        image = np.zeros((height, width, 3), dtype=np.float64)
        
        base_noise = np.random.normal(0, 8, (height, width, 3))
        image += base_noise
        
        read_noise = np.random.normal(0, 2, (height, width, 3))
        image += read_noise
        
        if filter_name in self._dark_frames:
            image += self._dark_frames[filter_name]
        
        num_stars = random.randint(80, 250)
        for _ in range(num_stars):
            x = random.randint(0, width - 1)
            y = random.randint(0, height - 1)
            brightness = random.randint(30, 255) * (exposure_seconds / 5.0)
            brightness = min(brightness, 255)
            radius = random.randint(1, 4)
            
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    nx = x + dx
                    ny = y + dy
                    if 0 <= nx < width and 0 <= ny < height:
                        dist = np.sqrt(dx*dx + dy*dy)
                        if dist <= radius:
                            sigma = radius / 2.0
                            gaussian = np.exp(-(dist**2) / (2 * sigma**2))
                            factor = gaussian
                            
                            filter_multipliers = {
                                'U': [0.3, 0.5, 1.0],
                                'B': [0.5, 0.7, 1.0],
                                'V': [0.7, 1.0, 0.8],
                                'R': [1.0, 0.8, 0.5],
                                'I': [1.0, 1.0, 0.7],
                                'Luminance': [1.0, 1.0, 1.0],
                                'Ha': [1.0, 0.2, 0.2],
                                'OIII': [0.3, 1.0, 0.5],
                                'SII': [1.0, 0.5, 0.3],
                            }
                            
                            mult = filter_multipliers.get(filter_name, [1.0, 1.0, 1.0])
                            
                            for ch in range(3):
                                image[ny, nx, ch] += brightness * factor * mult[ch]
        
        image = np.clip(image, 0, 65535).astype(np.uint16)
        
        return image
    
    def _stack_frames(self, frames: List[np.ndarray], method: str = 'median') -> np.ndarray:
        if not frames:
            raise ValueError("No frames to stack")
        
        stacked = np.stack(frames, axis=0)
        
        if method == 'median':
            result = np.median(stacked, axis=0)
        elif method == 'mean':
            result = np.mean(stacked, axis=0)
        elif method == 'sigma_clip':
            mean = np.mean(stacked, axis=0)
            std = np.std(stacked, axis=0)
            mask = np.abs(stacked - mean) < 3 * std
            result = np.mean(stacked * mask, axis=0)
        else:
            result = np.median(stacked, axis=0)
        
        return result.astype(np.uint16)
    
    def _calibrate_frame(self, frame: np.ndarray, dark_frame: Optional[np.ndarray] = None, 
                         flat_frame: Optional[np.ndarray] = None) -> np.ndarray:
        calibrated = frame.astype(np.float64)
        
        if dark_frame is not None:
            calibrated = calibrated - dark_frame.astype(np.float64)
        
        if flat_frame is not None and flat_frame.max() > 0:
            flat_normalized = flat_frame.astype(np.float64) / flat_frame.mean()
            flat_normalized[flat_normalized == 0] = 1.0
            calibrated = calibrated / flat_normalized
        
        return np.clip(calibrated, 0, 65535).astype(np.uint16)
    
    def _save_frame_as_png(self, frame: np.ndarray, path: str, 
                           filter_name: str, exposure_seconds: float, 
                           target_name: str):
        frame_8bit = (frame.astype(np.float64) / 65535.0 * 255).astype(np.uint8)
        
        pil_image = Image.fromarray(frame_8bit)
        draw = ImageDraw.Draw(pil_image)
        
        try:
            font = ImageFont.truetype("arial.ttf", 12)
        except:
            font = ImageFont.load_default()
        
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")
        text_lines = [
            f"Target: {target_name}",
            f"Filter: {filter_name}",
            f"Exposure: {exposure_seconds}s",
            f"Time: {timestamp}",
        ]
        
        y = 10
        for line in text_lines:
            draw.text((10, y), line, fill=(255, 255, 255), font=font)
            y += 15
        
        pil_image.save(path)
    
    def _capture_single_frame_with_retry(self, frame: ExposureFrame, 
                                          sequence: ExposureSequence) -> bool:
        max_retries = 3
        for attempt in range(max_retries):
            try:
                frame.state = ExposureState.PREPARING
                frame.start_time = datetime.now()
                frame.temperature = self._temperature
                self._save_checkpoint(sequence)
                
                if not self._camera_connected:
                    raise Exception("Camera not connected")
                
                frame.state = ExposureState.EXPOSING
                self._save_checkpoint(sequence)
                
                sleep_time = min(frame.exposure_seconds * 0.05, 2.0)
                time.sleep(sleep_time)
                
                raw_image = self._generate_single_frame(
                    frame.exposure_seconds,
                    sequence.filter_name,
                    frame.index
                )
                
                frame.state = ExposureState.READOUT
                self._save_checkpoint(sequence)
                
                dark_frame = self._dark_frames.get(frame.exposure_seconds)
                flat_frame = self._flat_frames.get(sequence.filter_name)
                
                calibrated = self._calibrate_frame(raw_image, dark_frame, flat_frame)
                
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                safe_target = sequence.target_name.replace(' ', '_')
                filename = f"{timestamp}_{sequence.filter_name}_{safe_target}_frame{frame.index:04d}.png"
                frame_path = os.path.join(self.temp_dir, filename)
                
                self._save_frame_as_png(
                    calibrated, frame_path,
                    sequence.filter_name, frame.exposure_seconds,
                    sequence.target_name
                )
                
                frame.saved_path = frame_path
                frame.end_time = datetime.now()
                frame.actual_exposure_seconds = (frame.end_time - frame.start_time).total_seconds()
                frame.state = ExposureState.COMPLETED
                frame.error_message = None
                
                self._save_checkpoint(sequence)
                return True
                
            except Exception as e:
                frame.error_message = str(e)
                frame.state = ExposureState.ERROR
                
                if attempt < max_retries - 1:
                    time.sleep(1.0)
                    frame.state = ExposureState.RECOVERING
                    sequence.recovery_attempts += 1
                    self._save_checkpoint(sequence)
                    continue
                else:
                    self._save_checkpoint(sequence)
                    return False
    
    def _run_exposure_sequence(self, sequence: ExposureSequence, resume: bool = False):
        with self._lock:
            self._current_sequence = sequence
            self._is_capturing = True
            self._should_abort = False
            self._is_paused = False
        
        try:
            if not resume:
                sequence.state = ExposureState.PREPARING
                sequence.start_time = datetime.now()
                self._save_checkpoint(sequence)
            
            sequence.state = ExposureState.EXPOSING
            self._save_checkpoint(sequence)
            
            for frame in sequence.frames:
                with self._lock:
                    if self._should_abort:
                        sequence.state = ExposureState.ABORTED
                        break
                
                while True:
                    with self._lock:
                        should_pause = self._is_paused
                    
                    if should_pause:
                        sequence.state = ExposureState.PAUSED
                        sequence.pause_time = datetime.now()
                        self._save_checkpoint(sequence)
                        
                        while True:
                            time.sleep(0.1)
                            with self._lock:
                                if not self._is_paused or self._should_abort:
                                    break
                        
                        with self._lock:
                            if self._should_abort:
                                sequence.state = ExposureState.ABORTED
                                break
                        
                        sequence.state = ExposureState.EXPOSING
                        self._save_checkpoint(sequence)
                    
                    if frame.state == ExposureState.COMPLETED:
                        break
                    
                    success = self._capture_single_frame_with_retry(frame, sequence)
                    
                    if not success:
                        if sequence.recovery_attempts < sequence.max_recovery_attempts:
                            frame.state = ExposureState.IDLE
                            continue
                        else:
                            sequence.state = ExposureState.ERROR
                            sequence.error_message = f"Frame {frame.index} failed after max retries"
                            self._save_checkpoint(sequence)
                            return
                    
                    break
            
            if sequence.state != ExposureState.ABORTED and sequence.state != ExposureState.ERROR:
                completed_frames = sequence.get_completed_frames()
                if completed_frames:
                    images = []
                    for f in completed_frames:
                        if f.saved_path and os.path.exists(f.saved_path):
                            img = Image.open(f.saved_path)
                            img_array = np.array(img).astype(np.uint16) * 256
                            images.append(img_array)
                    
                    if images:
                        stacked = self._stack_frames(images, method='median')
                        
                        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                        safe_target = sequence.target_name.replace(' ', '_')
                        total_exp = sequence.total_exposure_seconds
                        final_filename = f"{timestamp}_{sequence.filter_name}_{safe_target}_{total_exp}s_stacked.png"
                        final_path = os.path.join(self.images_dir, final_filename)
                        
                        self._save_frame_as_png(
                            stacked, final_path,
                            sequence.filter_name, total_exp,
                            sequence.target_name
                        )
                        
                        final_processed = self._apply_enhancement(stacked)
                        processed_filename = f"{timestamp}_{sequence.filter_name}_{safe_target}_{total_exp}s_processed.png"
                        processed_path = os.path.join(self.processed_dir, processed_filename)
                        
                        self._save_frame_as_png(
                            final_processed, processed_path,
                            sequence.filter_name, total_exp,
                            sequence.target_name
                        )
                
                sequence.state = ExposureState.COMPLETED
                sequence.end_time = datetime.now()
                self._save_checkpoint(sequence)
                
                if sequence.checkpoint_path and os.path.exists(sequence.checkpoint_path):
                    os.remove(sequence.checkpoint_path)
                
        except Exception as e:
            sequence.state = ExposureState.ERROR
            sequence.error_message = str(e)
            self._save_checkpoint(sequence)
        
        finally:
            with self._lock:
                self._is_capturing = False
                self._current_sequence = None
    
    def _apply_enhancement(self, image: np.ndarray) -> np.ndarray:
        img_float = image.astype(np.float64)
        
        min_val = img_float.min()
        max_val = img_float.max()
        
        if max_val > min_val:
            p2 = np.percentile(img_float, 2)
            p98 = np.percentile(img_float, 98)
            img_float = np.clip((img_float - p2) / (p98 - p2) * 65535, 0, 65535)
        
        gamma = 1.3
        img_float = np.power(img_float / 65535.0, 1/gamma) * 65535
        
        return np.clip(img_float, 0, 65535).astype(np.uint16)
    
    def start_exposure_sequence(
        self,
        total_exposure_seconds: float,
        frame_exposure_seconds: float,
        filter_name: str,
        target_name: str = 'Unknown'
    ) -> str:
        with self._lock:
            if self._is_capturing:
                raise RuntimeError("Exposure already in progress")
        
        sequence = self.create_exposure_sequence(
            total_exposure_seconds,
            frame_exposure_seconds,
            filter_name,
            target_name
        )
        
        self._capture_thread = threading.Thread(
            target=self._run_exposure_sequence,
            args=(sequence, False)
        )
        self._capture_thread.daemon = True
        self._capture_thread.start()
        
        return sequence.sequence_id
    
    def pause_exposure(self):
        with self._lock:
            if not self._is_capturing:
                return False
            self._is_paused = True
        return True
    
    def resume_exposure(self):
        with self._lock:
            if not self._is_paused:
                return False
            self._is_paused = False
        return True
    
    def abort_exposure(self):
        with self._lock:
            self._should_abort = True
            self._is_paused = False
        return True
    
    def resume_from_checkpoint(self, sequence_id: str) -> bool:
        with self._lock:
            if self._is_capturing:
                return False
        
        sequence = self._load_checkpoint(sequence_id)
        if sequence is None:
            return False
        
        if sequence.state not in [ExposureState.PAUSED, ExposureState.ERROR]:
            return False
        
        self._capture_thread = threading.Thread(
            target=self._run_exposure_sequence,
            args=(sequence, True)
        )
        self._capture_thread.daemon = True
        self._capture_thread.start()
        
        return True
    
    def get_available_checkpoints(self) -> List[Dict[str, Any]]:
        checkpoints = []
        for filename in os.listdir(self.checkpoint_dir):
            if filename.endswith('.json'):
                path = os.path.join(self.checkpoint_dir, filename)
                try:
                    with open(path, 'r') as f:
                        data = json.load(f)
                    
                    checkpoints.append({
                        'sequence_id': data['sequence_id'],
                        'target_name': data['target_name'],
                        'filter_name': data['filter_name'],
                        'state': data['state'],
                        'progress': len([f for f in data['frames'] if f['state'] == 'completed']) / len(data['frames']) * 100,
                        'checkpoint_path': path,
                    })
                except:
                    continue
        
        return checkpoints
    
    def capture_single_exposure(
        self,
        exposure_time: float,
        filter_name: str,
        target_name: str = 'Unknown'
    ) -> tuple:
        sequence_id = self.start_exposure_sequence(
            total_exposure_seconds=exposure_time,
            frame_exposure_seconds=exposure_time,
            filter_name=filter_name,
            target_name=target_name
        )
        
        with self._lock:
            while self._is_capturing:
                time.sleep(0.1)
        
        return 'Simulated', 'Simulated Processed'
