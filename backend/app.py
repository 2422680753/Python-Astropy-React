from flask import Flask, jsonify, request
from flask_cors import CORS
import threading
import time
from datetime import datetime
import json
import os
import sqlite3

from config import TELESCOPE_CONFIG, CAMERA_CONFIG, OBSERVATORY_CONFIG, TRACKING_CONFIG, DATABASE_CONFIG
from services.telescope_control import TelescopeSimulator
from services.astro_calculator import AstroCalculator
from services.tracking_system import TrackingSystem
from services.image_processor import ImageProcessor
from services.observation_logger import ObservationLogger

app = Flask(__name__)
CORS(app)

telescope = TelescopeSimulator(TELESCOPE_CONFIG)
astro_calculator = AstroCalculator(OBSERVATORY_CONFIG)
tracking_system = TrackingSystem(telescope, astro_calculator, TRACKING_CONFIG)
image_processor = ImageProcessor(CAMERA_CONFIG)
observation_logger = ObservationLogger(DATABASE_CONFIG)

is_tracking = False
current_target = None
current_filter = CAMERA_CONFIG["default_filter"]
current_exposure = CAMERA_CONFIG["default_exposure"]

@app.route('/api/status', methods=['GET'])
def get_status():
    global is_tracking, current_target, current_filter, current_exposure
    
    ra, dec = telescope.get_current_position()
    
    return jsonify({
        'telescope_position': {'ra': ra, 'dec': dec},
        'is_slewing': telescope.is_slewing(),
        'is_tracking': is_tracking,
        'current_target': current_target,
        'current_filter': current_filter,
        'current_exposure': current_exposure,
        'available_filters': CAMERA_CONFIG["available_filters"],
        'timestamp': datetime.now().isoformat()
    })

@app.route('/api/celestial_objects', methods=['GET'])
def get_celestial_objects():
    objects = astro_calculator.get_common_celestial_objects()
    current_time = datetime.utcnow()
    
    for obj in objects:
        alt, az = astro_calculator.equatorial_to_altaz(obj['ra'], obj['dec'], current_time)
        obj['altitude'] = alt
        obj['azimuth'] = az
        obj['is_visible'] = alt > 10
    
    return jsonify({'objects': objects})

@app.route('/api/slew', methods=['POST'])
def slew_to_target():
    global current_target
    
    data = request.json
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    target_name = data.get('target_name')
    ra = data.get('ra')
    dec = data.get('dec')
    
    if ra is None or dec is None:
        if target_name:
            obj = astro_calculator.get_object_by_name(target_name)
            if obj:
                ra = obj['ra']
                dec = obj['dec']
            else:
                return jsonify({'error': 'Object not found'}), 404
        else:
            return jsonify({'error': 'RA and Dec are required'}), 400
    
    if tracking_system.is_tracking():
        tracking_system.stop_tracking()
        global is_tracking
        is_tracking = False
    
    telescope.slew_to(ra, dec)
    
    if target_name:
        current_target = {'name': target_name, 'ra': ra, 'dec': dec}
    else:
        current_target = {'name': f'RA: {ra:.2f}, Dec: {dec:.2f}', 'ra': ra, 'dec': dec}
    
    return jsonify({
        'message': 'Slewing to target',
        'target': current_target,
        'is_slewing': True
    })

@app.route('/api/tracking', methods=['POST', 'DELETE'])
def tracking_control():
    global is_tracking, current_target
    
    if request.method == 'POST':
        if current_target is None:
            return jsonify({'error': 'No target selected. Please slew to a target first.'}), 400
        
        if is_tracking:
            return jsonify({'message': 'Tracking is already active'}), 200
        
        tracking_system.start_tracking(current_target['ra'], current_target['dec'])
        is_tracking = True
        
        return jsonify({
            'message': 'Tracking started',
            'target': current_target
        })
    
    elif request.method == 'DELETE':
        if not is_tracking:
            return jsonify({'message': 'Tracking is not active'}), 200
        
        tracking_system.stop_tracking()
        is_tracking = False
        
        return jsonify({
            'message': 'Tracking stopped'
        })

@app.route('/api/filter', methods=['GET', 'POST'])
def filter_control():
    global current_filter
    
    if request.method == 'GET':
        return jsonify({
            'current_filter': current_filter,
            'available_filters': CAMERA_CONFIG["available_filters"]
        })
    
    elif request.method == 'POST':
        data = request.json
        if not data or 'filter' not in data:
            return jsonify({'error': 'Filter name is required'}), 400
        
        new_filter = data['filter']
        if new_filter not in CAMERA_CONFIG["available_filters"]:
            return jsonify({'error': 'Invalid filter'}), 400
        
        current_filter = new_filter
        
        return jsonify({
            'message': f'Filter changed to {new_filter}',
            'current_filter': current_filter
        })

@app.route('/api/exposure', methods=['GET', 'POST'])
def exposure_control():
    global current_exposure
    
    if request.method == 'GET':
        return jsonify({
            'current_exposure': current_exposure,
            'min_exposure': CAMERA_CONFIG["min_exposure"],
            'max_exposure': CAMERA_CONFIG["max_exposure"]
        })
    
    elif request.method == 'POST':
        data = request.json
        if not data or 'exposure' not in data:
            return jsonify({'error': 'Exposure time is required'}), 400
        
        exposure = data['exposure']
        if exposure < CAMERA_CONFIG["min_exposure"] or exposure > CAMERA_CONFIG["max_exposure"]:
            return jsonify({'error': 'Exposure time out of range'}), 400
        
        current_exposure = exposure
        
        return jsonify({
            'message': f'Exposure time set to {exposure}s',
            'current_exposure': current_exposure
        })

@app.route('/api/capture', methods=['POST'])
def capture_image():
    global current_filter, current_exposure, current_target
    
    if telescope.is_slewing():
        return jsonify({'error': 'Cannot capture while slewing'}), 400
    
    try:
        image_path, processed_path = image_processor.capture_and_process(
            exposure_time=current_exposure,
            filter_name=current_filter,
            target=current_target['name'] if current_target else 'Unknown'
        )
        
        ra, dec = telescope.get_current_position()
        
        record = {
            'timestamp': datetime.now().isoformat(),
            'target_name': current_target['name'] if current_target else 'Unknown',
            'ra': ra,
            'dec': dec,
            'filter': current_filter,
            'exposure_time': current_exposure,
            'original_image_path': image_path,
            'processed_image_path': processed_path
        }
        
        record_id = observation_logger.save_observation(record)
        
        return jsonify({
            'message': 'Image captured and processed successfully',
            'record_id': record_id,
            'record': record
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/observations', methods=['GET'])
def get_observations():
    observations = observation_logger.get_all_observations()
    return jsonify({'observations': observations})

@app.route('/api/observations/<int:record_id>', methods=['GET'])
def get_observation(record_id):
    observation = observation_logger.get_observation_by_id(record_id)
    if not observation:
        return jsonify({'error': 'Observation not found'}), 404
    return jsonify(observation)

@app.route('/api/observations/<int:record_id>', methods=['DELETE'])
def delete_observation(record_id):
    observation = observation_logger.get_observation_by_id(record_id)
    if not observation:
        return jsonify({'error': 'Observation not found'}), 404
    
    observation_logger.delete_observation(record_id)
    
    return jsonify({'message': 'Observation deleted successfully'})

@app.route('/api/object_info', methods=['POST'])
def get_object_info():
    data = request.json
    if not data or 'object_name' not in data:
        return jsonify({'error': 'Object name is required'}), 400
    
    object_name = data['object_name']
    obj = astro_calculator.get_object_by_name(object_name)
    
    if not obj:
        return jsonify({'error': 'Object not found'}), 404
    
    current_time = datetime.utcnow()
    alt, az = astro_calculator.equatorial_to_altaz(obj['ra'], obj['dec'], current_time)
    
    return jsonify({
        'object': {
            'name': obj['name'],
            'ra': obj['ra'],
            'dec': obj['dec'],
            'type': obj['type'],
            'magnitude': obj.get('magnitude'),
            'description': obj.get('description'),
            'altitude': alt,
            'azimuth': az,
            'is_visible': alt > 10
        }
    })

if __name__ == '__main__':
    observation_logger.init_database()
    
    if not os.path.exists('images'):
        os.makedirs('images')
    if not os.path.exists('processed_images'):
        os.makedirs('processed_images')
    
    print("Starting Astropy Telescope Control Server...")
    print(f"Observatory location: {OBSERVATORY_CONFIG['latitude']}°N, {OBSERVATORY_CONFIG['longitude']}°E")
    print(f"Server running on http://localhost:5000")
    
    app.run(debug=True, host='0.0.0.0', port=5000)
