import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:5000/api';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

export const telescopeApi = {
  getStatus: () => api.get('/status'),
  
  slewToTarget: (data) => api.post('/slew', data),
  
  startTracking: () => api.post('/tracking'),
  
  stopTracking: () => api.delete('/tracking'),
  
  getCelestialObjects: () => api.get('/celestial_objects'),
  
  getObjectInfo: (objectName) => api.post('/object_info', { object_name: objectName }),
};

export const cameraApi = {
  getFilter: () => api.get('/filter'),
  
  setFilter: (filter) => api.post('/filter', { filter }),
  
  getExposure: () => api.get('/exposure'),
  
  setExposure: (exposure) => api.post('/exposure', { exposure }),
  
  captureImage: () => api.post('/capture'),
};

export const observationApi = {
  getObservations: () => api.get('/observations'),
  
  getObservation: (id) => api.get(`/observations/${id}`),
  
  deleteObservation: (id) => api.delete(`/observations/${id}`),
};

export default api;
