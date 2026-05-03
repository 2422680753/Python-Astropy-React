import os
import time
import threading
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime
import random

class ImageProcessor:
    def __init__(self, config):
        self.config = config
        self.images_dir = 'images'
        self.processed_dir = 'processed_images'
        
        self._is_capturing = False
        self._lock = threading.Lock()
        
        os.makedirs(self.images_dir, exist_ok=True)
        os.makedirs(self.processed_dir, exist_ok=True)
    
    def is_capturing(self):
        with self._lock:
            return self._is_capturing
    
    def _generate_noise_image(self, width, height, filter_name, exposure_time, target_name):
        image = np.zeros((height, width, 3), dtype=np.uint8)
        
        base_noise = np.random.normal(0, 10, (height, width, 3)).astype(np.int16)
        image = np.clip(base_noise, 0, 255).astype(np.uint8)
        
        num_stars = random.randint(50, 200)
        for _ in range(num_stars):
            x = random.randint(0, width - 1)
            y = random.randint(0, height - 1)
            brightness = random.randint(20, 255)
            radius = random.randint(1, 3)
            
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    nx = x + dx
                    ny = y + dy
                    if 0 <= nx < width and 0 <= ny < height:
                        dist = np.sqrt(dx*dx + dy*dy)
                        if dist <= radius:
                            factor = 1 - (dist / radius) if radius > 0 else 1
                            new_brightness = int(brightness * factor)
                            
                            if filter_name == 'U':
                                image[ny, nx, 0] = min(255, image[ny, nx, 0] + int(new_brightness * 0.3))
                                image[ny, nx, 1] = min(255, image[ny, nx, 1] + int(new_brightness * 0.5))
                                image[ny, nx, 2] = min(255, image[ny, nx, 2] + new_brightness)
                            elif filter_name == 'B':
                                image[ny, nx, 0] = min(255, image[ny, nx, 0] + int(new_brightness * 0.5))
                                image[ny, nx, 1] = min(255, image[ny, nx, 1] + int(new_brightness * 0.7))
                                image[ny, nx, 2] = min(255, image[ny, nx, 2] + int(new_brightness * 1.0))
                            elif filter_name == 'V':
                                image[ny, nx, 0] = min(255, image[ny, nx, 0] + int(new_brightness * 0.7))
                                image[ny, nx, 1] = min(255, image[ny, nx, 1] + new_brightness)
                                image[ny, nx, 2] = min(255, image[ny, nx, 2] + int(new_brightness * 0.8))
                            elif filter_name == 'R':
                                image[ny, nx, 0] = min(255, image[ny, nx, 0] + new_brightness)
                                image[ny, nx, 1] = min(255, image[ny, nx, 1] + int(new_brightness * 0.8))
                                image[ny, nx, 2] = min(255, image[ny, nx, 2] + int(new_brightness * 0.5))
                            elif filter_name == 'I':
                                image[ny, nx, 0] = min(255, image[ny, nx, 0] + new_brightness)
                                image[ny, nx, 1] = min(255, image[ny, nx, 1] + new_brightness)
                                image[ny, nx, 2] = min(255, image[ny, nx, 2] + int(new_brightness * 0.7))
                            elif filter_name == 'Ha':
                                image[ny, nx, 0] = min(255, image[ny, nx, 0] + new_brightness)
                                image[ny, nx, 1] = min(255, image[ny, nx, 1] + int(new_brightness * 0.2))
                                image[ny, nx, 2] = min(255, image[ny, nx, 2] + int(new_brightness * 0.2))
                            elif filter_name == 'OIII':
                                image[ny, nx, 0] = min(255, image[ny, nx, 0] + int(new_brightness * 0.3))
                                image[ny, nx, 1] = min(255, image[ny, nx, 1] + new_brightness)
                                image[ny, nx, 2] = min(255, image[ny, nx, 2] + int(new_brightness * 0.5))
                            elif filter_name == 'SII':
                                image[ny, nx, 0] = min(255, image[ny, nx, 0] + new_brightness)
                                image[ny, nx, 1] = min(255, image[ny, nx, 1] + int(new_brightness * 0.5))
                                image[ny, nx, 2] = min(255, image[ny, nx, 2] + int(new_brightness * 0.3))
                            else:
                                for channel in range(3):
                                    image[ny, nx, channel] = min(255, image[ny, nx, channel] + new_brightness)
        
        exposure_factor = min(exposure_time / 5.0, 2.0)
        image = np.clip(image * exposure_factor, 0, 255).astype(np.uint8)
        
        return image
    
    def _add_watermark(self, image, filter_name, exposure_time, target_name):
        pil_image = Image.fromarray(image)
        draw = ImageDraw.Draw(pil_image)
        
        try:
            font = ImageFont.truetype("arial.ttf", 12)
        except:
            font = ImageFont.load_default()
        
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")
        text_lines = [
            f"Target: {target_name}",
            f"Filter: {filter_name}",
            f"Exposure: {exposure_time}s",
            f"Time: {timestamp}",
            f"Simulated Image"
        ]
        
        y = 10
        for line in text_lines:
            draw.text((10, y), line, fill=(255, 255, 255), font=font)
            y += 15
        
        return np.array(pil_image)
    
    def _process_image(self, image_array):
        processed = image_array.astype(np.float32)
        
        min_val = processed.min()
        max_val = processed.max()
        if max_val > min_val:
            processed = (processed - min_val) / (max_val - min_val) * 255
        
        gamma = 1.2
        processed = np.power(processed / 255.0, 1/gamma) * 255
        
        kernel = np.array([
            [0, -1, 0],
            [-1, 5, -1],
            [0, -1, 0]
        ], dtype=np.float32)
        
        from scipy.ndimage import convolve
        for channel in range(3):
            processed[:, :, channel] = convolve(processed[:, :, channel], kernel)
        
        processed = np.clip(processed, 0, 255).astype(np.uint8)
        
        return processed
    
    def capture_and_process(self, exposure_time, filter_name, target_name='Unknown'):
        with self._lock:
            if self._is_capturing:
                raise RuntimeError("Camera is already capturing")
            self._is_capturing = True
        
        try:
            time.sleep(min(exposure_time * 0.1, 2.0))
            
            raw_image = self._generate_noise_image(
                self.config['image_width'],
                self.config['image_height'],
                filter_name,
                exposure_time,
                target_name
            )
            
            raw_image_with_watermark = self._add_watermark(
                raw_image, filter_name, exposure_time, target_name
            )
            
            processed_image = self._process_image(raw_image)
            processed_image_with_watermark = self._add_watermark(
                processed_image, filter_name, exposure_time, target_name
            )
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            raw_filename = f"{timestamp}_{filter_name}_{target_name.replace(' ', '_')}_raw.png"
            processed_filename = f"{timestamp}_{filter_name}_{target_name.replace(' ', '_')}_processed.png"
            
            raw_path = os.path.join(self.images_dir, raw_filename)
            processed_path = os.path.join(self.processed_dir, processed_filename)
            
            Image.fromarray(raw_image_with_watermark).save(raw_path)
            Image.fromarray(processed_image_with_watermark).save(processed_path)
            
            return raw_path, processed_path
            
        finally:
            with self._lock:
                self._is_capturing = False
