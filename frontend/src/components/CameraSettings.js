import React, { useState, useEffect } from 'react';
import {
  Box,
  Grid,
  Card,
  CardContent,
  Typography,
  Button,
  ButtonGroup,
  Slider,
  Chip,
  Divider,
  CircularProgress,
  Alert,
  Paper,
  useTheme,
} from '@mui/material';
import {
  Camera,
  Timer,
  Palette,
  PlayArrow,
  Stop,
} from '@mui/icons-material';
import { cameraApi } from '../services/api';

const FILTER_INFO = {
  U: { name: 'Ultraviolet', color: '#8b5cf6', description: '365nm, for hot stars' },
  B: { name: 'Blue', color: '#3b82f6', description: '445nm, standard blue band' },
  V: { name: 'Visual', color: '#22c55e', description: '551nm, human eye response' },
  R: { name: 'Red', color: '#ef4444', description: '658nm, red sensitive' },
  I: { name: 'Infrared', color: '#a855f7', description: '806nm, near infrared' },
  Luminance: { name: 'Luminance', color: '#ffffff', description: 'Broadband, high SNR' },
  Ha: { name: 'H-alpha', color: '#f97316', description: '656nm, emission nebulae' },
  OIII: { name: 'OIII', color: '#06b6d4', description: '500nm, planetary nebulae' },
  SII: { name: 'SII', color: '#dc2626', description: '672nm, supernova remnants' },
};

function CameraSettings({ telescopeStatus }) {
  const theme = useTheme();
  const [filters, setFilters] = useState([]);
  const [currentFilter, setCurrentFilter] = useState('');
  const [exposureTime, setExposureTime] = useState(5);
  const [minExposure, setMinExposure] = useState(0.1);
  const [maxExposure, setMaxExposure] = useState(3600);
  const [loading, setLoading] = useState(true);
  const [capturing, setCapturing] = useState(false);
  const [message, setMessage] = useState('');
  const [messageType, setMessageType] = useState('info');

  useEffect(() => {
    fetchCameraSettings();
  }, []);

  const fetchCameraSettings = async () => {
    try {
      const [filterRes, exposureRes] = await Promise.all([
        cameraApi.getFilter(),
        cameraApi.getExposure(),
      ]);

      setFilters(filterRes.data.available_filters);
      setCurrentFilter(filterRes.data.current_filter);
      setExposureTime(exposureRes.data.current_exposure);
      setMinExposure(exposureRes.data.min_exposure);
      setMaxExposure(exposureRes.data.max_exposure);
    } catch (error) {
      console.error('Failed to fetch camera settings:', error);
      setMessage('Failed to load camera settings');
      setMessageType('error');
    } finally {
      setLoading(false);
    }
  };

  const handleFilterChange = async (filter) => {
    try {
      setMessage(`Changing filter to ${filter}...`);
      setMessageType('info');
      await cameraApi.setFilter(filter);
      setCurrentFilter(filter);
      setMessage(`Filter changed to ${filter}`);
      setTimeout(() => setMessage(''), 2000);
    } catch (error) {
      setMessage(`Error: ${error.response?.data?.error || error.message}`);
      setMessageType('error');
    }
  };

  const handleExposureChange = async (value) => {
    setExposureTime(value);
  };

  const handleExposureCommit = async () => {
    try {
      setMessage(`Setting exposure to ${exposureTime}s...`);
      setMessageType('info');
      await cameraApi.setExposure(exposureTime);
      setMessage(`Exposure set to ${exposureTime}s`);
      setTimeout(() => setMessage(''), 2000);
    } catch (error) {
      setMessage(`Error: ${error.response?.data?.error || error.message}`);
      setMessageType('error');
    }
  };

  const handleCapture = async () => {
    if (telescopeStatus?.is_slewing) {
      setMessage('Cannot capture while telescope is slewing');
      setMessageType('error');
      setTimeout(() => setMessage(''), 3000);
      return;
    }

    try {
      setCapturing(true);
      setMessage(`Capturing image (${exposureTime}s exposure, ${currentFilter} filter)...`);
      setMessageType('info');
      
      const response = await cameraApi.captureImage();
      
      setMessage(`Image captured successfully! Record ID: ${response.data.record_id}`);
      setMessageType('success');
      setTimeout(() => setMessage(''), 5000);
    } catch (error) {
      setMessage(`Capture failed: ${error.response?.data?.error || error.message}`);
      setMessageType('error');
    } finally {
      setCapturing(false);
    }
  };

  const exposurePresets = [
    { label: '0.1s', value: 0.1 },
    { label: '1s', value: 1 },
    { label: '5s', value: 5 },
    { label: '10s', value: 10 },
    { label: '30s', value: 30 },
    { label: '60s', value: 60 },
    { label: '300s', value: 300 },
  ];

  if (loading) {
    return (
      <Box sx={{ textAlign: 'center', mt: 4 }}>
        <CircularProgress />
        <Typography variant="h6" sx={{ mt: 2 }}>
          Loading camera settings...
        </Typography>
      </Box>
    );
  }

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        <Camera sx={{ verticalAlign: 'middle', mr: 2 }} />
        Camera Settings
      </Typography>

      {message && (
        <Alert severity={messageType} sx={{ mb: 3 }}>
          {capturing ? (
            <Box sx={{ display: 'flex', alignItems: 'center' }}>
              <CircularProgress size={20} sx={{ mr: 2 }} />
              {message}
            </Box>
          ) : (
            message
          )}
        </Alert>
      )}

      <Grid container spacing={3}>
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                <Palette sx={{ verticalAlign: 'middle', mr: 1 }} />
                Filter Selection
              </Typography>
              <Divider sx={{ mb: 2 }} />
              
              <Box sx={{ mb: 2 }}>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Current Filter:
                </Typography>
                <Chip
                  label={currentFilter}
                  color="primary"
                  variant="outlined"
                  sx={{ fontSize: '1.2rem', px: 2 }}
                />
                {FILTER_INFO[currentFilter] && (
                  <Box sx={{ mt: 1 }}>
                    <Typography variant="body1">
                      {FILTER_INFO[currentFilter].name}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      {FILTER_INFO[currentFilter].description}
                    </Typography>
                  </Box>
                )}
              </Box>

              <Divider sx={{ my: 2 }} />

              <Typography variant="body2" color="text.secondary" gutterBottom>
                Available Filters:
              </Typography>
              <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
                {filters.map((filter) => (
                  <Button
                    key={filter}
                    variant={currentFilter === filter ? 'contained' : 'outlined'}
                    size="large"
                    onClick={() => handleFilterChange(filter)}
                    sx={{
                      minWidth: '80px',
                      borderColor: FILTER_INFO[filter]?.color || undefined,
                      backgroundColor:
                        currentFilter === filter
                          ? FILTER_INFO[filter]?.color + '40'
                          : undefined,
                    }}
                  >
                    {filter}
                  </Button>
                ))}
              </Box>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                <Timer sx={{ verticalAlign: 'middle', mr: 1 }} />
                Exposure Time
              </Typography>
              <Divider sx={{ mb: 2 }} />

              <Box sx={{ mb: 3 }}>
                <Typography variant="h3" align="center" gutterBottom>
                  {exposureTime.toFixed(1)}s
                </Typography>
              </Box>

              <Slider
                value={exposureTime}
                onChange={(e, value) => handleExposureChange(value)}
                onChangeCommitted={handleExposureCommit}
                min={minExposure}
                max={maxExposure}
                step={0.1}
                marks={[
                  { value: minExposure, label: `${minExposure}s` },
                  { value: maxExposure / 4, label: `${maxExposure / 4}s` },
                  { value: maxExposure / 2, label: `${maxExposure / 2}s` },
                  { value: maxExposure, label: `${maxExposure}s` },
                ]}
                sx={{ mb: 3 }}
              />

              <Typography variant="body2" color="text.secondary" gutterBottom>
                Quick Presets:
              </Typography>
              <ButtonGroup fullWidth variant="outlined">
                {exposurePresets.map((preset) => (
                  <Button
                    key={preset.label}
                    onClick={() => {
                      handleExposureChange(preset.value);
                      handleExposureCommit();
                    }}
                    variant={exposureTime === preset.value ? 'contained' : 'outlined'}
                  >
                    {preset.label}
                  </Button>
                ))}
              </ButtonGroup>

              <Box sx={{ mt: 2 }}>
                <Typography variant="body2" color="text.secondary">
                  Range: {minExposure}s - {maxExposure}s
                </Typography>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12}>
          <Paper
            sx={{
              p: 4,
              backgroundColor: theme.palette.primary.dark,
              color: theme.palette.primary.contrastText,
            }}
          >
            <Grid container spacing={3} alignItems="center">
              <Grid item xs={12} md={8}>
                <Typography variant="h5" gutterBottom>
                  Capture Image
                </Typography>
                <Typography variant="body1">
                  <strong>Filter:</strong> {currentFilter} ({FILTER_INFO[currentFilter]?.name})
                  {' | '}
                  <strong>Exposure:</strong> {exposureTime}s
                </Typography>
                {telescopeStatus?.current_target && (
                  <Typography variant="body1">
                    <strong>Target:</strong> {telescopeStatus.current_target.name}
                  </Typography>
                )}
                {telescopeStatus?.is_slewing && (
                  <Typography variant="body1" color="error.light" sx={{ mt: 1 }}>
                    ⚠️ Telescope is slewing. Wait for it to stop before capturing.
                  </Typography>
                )}
              </Grid>
              <Grid item xs={12} md={4}>
                <Button
                  variant="contained"
                  color="secondary"
                  size="large"
                  fullWidth
                  startIcon={capturing ? <CircularProgress size={20} /> : <PlayArrow />}
                  onClick={handleCapture}
                  disabled={capturing || telescopeStatus?.is_slewing}
                  sx={{ height: '60px', fontSize: '1.2rem' }}
                >
                  {capturing ? 'Capturing...' : 'Capture Image'}
                </Button>
              </Grid>
            </Grid>
          </Paper>
        </Grid>

        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Filter Information
              </Typography>
              <Divider sx={{ mb: 2 }} />
              <Grid container spacing={2}>
                {Object.entries(FILTER_INFO).map(([key, info]) => (
                  <Grid item xs={6} sm={4} md={3} key={key}>
                    <Box
                      sx={{
                        p: 2,
                        borderRadius: 1,
                        backgroundColor:
                          currentFilter === key
                            ? theme.palette.action.selected
                            : 'transparent',
                        border:
                          currentFilter === key
                            ? `2px solid ${info.color}`
                            : '1px solid',
                        borderColor: theme.palette.divider,
                      }}
                    >
                      <Box
                        sx={{
                          display: 'flex',
                          alignItems: 'center',
                          mb: 1,
                        }}
                      >
                        <Box
                          sx={{
                            width: 20,
                            height: 20,
                            borderRadius: '50%',
                            backgroundColor: info.color,
                            mr: 1,
                          }}
                        />
                        <Typography variant="subtitle1" fontWeight="bold">
                          {key}
                        </Typography>
                      </Box>
                      <Typography variant="body2" color="text.secondary">
                        {info.name}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {info.description}
                      </Typography>
                    </Box>
                  </Grid>
                ))}
              </Grid>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}

export default CameraSettings;
