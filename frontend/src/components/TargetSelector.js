import React, { useState, useEffect } from 'react';
import {
  Box,
  Grid,
  Card,
  CardContent,
  CardActions,
  Typography,
  Button,
  TextField,
  Chip,
  Divider,
  CircularProgress,
  Paper,
  Tabs,
  Tab,
  useTheme,
  Alert,
} from '@mui/material';
import {
  Navigation,
  Search,
  Star,
  Visibility,
  VisibilityOff,
} from '@mui/icons-material';
import { telescopeApi } from '../services/api';

function TargetSelector({ telescopeStatus }) {
  const theme = useTheme();
  const [objects, setObjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [slewing, setSlewing] = useState(false);
  const [selectedObject, setSelectedObject] = useState(null);
  const [objectInfo, setObjectInfo] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [customRA, setCustomRA] = useState('');
  const [customDec, setCustomDec] = useState('');
  const [message, setMessage] = useState('');
  const [tabValue, setTabValue] = useState(0);

  useEffect(() => {
    fetchObjects();
  }, []);

  useEffect(() => {
    if (telescopeStatus) {
      setSlewing(telescopeStatus.is_slewing);
    }
  }, [telescopeStatus]);

  const fetchObjects = async () => {
    try {
      const response = await telescopeApi.getCelestialObjects();
      setObjects(response.data.objects);
    } catch (error) {
      console.error('Failed to fetch objects:', error);
      setMessage('Failed to load celestial objects');
    } finally {
      setLoading(false);
    }
  };

  const handleSelectObject = async (obj) => {
    setSelectedObject(obj);
    try {
      const response = await telescopeApi.getObjectInfo(obj.name);
      setObjectInfo(response.data.object);
    } catch (error) {
      console.error('Failed to get object info:', error);
      setObjectInfo(null);
    }
  };

  const handleSlewToObject = async (obj) => {
    setMessage(`Slewing to ${obj.name}...`);
    try {
      await telescopeApi.slewToTarget({
        target_name: obj.name,
        ra: obj.ra,
        dec: obj.dec,
      });
      setMessage(`Telescope is slewing to ${obj.name}`);
      setTimeout(() => setMessage(''), 3000);
    } catch (error) {
      setMessage(`Error: ${error.response?.data?.error || error.message}`);
      setTimeout(() => setMessage(''), 5000);
    }
  };

  const handleSlewToCustom = async () => {
    const ra = parseFloat(customRA);
    const dec = parseFloat(customDec);

    if (isNaN(ra) || isNaN(dec)) {
      setMessage('Please enter valid RA and Dec values');
      setTimeout(() => setMessage(''), 3000);
      return;
    }

    if (ra < 0 || ra > 24) {
      setMessage('RA must be between 0 and 24 hours');
      setTimeout(() => setMessage(''), 3000);
      return;
    }

    if (dec < -90 || dec > 90) {
      setMessage('Dec must be between -90 and 90 degrees');
      setTimeout(() => setMessage(''), 3000);
      return;
    }

    setMessage(`Slewing to RA: ${ra}h, Dec: ${dec}°...`);
    try {
      await telescopeApi.slewToTarget({
        target_name: `Custom (RA: ${ra}, Dec: ${dec})`,
        ra: ra,
        dec: dec,
      });
      setMessage('Telescope is slewing to custom coordinates');
      setTimeout(() => setMessage(''), 3000);
    } catch (error) {
      setMessage(`Error: ${error.response?.data?.error || error.message}`);
      setTimeout(() => setMessage(''), 5000);
    }
  };

  const filteredObjects = objects.filter((obj) =>
    obj.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
    obj.type.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const getObjectTypeColor = (type) => {
    switch (type) {
      case 'Galaxy':
        return 'primary';
      case 'Nebula':
        return 'secondary';
      case 'Star Cluster':
        return 'success';
      default:
        return 'default';
    }
  };

  if (loading) {
    return (
      <Box sx={{ textAlign: 'center', mt: 4 }}>
        <CircularProgress />
        <Typography variant="h6" sx={{ mt: 2 }}>
          Loading celestial objects...
        </Typography>
      </Box>
    );
  }

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Target Selection
      </Typography>

      {message && (
        <Alert severity="info" sx={{ mb: 2 }}>
          {message}
        </Alert>
      )}

      <Paper sx={{ mb: 3 }}>
        <Tabs
          value={tabValue}
          onChange={(e, newValue) => setTabValue(newValue)}
          sx={{ borderBottom: 1, borderColor: 'divider' }}
        >
          <Tab label="Celestial Objects" />
          <Tab label="Custom Coordinates" />
        </Tabs>

        {tabValue === 0 && (
          <Box sx={{ p: 3 }}>
            <TextField
              fullWidth
              variant="outlined"
              placeholder="Search objects by name or type..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              InputProps={{
                startAdornment: <Search sx={{ mr: 1, color: 'text.secondary' }} />,
              }}
              sx={{ mb: 3 }}
            />

            <Grid container spacing={3}>
              <Grid item xs={12} md={8}>
                <Grid container spacing={2}>
                  {filteredObjects.map((obj) => (
                    <Grid item xs={12} sm={6} key={obj.name}>
                      <Card
                        sx={{
                          cursor: 'pointer',
                          border: selectedObject?.name === obj.name ? 2 : 0,
                          borderColor: theme.palette.primary.main,
                          '&:hover': {
                            backgroundColor: theme.palette.action.hover,
                          },
                        }}
                        onClick={() => handleSelectObject(obj)}
                      >
                        <CardContent>
                          <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                            <Box>
                              <Typography variant="h6" gutterBottom>
                                <Star sx={{ verticalAlign: 'middle', mr: 1, fontSize: '1.1rem' }} />
                                {obj.name}
                              </Typography>
                              <Chip
                                label={obj.type}
                                size="small"
                                color={getObjectTypeColor(obj.type)}
                                sx={{ mr: 1 }}
                              />
                              {obj.magnitude && (
                                <Chip
                                  label={`Mag: ${obj.magnitude}`}
                                  size="small"
                                  variant="outlined"
                                />
                              )}
                            </Box>
                            <Chip
                              icon={obj.is_visible ? <Visibility /> : <VisibilityOff />}
                              label={obj.is_visible ? 'Visible' : 'Below Horizon'}
                              color={obj.is_visible ? 'success' : 'default'}
                              size="small"
                            />
                          </Box>
                          <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>
                            RA: {obj.ra.toFixed(4)}h | Dec: {obj.dec.toFixed(4)}°
                          </Typography>
                          {obj.altitude !== undefined && (
                            <Typography variant="body2" color="text.secondary">
                              Alt: {obj.altitude.toFixed(1)}° | Az: {obj.azimuth.toFixed(1)}°
                            </Typography>
                          )}
                        </CardContent>
                        <CardActions sx={{ justifyContent: 'flex-end' }}>
                          <Button
                            variant="contained"
                            size="small"
                            startIcon={<Navigation />}
                            onClick={(e) => {
                              e.stopPropagation();
                              handleSlewToObject(obj);
                            }}
                            disabled={slewing}
                          >
                            Go To
                          </Button>
                        </CardActions>
                      </Card>
                    </Grid>
                  ))}
                </Grid>
              </Grid>

              <Grid item xs={12} md={4}>
                <Card>
                  <CardContent>
                    <Typography variant="h6" gutterBottom>
                      Object Details
                    </Typography>
                    <Divider sx={{ mb: 2 }} />
                    {objectInfo ? (
                      <Box>
                        <Typography variant="h5" gutterBottom>
                          {objectInfo.name}
                        </Typography>
                        <Chip
                          label={objectInfo.type}
                          color={getObjectTypeColor(objectInfo.type)}
                          sx={{ mb: 2 }}
                        />
                        {objectInfo.magnitude && (
                          <Typography variant="body1" gutterBottom>
                            <strong>Magnitude:</strong> {objectInfo.magnitude}
                          </Typography>
                        )}
                        <Typography variant="body1" gutterBottom>
                          <strong>RA:</strong> {objectInfo.ra.toFixed(4)} hours
                        </Typography>
                        <Typography variant="body1" gutterBottom>
                          <strong>Dec:</strong> {objectInfo.dec.toFixed(4)}°
                        </Typography>
                        <Typography variant="body1" gutterBottom>
                          <strong>Altitude:</strong> {objectInfo.altitude?.toFixed(1)}°
                        </Typography>
                        <Typography variant="body1" gutterBottom>
                          <strong>Azimuth:</strong> {objectInfo.azimuth?.toFixed(1)}°
                        </Typography>
                        <Typography variant="body1" gutterBottom>
                          <strong>Status:</strong>{' '}
                          <Chip
                            label={objectInfo.is_visible ? 'Visible' : 'Below Horizon'}
                            color={objectInfo.is_visible ? 'success' : 'default'}
                            size="small"
                          />
                        </Typography>
                        {objectInfo.description && (
                          <Box sx={{ mt: 2 }}>
                            <Typography variant="body2" color="text.secondary">
                              {objectInfo.description}
                            </Typography>
                          </Box>
                        )}
                        <Button
                          variant="contained"
                          fullWidth
                          startIcon={<Navigation />}
                          onClick={() => handleSlewToObject(objectInfo)}
                          disabled={slewing}
                          sx={{ mt: 3 }}
                        >
                          Slew Telescope to Target
                        </Button>
                      </Box>
                    ) : (
                      <Box sx={{ textAlign: 'center', py: 4 }}>
                        <Typography variant="body1" color="text.secondary">
                          Select an object to view details
                        </Typography>
                      </Box>
                    )}
                  </CardContent>
                </Card>
              </Grid>
            </Grid>
          </Box>
        )}

        {tabValue === 1 && (
          <Box sx={{ p: 3 }}>
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>
                  Enter Custom Coordinates
                </Typography>
                <Divider sx={{ mb: 3 }} />
                <Grid container spacing={3}>
                  <Grid item xs={12} sm={6}>
                    <TextField
                      fullWidth
                      label="Right Ascension (hours)"
                      type="number"
                      value={customRA}
                      onChange={(e) => setCustomRA(e.target.value)}
                      placeholder="0.0 - 24.0"
                      inputProps={{ step: '0.0001', min: 0, max: 24 }}
                      helperText="Enter RA in hours (e.g., 12.5 for 12h30m)"
                    />
                  </Grid>
                  <Grid item xs={12} sm={6}>
                    <TextField
                      fullWidth
                      label="Declination (degrees)"
                      type="number"
                      value={customDec}
                      onChange={(e) => setCustomDec(e.target.value)}
                      placeholder="-90.0 to 90.0"
                      inputProps={{ step: '0.0001', min: -90, max: 90 }}
                      helperText="Enter Dec in degrees (e.g., 45.0 for +45°)"
                    />
                  </Grid>
                  <Grid item xs={12}>
                    <Button
                      variant="contained"
                      size="large"
                      startIcon={<Navigation />}
                      onClick={handleSlewToCustom}
                      disabled={slewing || !customRA || !customDec}
                    >
                      Go to Custom Coordinates
                    </Button>
                  </Grid>
                </Grid>
              </CardContent>
            </Card>
          </Box>
        )}
      </Paper>
    </Box>
  );
}

export default TargetSelector;
