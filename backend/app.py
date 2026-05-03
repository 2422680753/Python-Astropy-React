from flask import Flask, jsonify, request
from flask_cors import CORS
import threading
import time
from datetime import datetime
import json
import os
import sqlite3

from config import (
    TELESCOPE_CONFIG, CAMERA_CONFIG, OBSERVATORY_CONFIG, 
    TRACKING_CONFIG, DATABASE_CONFIG, MONITOR_CONFIG,
    RECOVERY_CONFIG, HIGH_PRECISION_CONFIG
)
from services.telescope_control import TelescopeSimulator
from services.astro_calculator import AstroCalculator
from services.tracking_system import TrackingSystem
from services.image_processor import ImageProcessor
from services.observation_logger import ObservationLogger

from services.high_precision_astro import HighPrecisionAstroCalculator
from services.advanced_exposure import AdvancedImageProcessor, ExposureState
from services.system_monitor import SystemMonitor, HardwareStatus, AlertSeverity, MonitorCallback
from services.error_recovery import (
    ErrorRecoveryManager, ErrorCategory, RecoveryAction,
    CircuitBreaker, CircuitBreakerConfig, RetryConfig, with_retry
)

from services.adaptive_calibration import (
    AdaptiveCalibrator, PIDConfig, CalibrationState,
    PIDController
)
from services.network_resilience import (
    NetworkMonitor, NetworkState, NetworkResilientOperation,
    OperationState, ResilientExposureManager, OperationCheckpoint
)
from services.notification_system import (
    NotificationManager, NotificationType, NotificationChannel,
    RetryPolicy, retry_with_notification, get_notification_manager,
    info, success, warning, error, critical
)

app = Flask(__name__)
CORS(app)

telescope = TelescopeSimulator(TELESCOPE_CONFIG)
astro_calculator = AstroCalculator(OBSERVATORY_CONFIG)
tracking_system = TrackingSystem(telescope, astro_calculator, TRACKING_CONFIG)
image_processor = ImageProcessor(CAMERA_CONFIG)
observation_logger = ObservationLogger(DATABASE_CONFIG)

high_precision_astro = HighPrecisionAstroCalculator(OBSERVATORY_CONFIG)
advanced_exposure = AdvancedImageProcessor(CAMERA_CONFIG)
system_monitor = SystemMonitor(MONITOR_CONFIG)
error_recovery = ErrorRecoveryManager()

adaptive_calibrator = AdaptiveCalibrator(
    location=OBSERVATORY_CONFIG,
    pid_config=PIDConfig(
        kp=0.5,
        ki=0.1,
        kd=0.05
    )
)

network_monitor = NetworkMonitor(
    check_interval=2.0,
    ping_target='8.8.8.8'
)

notification_manager = get_notification_manager()

is_tracking = False
current_target = None
current_filter = CAMERA_CONFIG["default_filter"]
current_exposure = CAMERA_CONFIG["default_exposure"]

def on_alert_callback(alert):
    print(f"[{alert.severity.value.upper()}] {alert.component}: {alert.message}")

def on_network_state_change(old_state: NetworkState, new_state: NetworkState):
    if old_state == NetworkState.CONNECTED and new_state == NetworkState.DISCONNECTED:
        warning(
            "Network Disconnected",
            "Network connection lost. Operations will pause and checkpoint will be saved.",
            metadata={'old_state': old_state.value, 'new_state': new_state.value}
        )
        if advanced_exposure.get_status().get('state') == ExposureState.EXPOSING:
            advanced_exposure.pause_exposure()
    elif old_state == NetworkState.DISCONNECTED and new_state == NetworkState.CONNECTED:
        success(
            "Network Restored",
            "Network connection restored. Operations will resume automatically.",
            metadata={'old_state': old_state.value, 'new_state': new_state.value}
        )
        if advanced_exposure.get_status().get('state') == ExposureState.PAUSED:
            advanced_exposure.resume_exposure()

system_monitor.add_callback(MonitorCallback(
    name='print_alerts',
    callback=on_alert_callback,
    severity=AlertSeverity.WARNING
))

network_monitor.add_state_callback(on_network_state_change)

system_monitor.start()
network_monitor.start()

@app.route('/api/status', methods=['GET'])
def get_status():
    global is_tracking, current_target, current_filter, current_exposure
    
    ra, dec = telescope.get_current_position()
    
    exposure_status = advanced_exposure.get_status()
    
    network_status = network_monitor.get_status()
    
    calibration_status = adaptive_calibrator.get_status_dict()
    
    notification_status = notification_manager.get_status()
    
    return jsonify({
        'telescope_position': {'ra': ra, 'dec': dec},
        'is_slewing': telescope.is_slewing(),
        'is_tracking': is_tracking,
        'current_target': current_target,
        'current_filter': current_filter,
        'current_exposure': current_exposure,
        'available_filters': CAMERA_CONFIG["available_filters"],
        'exposure_sequence': exposure_status.get('sequence'),
        'network_status': network_status,
        'calibration_status': calibration_status,
        'notification_status': notification_status,
        'timestamp': datetime.now().isoformat()
    })

@app.route('/api/celestial_objects', methods=['GET'])
def get_celestial_objects():
    objects = high_precision_astro.get_common_celestial_objects() if hasattr(high_precision_astro, 'get_common_celestial_objects') else astro_calculator.get_common_celestial_objects()
    current_time = datetime.utcnow()
    
    for obj in objects:
        try:
            alt, az = high_precision_astro.equatorial_to_altaz_high_precision(obj['ra'], obj['dec'], current_time)
        except:
            alt, az = astro_calculator.equatorial_to_altaz(obj['ra'], obj['dec'], current_time)
        obj['altitude'] = alt
        obj['azimuth'] = az
        obj['is_visible'] = alt > 10
    
    return jsonify({'objects': objects})

@app.route('/api/slew', methods=['POST'])
@retry_with_notification(
    max_attempts=3,
    initial_delay=1.0,
    backoff_multiplier=2.0,
    notification_manager=notification_manager,
    operation_name='Telescope Slew'
)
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
    
    try:
        corrected_ra, corrected_dec = high_precision_astro.apply_pointing_model_correction(ra, dec)
        adaptive_correction = adaptive_calibrator.get_predicted_correction(ra, dec)
        if adaptive_correction:
            corrected_ra += adaptive_correction.get('ra_correction_arcsec', 0) / 3600.0
            corrected_dec += adaptive_correction.get('dec_correction_arcsec', 0) / 3600.0
    except:
        corrected_ra, corrected_dec = ra, dec
    
    if tracking_system.is_tracking():
        tracking_system.stop_tracking()
        global is_tracking
        is_tracking = False
    
    telescope.slew_to(corrected_ra, corrected_dec)
    
    if target_name:
        current_target = {'name': target_name, 'ra': ra, 'dec': dec}
    else:
        current_target = {'name': f'RA: {ra:.2f}, Dec: {dec:.2f}', 'ra': ra, 'dec': dec}
    
    system_monitor.update_component('telescope_mount', {
        'ra_position': corrected_ra,
        'dec_position': corrected_dec,
        'is_slewing': True,
    })
    
    info(
        "Telescope Slewing",
        f"Slewing to {current_target['name']} (RA: {ra:.4f}h, Dec: {dec:.4f}°)",
        metadata={'target': current_target, 'corrected_ra': corrected_ra, 'corrected_dec': corrected_dec}
    )
    
    return jsonify({
        'message': 'Slewing to target',
        'target': current_target,
        'is_slewing': True,
        'corrected_position': {'ra': corrected_ra, 'dec': corrected_dec}
    })

@app.route('/api/tracking', methods=['POST', 'DELETE'])
def tracking_control():
    global is_tracking, current_target
    
    if request.method == 'POST':
        if current_target is None:
            return jsonify({'error': 'No target selected. Please slew to a target first.'}), 400
        
        if is_tracking:
            return jsonify({'message': 'Tracking is already active'}), 200
        
        try:
            tracking_rates = high_precision_astro.calculate_tracking_rates_high_precision(
                current_target['ra'], current_target['dec']
            )
            system_monitor.update_component('telescope_mount', {
                'is_tracking': True,
                'tracking_rate_ra': tracking_rates.get('ra_rate_arcsec_per_sec'),
                'tracking_rate_dec': tracking_rates.get('dec_rate_arcsec_per_sec'),
            })
            
            adaptive_calibrator.start_tracking(current_target['ra'], current_target['dec'])
            
        except Exception as e:
            error_recovery.record_error(
                message=f'Tracking rate calculation error: {e}',
                component='tracking_system',
                category=ErrorCategory.SOFTWARE
            )
        
        tracking_system.start_tracking(current_target['ra'], current_target['dec'])
        is_tracking = True
        
        info(
            "Tracking Started",
            f"Started tracking {current_target['name']} with adaptive calibration",
            metadata={'target': current_target}
        )
        
        return jsonify({
            'message': 'Tracking started',
            'target': current_target
        })
    
    elif request.method == 'DELETE':
        if not is_tracking:
            return jsonify({'message': 'Tracking is not active'}), 200
        
        tracking_system.stop_tracking()
        is_tracking = False
        
        adaptive_calibrator.stop_tracking()
        
        system_monitor.update_component('telescope_mount', {
            'is_tracking': False,
        })
        
        info(
            "Tracking Stopped",
            "Tracking and adaptive calibration stopped",
            metadata={}
        )
        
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
        
        system_monitor.update_component('filter_wheel', {
            'current_filter': new_filter,
        })
        
        info(
            "Filter Changed",
            f"Filter wheel moved to {new_filter}",
            metadata={'new_filter': new_filter}
        )
        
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
@retry_with_notification(
    max_attempts=3,
    initial_delay=2.0,
    backoff_multiplier=2.0,
    notification_manager=notification_manager,
    operation_name='Image Capture'
)
def capture_image():
    global current_filter, current_exposure, current_target
    
    if telescope.is_slewing():
        return jsonify({'error': 'Cannot capture while slewing'}), 400
    
    system_monitor.update_component('camera', {'is_capturing': True})
    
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
        
        system_monitor.update_component('camera', {'is_capturing': False})
        
        success(
            "Image Captured",
            f"Successfully captured {current_exposure}s exposure with {current_filter} filter",
            metadata={'record_id': record_id, 'exposure': current_exposure, 'filter': current_filter}
        )
        
        return jsonify({
            'message': 'Image captured and processed successfully',
            'record_id': record_id,
            'record': record
        })
        
    except Exception as e:
        system_monitor.update_component('camera', {
            'is_capturing': False,
        }, status=HardwareStatus.ERROR, error_message=str(e))
        
        error_recovery.record_error(
            message=f'Image capture failed: {e}',
            component='camera',
            category=ErrorCategory.HARDWARE,
            exception=e
        )
        
        error(
            "Image Capture Failed",
            f"Failed to capture image: {str(e)}",
            metadata={'error': str(e)}
        )
        
        raise e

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
    
    info(
        "Observation Deleted",
        f"Deleted observation record #{record_id}",
        metadata={'record_id': record_id}
    )
    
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
    
    try:
        position_info = high_precision_astro.get_full_position_info(obj['ra'], obj['dec'])
        return jsonify(position_info)
    except Exception as e:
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

@app.route('/api/high_precision/calculate', methods=['POST'])
def high_precision_calculate():
    data = request.json
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    ra = data.get('ra')
    dec = data.get('dec')
    operation = data.get('operation', 'full')
    
    if ra is None or dec is None:
        return jsonify({'error': 'RA and Dec are required'}), 400
    
    try:
        if operation == 'full':
            result = high_precision_astro.get_full_position_info(ra, dec)
        elif operation == 'altaz':
            alt, az = high_precision_astro.equatorial_to_altaz_high_precision(ra, dec)
            result = {'altitude': alt, 'azimuth': az}
        elif operation == 'tracking_rates':
            result = high_precision_astro.calculate_tracking_rates_high_precision(ra, dec)
        elif operation == 'pointing_correction':
            corrected_ra, corrected_dec = high_precision_astro.apply_pointing_model_correction(ra, dec)
            result = {
                'corrected_ra': corrected_ra,
                'corrected_dec': corrected_dec,
                'original_ra': ra,
                'original_dec': dec
            }
        elif operation == 'validate':
            measured_ra = data.get('measured_ra')
            measured_dec = data.get('measured_dec')
            if measured_ra is not None and measured_dec is not None:
                result = high_precision_astro.validate_pointing_accuracy(
                    ra, dec, measured_ra, measured_dec
                )
            else:
                return jsonify({'error': 'measured_ra and measured_dec required for validation'}), 400
        else:
            return jsonify({'error': f'Unknown operation: {operation}'}), 400
        
        return jsonify(result)
        
    except Exception as e:
        error_recovery.record_error(
            message=f'High precision calculation error: {e}',
            component='astro_calculator',
            category=ErrorCategory.SOFTWARE,
            exception=e
        )
        return jsonify({'error': str(e)}), 500

@app.route('/api/exposure_sequence/start', methods=['POST'])
@retry_with_notification(
    max_attempts=3,
    initial_delay=2.0,
    backoff_multiplier=2.0,
    notification_manager=notification_manager,
    operation_name='Exposure Sequence'
)
def start_exposure_sequence():
    global current_filter, current_target
    
    data = request.json
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    total_exposure = data.get('total_exposure_seconds', current_exposure)
    frame_exposure = data.get('frame_exposure_seconds', CAMERA_CONFIG.get('default_frame_exposure', 30.0))
    filter_name = data.get('filter_name', current_filter)
    target_name = data.get('target_name', current_target['name'] if current_target else 'Unknown')
    
    if telescope.is_slewing():
        return jsonify({'error': 'Cannot start exposure sequence while slewing'}), 400
    
    try:
        sequence_id = advanced_exposure.start_exposure_sequence(
            total_exposure_seconds=total_exposure,
            frame_exposure_seconds=frame_exposure,
            filter_name=filter_name,
            target_name=target_name
        )
        
        system_monitor.update_component('camera', {
            'is_capturing': True,
            'sequence_id': sequence_id,
            'total_exposure': total_exposure,
            'frame_exposure': frame_exposure,
        })
        
        info(
            "Exposure Sequence Started",
            f"Started {total_exposure}s exposure sequence (frame: {frame_exposure}s) with {filter_name} filter",
            metadata={'sequence_id': sequence_id, 'total_exposure': total_exposure, 'frame_exposure': frame_exposure}
        )
        
        return jsonify({
            'message': 'Exposure sequence started',
            'sequence_id': sequence_id
        })
        
    except Exception as e:
        error(
            "Exposure Sequence Failed",
            f"Failed to start exposure sequence: {str(e)}",
            metadata={'error': str(e)}
        )
        raise e

@app.route('/api/exposure_sequence/status', methods=['GET'])
def get_exposure_sequence_status():
    status = advanced_exposure.get_status()
    return jsonify(status)

@app.route('/api/exposure_sequence/pause', methods=['POST'])
def pause_exposure_sequence():
    result = advanced_exposure.pause_exposure()
    if result:
        warning(
            "Exposure Paused",
            "Exposure sequence paused manually. Checkpoint saved.",
            metadata={}
        )
        return jsonify({'message': 'Exposure sequence paused'})
    return jsonify({'error': 'No exposure sequence active'}), 400

@app.route('/api/exposure_sequence/resume', methods=['POST'])
def resume_exposure_sequence():
    result = advanced_exposure.resume_exposure()
    if result:
        info(
            "Exposure Resumed",
            "Exposure sequence resumed from checkpoint",
            metadata={}
        )
        return jsonify({'message': 'Exposure sequence resumed'})
    return jsonify({'error': 'No paused exposure sequence'}), 400

@app.route('/api/exposure_sequence/abort', methods=['POST'])
def abort_exposure_sequence():
    result = advanced_exposure.abort_exposure()
    system_monitor.update_component('camera', {'is_capturing': False})
    
    warning(
        "Exposure Aborted",
        "Exposure sequence aborted by user",
        metadata={}
    )
    
    return jsonify({'message': 'Exposure sequence aborted'})

@app.route('/api/exposure_sequence/checkpoints', methods=['GET'])
def get_checkpoints():
    checkpoints = advanced_exposure.get_available_checkpoints()
    return jsonify({'checkpoints': checkpoints})

@app.route('/api/exposure_sequence/resume/<sequence_id>', methods=['POST'])
def resume_from_checkpoint(sequence_id):
    result = advanced_exposure.resume_from_checkpoint(sequence_id)
    if result:
        success(
            "Checkpoint Restored",
            f"Resumed from checkpoint: {sequence_id}",
            metadata={'sequence_id': sequence_id}
        )
        return jsonify({'message': f'Resumed from checkpoint: {sequence_id}'})
    return jsonify({'error': 'Checkpoint not found or cannot resume'}), 400

@app.route('/api/monitor/status', methods=['GET'])
def get_monitor_status():
    status = system_monitor.get_status_dict()
    return jsonify(status)

@app.route('/api/monitor/components/<component_name>', methods=['GET'])
def get_component_status(component_name):
    comp = system_monitor.get_component_status(component_name)
    if comp is None:
        return jsonify({'error': 'Component not found'}), 404
    
    return jsonify({
        'name': comp.name,
        'status': comp.status.value,
        'last_update': comp.last_update.isoformat(),
        'metrics': comp.metrics,
        'error_message': comp.error_message
    })

@app.route('/api/monitor/alerts', methods=['GET'])
def get_alerts():
    include_resolved = request.args.get('include_resolved', 'false').lower() == 'true'
    limit = int(request.args.get('limit', 50))
    
    alerts = system_monitor.get_alerts(
        include_resolved=include_resolved,
        limit=limit
    )
    
    return jsonify({
        'alerts': [
            {
                'alert_id': a.alert_id,
                'severity': a.severity.value,
                'component': a.component,
                'message': a.message,
                'timestamp': a.timestamp.isoformat(),
                'acknowledged': a.acknowledged,
                'resolved': a.resolved,
                'resolved_timestamp': a.resolved_timestamp.isoformat() if a.resolved_timestamp else None
            }
            for a in alerts
        ]
    })

@app.route('/api/monitor/alerts/<alert_id>/acknowledge', methods=['POST'])
def acknowledge_alert(alert_id):
    result = system_monitor.acknowledge_alert(alert_id)
    if result:
        return jsonify({'message': 'Alert acknowledged'})
    return jsonify({'error': 'Alert not found'}), 404

@app.route('/api/monitor/alerts/<alert_id>/resolve', methods=['POST'])
def resolve_alert(alert_id):
    result = system_monitor.resolve_alert(alert_id)
    if result:
        return jsonify({'message': 'Alert resolved'})
    return jsonify({'error': 'Alert not found'}), 404

@app.route('/api/monitor/metrics/<component_name>', methods=['GET'])
def get_metrics_history(component_name):
    samples = int(request.args.get('samples', 100))
    history = system_monitor.get_metrics_history(component_name, samples)
    return jsonify({'metrics': history})

@app.route('/api/recovery/status', methods=['GET'])
def get_recovery_status():
    stats = error_recovery.get_error_statistics()
    recent_errors = error_recovery.get_recent_errors(limit=20)
    
    return jsonify({
        'statistics': stats,
        'recent_errors': [
            {
                'error_id': e.error_id,
                'category': e.category.value,
                'message': e.message,
                'component': e.component,
                'timestamp': e.timestamp.isoformat(),
                'recovery_attempted': e.recovery_attempted,
                'resolved': e.resolved
            }
            for e in recent_errors
        ]
    })

@app.route('/api/health', methods=['GET'])
def health_check():
    health = system_monitor.get_system_health()
    
    return jsonify({
        'status': health.overall_status.value,
        'uptime_seconds': health.uptime_seconds,
        'component_count': len(health.components),
        'timestamp': health.timestamp.isoformat(),
        'healthy': health.overall_status == HardwareStatus.ONLINE
    })

@app.route('/api/pointing_model', methods=['GET', 'POST'])
def pointing_model():
    if request.method == 'GET':
        model = high_precision_astro._pointing_model
        return jsonify({
            'coefficients': {k: float(v.to(u.arcsec).value) for k, v in model.items()}
        })
    
    elif request.method == 'POST':
        data = request.json
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        coefficients = data.get('coefficients', {})
        high_precision_astro.set_pointing_model(coefficients)
        
        info(
            "Pointing Model Updated",
            "Pointing model coefficients updated by user",
            metadata={'coefficients': coefficients}
        )
        
        return jsonify({'message': 'Pointing model updated'})

@app.route('/api/pointing/statistics', methods=['GET'])
def get_pointing_statistics():
    stats = high_precision_astro.get_pointing_statistics()
    if stats is None:
        return jsonify({'message': 'No pointing error data available'})
    return jsonify(stats)

@app.route('/api/pointing/record', methods=['POST'])
def record_pointing_error():
    data = request.json
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    required = ['requested_ra', 'requested_dec', 'actual_ra', 'actual_dec']
    if not all(k in data for k in required):
        return jsonify({'error': 'Missing required fields'}), 400
    
    high_precision_astro.record_pointing_error(
        data['requested_ra'],
        data['requested_dec'],
        data['actual_ra'],
        data['actual_dec']
    )
    
    return jsonify({'message': 'Pointing error recorded'})

@app.route('/api/adaptive_calibration/status', methods=['GET'])
def get_adaptive_calibration_status():
    status = adaptive_calibrator.get_status_dict()
    return jsonify(status)

@app.route('/api/adaptive_calibration/feedback', methods=['POST'])
def update_calibration_feedback():
    data = request.json
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    actual_ra = data.get('actual_ra')
    actual_dec = data.get('actual_dec')
    temperature = data.get('temperature')
    altitude = data.get('altitude')
    
    if actual_ra is None or actual_dec is None:
        return jsonify({'error': 'actual_ra and actual_dec are required'}), 400
    
    correction = adaptive_calibrator.update_position_feedback(
        actual_ra=actual_ra,
        actual_dec=actual_dec,
        temperature=temperature,
        altitude=altitude
    )
    
    return jsonify({
        'message': 'Position feedback received',
        'correction': correction
    })

@app.route('/api/adaptive_calibration/pid', methods=['GET', 'POST'])
def pid_parameters():
    if request.method == 'GET':
        pid = adaptive_calibrator._pid_ra
        return jsonify({
            'kp': pid._kp,
            'ki': pid._ki,
            'kd': pid._kd,
            'output_limit': pid._output_limit,
            'integral_limit': pid._integral_limit
        })
    
    elif request.method == 'POST':
        data = request.json
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        kp = data.get('kp')
        ki = data.get('ki')
        kd = data.get('kd')
        
        adaptive_calibrator.set_pid_parameters(kp=kp, ki=ki, kd=kd)
        
        info(
            "PID Parameters Updated",
            f"PID parameters: Kp={kp}, Ki={ki}, Kd={kd}",
            metadata={'kp': kp, 'ki': ki, 'kd': kd}
        )
        
        return jsonify({'message': 'PID parameters updated'})

@app.route('/api/adaptive_calibration/reset', methods=['POST'])
def reset_calibration():
    adaptive_calibrator.reset()
    warning(
        "Calibration Reset",
        "Adaptive calibration model and PID controller reset",
        metadata={}
    )
    return jsonify({'message': 'Calibration reset'})

@app.route('/api/adaptive_calibration/model', methods=['GET'])
def get_calibration_model():
    model = adaptive_calibrator.get_model_info()
    return jsonify(model)

@app.route('/api/network/status', methods=['GET'])
def get_network_status():
    status = network_monitor.get_status()
    return jsonify(status)

@app.route('/api/network/force_check', methods=['POST'])
def force_network_check():
    result = network_monitor.force_check()
    return jsonify({
        'is_connected': result,
        'message': 'Network check completed'
    })

@app.route('/api/network/stats', methods=['GET'])
def get_network_stats():
    stats = network_monitor.get_stats()
    return jsonify(stats)

@app.route('/api/notifications', methods=['GET'])
def get_notifications():
    notification_type = request.args.get('type')
    unread_only = request.args.get('unread_only', 'false').lower() == 'true'
    limit = int(request.args.get('limit', 100))
    
    if notification_type:
        try:
            from services.notification_system import NotificationType
            nt = NotificationType(notification_type.lower())
        except ValueError:
            nt = None
    else:
        nt = None
    
    notifications = notification_manager.get_notifications(
        notification_type=nt,
        unread_only=unread_only,
        limit=limit
    )
    
    return jsonify({
        'notifications': [
            {
                'notification_id': n.notification_id,
                'type': n.type.value,
                'title': n.title,
                'message': n.message,
                'timestamp': n.timestamp.isoformat(),
                'read': n.read,
                'acknowledged': n.acknowledged,
                'metadata': n.metadata,
                'retry_count': n.retry_count
            }
            for n in notifications
        ]
    })

@app.route('/api/notifications/<notification_id>/read', methods=['POST'])
def mark_notification_read(notification_id):
    result = notification_manager.mark_as_read(notification_id)
    if result:
        return jsonify({'message': 'Notification marked as read'})
    return jsonify({'error': 'Notification not found'}), 404

@app.route('/api/notifications/<notification_id>/acknowledge', methods=['POST'])
def acknowledge_notification(notification_id):
    result = notification_manager.mark_as_acknowledged(notification_id)
    if result:
        return jsonify({'message': 'Notification acknowledged'})
    return jsonify({'error': 'Notification not found'}), 404

@app.route('/api/notifications/status', methods=['GET'])
def get_notification_status():
    status = notification_manager.get_status()
    return jsonify(status)

@app.route('/api/test/retry', methods=['POST'])
def test_retry():
    from services.notification_system import NotificationManager, retry_with_notification
    import random
    
    call_count = [0]
    
    @retry_with_notification(
        max_attempts=3,
        initial_delay=1.0,
        backoff_multiplier=2.0,
        notification_manager=notification_manager,
        operation_name='Test Operation'
    )
    def flaky_operation():
        call_count[0] += 1
        if call_count[0] < 3:
            raise Exception(f"Simulated error (attempt {call_count[0]})")
        return f"Success after {call_count[0]} attempts"
    
    try:
        result = flaky_operation()
        return jsonify({
            'success': True,
            'result': result,
            'call_count': call_count[0]
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'call_count': call_count[0]
        })

@app.route('/api/test/notification', methods=['POST'])
def test_notification():
    data = request.json or {}
    notification_type = data.get('type', 'info')
    title = data.get('title', 'Test Notification')
    message = data.get('message', 'This is a test notification')
    
    type_map = {
        'info': NotificationType.INFO,
        'success': NotificationType.SUCCESS,
        'warning': NotificationType.WARNING,
        'error': NotificationType.ERROR,
        'critical': NotificationType.CRITICAL
    }
    
    nt = type_map.get(notification_type.lower(), NotificationType.INFO)
    
    notification = notification_manager.notify(
        notification_type=nt,
        title=title,
        message=message
    )
    
    return jsonify({
        'success': True,
        'notification_id': notification.notification_id,
        'type': notification.type.value
    })

@app.after_request
def after_request(response):
    return response

@app.errorhandler(Exception)
def handle_exception(e):
    error(
        "Unhandled Exception",
        f"Unhandled exception in API: {str(e)}",
        metadata={'error': str(e), 'endpoint': request.endpoint}
    )
    return jsonify({'error': 'Internal server error', 'message': str(e)}), 500

if __name__ == '__main__':
    observation_logger.init_database()
    
    for d in ['images', 'processed_images', 'checkpoints', 'temp_frames', 'notifications']:
        if not os.path.exists(d):
            os.makedirs(d)
    
    info(
        "Server Starting",
        "High Precision Astropy Telescope Control Server is starting...",
        metadata={}
    )
    
    print("="*70)
    print("  High Precision Astropy Telescope Control Server")
    print("="*70)
    print(f"  Observatory: {OBSERVATORY_CONFIG['latitude']}°N, {OBSERVATORY_CONFIG['longitude']}°E")
    print(f"  Features Enabled:")
    print(f"    - High Precision Coordinate Calculation")
    print(f"    - Atmospheric Refraction Correction")
    print(f"    - Pointing Model Correction")
    print(f"    - Advanced Exposure (Breakpoint Resume)")
    print(f"    - System Health Monitoring")
    print(f"    - Error Recovery & Circuit Breakers")
    print(f"    - Adaptive Calibration with PID Controller <-- NEW")
    print(f"    - Network Resilience with Auto-Resume <-- NEW")
    print(f"    - Automatic Retry (3 attempts) <-- NEW")
    print(f"    - User Notification System <-- NEW")
    print(f"  Server: http://localhost:5000")
    print("="*70)
    print("  New API Endpoints:")
    print("    GET/POST  /api/adaptive_calibration/*    - Adaptive calibration control")
    print("    GET       /api/network/*                 - Network status & control")
    print("    GET/POST  /api/notifications/*           - Notification system")
    print("    POST      /api/test/retry                - Test retry mechanism")
    print("    POST      /api/test/notification         - Test notification system")
    print("="*70)
    
    try:
        app.run(debug=True, host='0.0.0.0', port=5000, threaded=True)
    finally:
        critical(
            "Server Stopped",
            "Telescope control server has stopped",
            metadata={}
        )
        system_monitor.stop()
        network_monitor.stop()
