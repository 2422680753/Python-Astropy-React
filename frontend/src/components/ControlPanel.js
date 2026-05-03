import React, { useState, useEffect } from 'react';
import {
  Box,
  Grid,
  Card,
  CardContent,
  Typography,
  Button,
  ButtonGroup,
  Chip,
  Divider,
  LinearProgress,
  Paper,
  useTheme,
} from '@mui/material';
import {
  PlayArrow,
  Stop,
  Navigation,
  GpsFixed,
  GpsNotFixed,
} from '@mui/icons-material';
import { telescopeApi } from '../services/api';

function ControlPanel({ telescopeStatus }) {
  const theme = useTheme();
  const [slewing, setSlewing] = useState(false);
  const [tracking, setTracking] = useState(false);
  const [message, setMessage] = useState('');

  useEffect(() => {
    if (telescopeStatus) {
      setSlewing(telescopeStatus.is_slewing);
      setTracking(telescopeStatus.is_tracking);
    }
  }, [telescopeStatus]);

  const handleStartTracking = async () => {
    try {
      setMessage('Starting tracking...');
      await telescopeApi.startTracking();
      setMessage('Tracking started successfully');
      setTimeout(() => setMessage(''), 3000);
    } catch (error) {
      setMessage(`Error: ${error.response?.data?.error || error.message}`);
      setTimeout(() => setMessage(''), 5000);
    }
  };

  const handleStopTracking = async () => {
    try {
      setMessage('Stopping tracking...');
      await telescopeApi.stopTracking();
      setMessage('Tracking stopped');
      setTimeout(() => setMessage(''), 3000);
    } catch (error) {
      setMessage(`Error: ${error.response?.data?.error || error.message}`);
      setTimeout(() => setMessage(''), 5000);
    }
  };

  const handleManualMove = async (direction) => {
    const moves = {
      'ra+': { delta_ra: 0.1, delta_dec: 0 },
      'ra-': { delta_ra: -0.1, delta_dec: 0 },
      'dec+': { delta_ra: 0, delta_dec: 0.1 },
      'dec-': { delta_ra: 0, delta_dec: -0.1 },
    };

    setMessage(`Moving ${direction}...`);
    setTimeout(() => setMessage(''), 1500);
  };

  if (!telescopeStatus) {
    return (
      <Box sx={{ textAlign: 'center', mt: 4 }}>
        <LinearProgress />
        <Typography variant="h6" sx={{ mt: 2 }}>
          Connecting to telescope...
        </Typography>
      </Box>
    );
  }

  const { telescope_position, current_target, current_filter, current_exposure } = telescopeStatus;

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Telescope Control Panel
      </Typography>

      {message && (
        <Paper
          sx={{
            p: 2,
            mb: 2,
            backgroundColor: theme.palette.info.dark,
            color: theme.palette.info.contrastText,
          }}
        >
          <Typography>{message}</Typography>
        </Paper>
      )}

      <Grid container spacing={3}>
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                <GpsFixed sx={{ verticalAlign: 'middle', mr: 1 }} />
                Current Position
              </Typography>
              <Divider sx={{ mb: 2 }} />
              <Grid container spacing={2}>
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">
                    Right Ascension
                  </Typography>
                  <Typography variant="h5">
                    {telescope_position.ra.toFixed(4)}h
                  </Typography>
                </Grid>
                <Grid item xs={6}>
                  <Typography variant="body2" color="text.secondary">
                    Declination
                  </Typography>
                  <Typography variant="h5">
                    {telescope_position.dec.toFixed(4)}°
                  </Typography>
                </Grid>
              </Grid>
              <Box sx={{ mt: 2, display: 'flex', gap: 1 }}>
                <Chip
                  label={slewing ? 'Slewing' : 'Idle'}
                  color={slewing ? 'warning' : 'default'}
                  icon={slewing ? <Navigation /> : <GpsNotFixed />}
                />
                <Chip
                  label={tracking ? 'Tracking' : 'Not Tracking'}
                  color={tracking ? 'success' : 'default'}
                />
              </Box>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                <Navigation sx={{ verticalAlign: 'middle', mr: 1 }} />
                Target Information
              </Typography>
              <Divider sx={{ mb: 2 }} />
              {current_target ? (
                <Grid container spacing={2}>
                  <Grid item xs={12}>
                    <Typography variant="body2" color="text.secondary">
                      Target Name
                    </Typography>
                    <Typography variant="h5">{current_target.name}</Typography>
                  </Grid>
                  <Grid item xs={6}>
                    <Typography variant="body2" color="text.secondary">
                      Target RA
                    </Typography>
                    <Typography variant="h6">
                      {current_target.ra.toFixed(4)}h
                    </Typography>
                  </Grid>
                  <Grid item xs={6}>
                    <Typography variant="body2" color="text.secondary">
                      Target Dec
                    </Typography>
                    <Typography variant="h6">
                      {current_target.dec.toFixed(4)}°
                    </Typography>
                  </Grid>
                </Grid>
              ) : (
                <Box sx={{ textAlign: 'center', py: 4 }}>
                  <Typography variant="body1" color="text.secondary">
                    No target selected
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    Go to Target Selection to choose an object
                  </Typography>
                </Box>
              )}
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Tracking Control
              </Typography>
              <Divider sx={{ mb: 2 }} />
              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
                <Box sx={{ display: 'flex', gap: 2 }}>
                  <Button
                    variant="contained"
                    color="success"
                    size="large"
                    fullWidth
                    startIcon={<PlayArrow />}
                    onClick={handleStartTracking}
                    disabled={tracking || slewing || !current_target}
                  >
                    Start Tracking
                  </Button>
                  <Button
                    variant="contained"
                    color="error"
                    size="large"
                    fullWidth
                    startIcon={<Stop />}
                    onClick={handleStopTracking}
                    disabled={!tracking}
                  >
                    Stop Tracking
                  </Button>
                </Box>
                <Typography variant="body2" color="text.secondary">
                  Tracking automatically compensates for Earth's rotation to keep
                  the target centered in the field of view.
                </Typography>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Manual Control
              </Typography>
              <Divider sx={{ mb: 2 }} />
              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2, alignItems: 'center' }}>
                <Button
                  variant="outlined"
                  size="large"
                  onClick={() => handleManualMove('dec+')}
                  disabled={slewing}
                >
                  ↑ Dec +
                </Button>
                <Box sx={{ display: 'flex', gap: 4 }}>
                  <Button
                    variant="outlined"
                    size="large"
                    onClick={() => handleManualMove('ra-')}
                    disabled={slewing}
                  >
                    ← RA -
                  </Button>
                  <Button
                    variant="outlined"
                    size="large"
                    onClick={() => handleManualMove('ra+')}
                    disabled={slewing}
                  >
                    RA + →
                  </Button>
                </Box>
                <Button
                  variant="outlined"
                  size="large"
                  onClick={() => handleManualMove('dec-')}
                  disabled={slewing}
                >
                  ↓ Dec -
                </Button>
                <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                  Fine adjustment controls (0.1° per click)
                </Typography>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Current Camera Settings
              </Typography>
              <Divider sx={{ mb: 2 }} />
              <Grid container spacing={4}>
                <Grid item xs={6} md={3}>
                  <Typography variant="body2" color="text.secondary">
                    Active Filter
                  </Typography>
                  <Chip
                    label={current_filter}
                    color="primary"
                    variant="outlined"
                    sx={{ mt: 1, fontSize: '1.1rem' }}
                  />
                </Grid>
                <Grid item xs={6} md={3}>
                  <Typography variant="body2" color="text.secondary">
                    Exposure Time
                  </Typography>
                  <Typography variant="h5" sx={{ mt: 1 }}>
                    {current_exposure}s
                  </Typography>
                </Grid>
                <Grid item xs={12} md={6}>
                  <Typography variant="body2" color="text.secondary">
                    Quick Actions
                  </Typography>
                  <Box sx={{ mt: 1, display: 'flex', gap: 1 }}>
                    <Button
                      variant="outlined"
                      size="small"
                      href="/camera"
                    >
                      Camera Settings
                    </Button>
                    <Button
                      variant="outlined"
                      size="small"
                      href="/targets"
                    >
                      Select Target
                    </Button>
                  </Box>
                </Grid>
              </Grid>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}

export default ControlPanel;
