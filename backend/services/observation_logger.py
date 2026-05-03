import sqlite3
import os
import json
from datetime import datetime
from contextlib import contextmanager

class ObservationLogger:
    def __init__(self, config):
        self.db_path = config['path']
        self._init_db_called = False
    
    def init_database(self):
        if self._init_db_called:
            return
        
        self._init_db_called = True
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    target_name TEXT,
                    ra REAL,
                    dec REAL,
                    filter TEXT,
                    exposure_time REAL,
                    original_image_path TEXT,
                    processed_image_path TEXT,
                    notes TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_observations_timestamp 
                ON observations(timestamp)
            ''')
            
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_observations_target 
                ON observations(target_name)
            ''')
            
            conn.commit()
    
    @contextmanager
    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()
    
    def save_observation(self, record):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO observations 
                (timestamp, target_name, ra, dec, filter, exposure_time, 
                 original_image_path, processed_image_path, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                record.get('timestamp'),
                record.get('target_name'),
                record.get('ra'),
                record.get('dec'),
                record.get('filter'),
                record.get('exposure_time'),
                record.get('original_image_path'),
                record.get('processed_image_path'),
                record.get('notes', '')
            ))
            
            conn.commit()
            
            return cursor.lastrowid
    
    def get_observation_by_id(self, record_id):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM observations WHERE id = ?
            ''', (record_id,))
            
            row = cursor.fetchone()
            
            if row:
                return self._row_to_dict(row)
            
            return None
    
    def get_all_observations(self, limit=100, offset=0):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM observations 
                ORDER BY timestamp DESC 
                LIMIT ? OFFSET ?
            ''', (limit, offset))
            
            rows = cursor.fetchall()
            
            return [self._row_to_dict(row) for row in rows]
    
    def get_observations_by_target(self, target_name, limit=100):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM observations 
                WHERE target_name LIKE ?
                ORDER BY timestamp DESC 
                LIMIT ?
            ''', (f'%{target_name}%', limit))
            
            rows = cursor.fetchall()
            
            return [self._row_to_dict(row) for row in rows]
    
    def get_observations_by_date_range(self, start_date, end_date):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM observations 
                WHERE timestamp BETWEEN ? AND ?
                ORDER BY timestamp DESC
            ''', (start_date, end_date))
            
            rows = cursor.fetchall()
            
            return [self._row_to_dict(row) for row in rows]
    
    def update_observation_notes(self, record_id, notes):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                UPDATE observations 
                SET notes = ?
                WHERE id = ?
            ''', (notes, record_id))
            
            conn.commit()
            
            return cursor.rowcount > 0
    
    def delete_observation(self, record_id):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT original_image_path, processed_image_path 
                FROM observations WHERE id = ?
            ''', (record_id,))
            
            row = cursor.fetchone()
            
            if row:
                original_path = row['original_image_path']
                processed_path = row['processed_image_path']
                
                for path in [original_path, processed_path]:
                    if path and os.path.exists(path):
                        try:
                            os.remove(path)
                        except:
                            pass
            
            cursor.execute('''
                DELETE FROM observations WHERE id = ?
            ''', (record_id,))
            
            conn.commit()
            
            return cursor.rowcount > 0
    
    def get_statistics(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('SELECT COUNT(*) FROM observations')
            total_observations = cursor.fetchone()[0]
            
            cursor.execute('''
                SELECT filter, COUNT(*) as count 
                FROM observations 
                GROUP BY filter
            ''')
            filter_stats = {row['filter']: row['count'] for row in cursor.fetchall()}
            
            cursor.execute('''
                SELECT target_name, COUNT(*) as count 
                FROM observations 
                GROUP BY target_name 
                ORDER BY count DESC 
                LIMIT 10
            ''')
            top_targets = [
                {'name': row['target_name'], 'count': row['count']}
                for row in cursor.fetchall()
            ]
            
            cursor.execute('''
                SELECT AVG(exposure_time) as avg_exp,
                       MIN(exposure_time) as min_exp,
                       MAX(exposure_time) as max_exp
                FROM observations
            ''')
            exp_stats = cursor.fetchone()
            
            return {
                'total_observations': total_observations,
                'filter_usage': filter_stats,
                'top_targets': top_targets,
                'exposure_statistics': {
                    'average': exp_stats['avg_exp'],
                    'minimum': exp_stats['min_exp'],
                    'maximum': exp_stats['max_exp']
                } if exp_stats else None
            }
    
    def _row_to_dict(self, row):
        return {
            'id': row['id'],
            'timestamp': row['timestamp'],
            'target_name': row['target_name'],
            'ra': row['ra'],
            'dec': row['dec'],
            'filter': row['filter'],
            'exposure_time': row['exposure_time'],
            'original_image_path': row['original_image_path'],
            'processed_image_path': row['processed_image_path'],
            'notes': row['notes'],
            'created_at': row['created_at']
        }
