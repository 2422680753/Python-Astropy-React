import React, { useState, useEffect } from 'react';
import {
  Box,
  Grid,
  Card,
  CardContent,
  Typography,
  Button,
  ButtonGroup,
  TextField,
  Chip,
  Divider,
  LinearProgress,
  CircularProgress,
  Paper,
  Alert,
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
  useTheme,
} from '@mui/material';
import {
  PlayArrow,
  Pause,
  Stop,
  Restore,
  Timer,
  PhotoCamera,
  CheckCircle,
  Error,
  Settings,
} from '@mui/icons-material';
import axios from 'axios';

const API_BASE_URL = 'http://localhost:5000/api';

function AdvancedExposureControl() {
  const theme = useTheme();
  const [totalExposure, setTotalExposure] = useState(300);
  const [frameExposure, setFrameExposure] = useState(30);
  const [selectedFilter, setSelectedFilter] = useState('V');
  const [availableFilters, setAvailableFilters] = useState(['U', 'B', 'V', 'R', 'I', 'Luminance', 'Ha', 'OIII', 'SII']);
  
  const [sequenceStatus, setSequenceStatus] = useState(null);
  const [checkpoints, setCheckpoints] = useState([]);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState('');
  const [messageType, setMessageType] = useState('info');

  useEffect(() => {
    fetchStatus();
    fetchCheckpoints();
    
    const interval = setInterval(() => {
      if (sequenceStatus?.sequence?.state === 'exposing' || 
          sequenceStatus?.sequence?.state === 'preparing') {
        fetchStatus();
      }
    }, 2000);
    
    return () => clearInterval(interval);
  }, []);

  const fetchStatus = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/exposure_sequence/status`);
      setSequenceStatus(response.data);
    } catch (error) {
      console.error('Failed to fetch exposure status:', error);
    }
  };

  const fetchCheckpoints = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/exposure_sequence/checkpoints`);
      setCheckpoints(response.data.checkpoints || []);
    } catch (error) {
      console.error('Failed to fetch checkpoints:', error);
    }
  };

  const showMessage = (msg, type = 'info') => {
    setMessage(msg);
    setMessageType(type);
    setTimeout(() => setMessage(''), 5000);
  };

  const handleStartSequence = async () => {
    if (totalExposure <= 0 || frameExposure <= 0) {
      showMessage('Please enter valid exposure times', 'error');
      return;
    }

    if (frameExposure > totalExposure) {
      showMessage('Frame exposure cannot exceed total exposure', 'error');
      return;
    }

    setLoading(true);
    try {
      const response = await axios.post(`${API_BASE_URL}/exposure_sequence/start`, {
        total_exposure_seconds: totalExposure,
        frame_exposure_seconds: frameExposure,
        filter_name: selectedFilter,
      });
      showMessage(`Exposure sequence started. ID: ${response.data.sequence_id}`, 'success');
      fetchStatus();
      fetchCheckpoints();
    } catch (error) {
      showMessage(`Error: ${error.response?.data?.error || error.message}`, 'error');
    } finally {
      setLoading(false);
    }
  };

  const handlePauseSequence = async () => {
    try {
      await axios.post(`${API_BASE_URL}/exposure_sequence/pause`);
      showMessage('Exposure sequence paused', 'info');
      fetchStatus();
    } catch (error) {
      showMessage(`Error: ${error.response?.data?.error || error.message}`, 'error');
    }
  };

  const handleResumeSequence = async () => {
    try {
      await axios.post(`${API_BASE_URL}/exposure_sequence/resume`);
      showMessage('Exposure sequence resumed', 'info');
      fetchStatus();
    } catch (error) {
      showMessage(`Error: ${error.response?.data?.error || error.message}`, 'error');
    }
  };

  const handleAbortSequence = async () => {
    if (window.confirm('Are you sure you want to abort the exposure sequence?')) {
      try {
        await axios.post(`${API_BASE_URL}/exposure_sequence/abort`);
        showMessage('Exposure sequence aborted', 'warning');
        fetchStatus();
      } catch (error) {
        showMessage(`Error: ${error.response?.data?.error || error.message}`, 'error');
      }
    }
  };

  const handleResumeFromCheckpoint = async (sequenceId) => {
    try {
      await axios.post(`${API_BASE_URL}/exposure_sequence/resume/${sequenceId}`);
      showMessage(`Resuming from checkpoint: ${sequenceId}`, 'info');
      fetchStatus();
    } catch (error) {
      showMessage(`Error: ${error.response?.data?.error || error.message}`, 'error');
    }
  };

  const isActive = sequenceStatus?.is_capturing;
  const isPaused = sequenceStatus?.sequence?.state === 'paused';
  const sequence = sequenceStatus?.sequence;

  const numFrames = Math.ceil(totalExposure / frameExposure);

  const FILTER_INFO = {
    U: { name: 'Ultraviolet', color: '#8b5cf6' },
    B: { name: 'Blue', color: '#3b82f6' },
    V: { name: 'Visual', color: '#22c55e' },
    R: { name: 'Red', color: '#ef4444' },
    I: { name: 'Infrared', color: '#a855f7' },
    Luminance: { name: 'Luminance', color: '#ffffff' },
    Ha: { name: 'H-alpha', color: '#f97316' },
    OIII: { name: 'OIII', color: '#06b6d4' },
    SII: { name: 'SII', color: '#dc2626' },
  };

  const stateToLabel = {
    idle: 'Idle',
    preparing: 'Preparing',
    exposing: 'Exposing',
    readout: 'Readout',
    paused: 'Paused',
    completed: 'Completed',
    aborted: 'Aborted',
    error: 'Error',
    recovering: 'Recovering',
  };

  const stateToColor = {
    idle: 'default',
    preparing: 'info',
    exposing: 'primary',
    readout: 'info',
    paused: 'warning',
    completed: 'success',
    aborted: 'default',
    error: 'error',
    recovering: 'warning',
  };

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        <Settings sx={{ verticalAlign: 'middle', mr: 2 }} />
        Advanced Exposure Control
      </Typography>

      {message && (
        <Alert severity={messageType} sx={{ mb: 3 }}>
          {message}
        </Alert>
      )}

      <Grid container spacing={3}>
        <Grid item xs={12} lg={8}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                <Timer sx={{ verticalAlign: 'middle', mr: 1 }} />
                Exposure Sequence Settings
              </Typography>
              <Divider sx={{ mb: 2 }} />
              
              <Grid container spacing={3}>
                <Grid item xs={12} sm={6}>
                  <TextField
                    fullWidth
                    label="Total Exposure Time"
                    type="number"
                    value={totalExposure}
                    onChange={(e) => setTotalExposure(parseFloat(e.target.value) || 0)}
                    InputProps={{
                      endAdornment: <Typography variant="body2">seconds</Typography>,
                    }}
                    helperText={`Will be split into ${numFrames} frames of ${frameExposure}s each`}
                    disabled={isActive}
                  />
                </Grid>
                <Grid item xs={12} sm={6}>
                  <TextField
                    fullWidth
                    label="Frame Exposure Time"
                    type="number"
                    value={frameExposure}
                    onChange={(e) => setFrameExposure(parseFloat(e.target.value) || 0)}
                    InputProps={{
                      endAdornment: <Typography variant="body2">seconds</Typography>,
                    }}
                    helperText="Exposure time per individual frame"
                    disabled={isActive}
                  />
                </Grid>
              </Grid>

              <Box sx={{ mt: 3 }}>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Select Filter:
                </Typography>
                <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
                  {availableFilters.map((filter) => {
                    const info = FILTER_INFO[filter] || { color: '#888888' };
                    return (
                      <Button
                        key={filter}
                        variant={selectedFilter === filter ? 'contained' : 'outlined'}
                        onClick={() => setSelectedFilter(filter)}
                        disabled={isActive}
                        sx={{
                          borderColor: info.color,
                          backgroundColor: selectedFilter === filter ? info.color + '40' : undefined,
                        }}
                      >
                        {filter}
                      </Button>
                    );
                  })}
                </Box>
              </Box>

              <Box sx={{ mt: 4, display: 'flex', gap: 2 }}>
                {!isActive ? (
                  <Button
                    variant="contained"
                    color="primary"
                    size="large"
                    startIcon={loading ? <CircularProgress size={20} /> : <PlayArrow />}
                    onClick={handleStartSequence}
                    disabled={loading}
                  >
                    Start Sequence
                  </Button>
                ) : (
                  <>
                    {!isPaused && (
                      <Button
                        variant="contained"
                        color="warning"
                        size="large"
                        startIcon={<Pause />}
                        onClick={handlePauseSequence}
                      >
                        Pause
                      </Button>
                    )}
                    {isPaused && (
                      <Button
                        variant="contained"
                        color="success"
                        size="large"
                        startIcon={<PlayArrow />}
                        onClick={handleResumeSequence}
                      >
                        Resume
                      </Button>
                    )}
                    <Button
                      variant="contained"
                      color="error"
                      size="large"
                      startIcon={<Stop />}
                      onClick={handleAbortSequence}
                    >
                      Abort
                    </Button>
                  </>
                )}
              </Box>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} lg={4}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                <PhotoCamera sx={{ verticalAlign: 'middle', mr: 1 }} />
                Sequence Status
              </Typography>
              <Divider sx={{ mb: 2 }} />

              {sequence ? (
                <Box>
                  <Box sx={{ mb: 2, textAlign: 'center' }}>
                    <Chip
                      label={stateToLabel[sequence.state] || 'Unknown'}
                      color={stateToColor[sequence.state] || 'default'}
                      size="large"
                    />
                  </Box>

                  <Box sx={{ mb: 2 }}>
                    <Typography variant="body2" color="text.secondary">
                      Progress
                    </Typography>
                    <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 0.5 }}>
                      <Typography variant="body2">
                        {sequence.completed_frames || 0} / {sequence.total_frames || 0} frames
                      </Typography>
                      <Typography variant="body2">
                        {sequence.progress_percent?.toFixed(1) || 0}%
                      </Typography>
                    </Box>
                    <LinearProgress
                      variant="determinate"
                      value={sequence.progress_percent || 0}
                    />
                  </Box>

                  <Divider sx={{ my: 2 }} />

                  <Typography variant="body2" gutterBottom>
                    <strong>Target:</strong> {sequence.target_name || 'Unknown'}
                  </Typography>
                  <Typography variant="body2" gutterBottom>
                    <strong>Filter:</strong> {sequence.filter_name || 'N/A'}
                  </Typography>
                  <Typography variant="body2" gutterBottom>
                    <strong>Total Exposure:</strong> {sequence.total_exposure_seconds || 0}s
                  </Typography>
                  <Typography variant="body2" gutterBottom>
                    <strong>Frame Exposure:</strong> {sequence.frame_exposure_seconds || 0}s
                  </Typography>

                  {sequence.elapsed_seconds !== undefined && (
                    <Box sx={{ mt: 2 }}>
                      <Typography variant="body2" color="text.secondary">
                        Elapsed: {formatDuration(sequence.elapsed_seconds)}
                      </Typography>
                      {sequence.estimated_remaining_seconds !== undefined && (
                        <Typography variant="body2" color="text.secondary">
                          Remaining: ~{formatDuration(sequence.estimated_remaining_seconds)}
                        </Typography>
                      )}
                    </Box>
                  )}

                  {sequence.recovery_attempts > 0 && (
                    <Box sx={{ mt: 2 }}>
                      <Chip
                        label={`Recovery attempts: ${sequence.recovery_attempts}`}
                        color="warning"
                        size="small"
                      />
                    </Box>
                  )}
                </Box>
              ) : (
                <Box sx={{ textAlign: 'center', py: 4 }}>
                  <PhotoCamera sx={{ fontSize: 48, color: 'text.secondary', mb: 1 }} />
                  <Typography variant="body1" color="text.secondary">
                    No active sequence
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    Configure and start an exposure sequence above
                  </Typography>
                </Box>
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      {checkpoints.length > 0 && (
        <Card sx={{ mt: 3 }}>
          <CardContent>
            <Typography variant="h6" gutterBottom>
              <Restore sx={{ verticalAlign: 'middle', mr: 1 }} />
              Saved Checkpoints (Breakpoint Resume)
            </Typography>
            <Typography variant="body2" color="text.secondary" gutterBottom>
              Interrupted sequences can be resumed from these checkpoints
            </Typography>
            <Divider sx={{ mb: 2 }} />

            <List>
              {checkpoints.map((cp, index) => (
                <Paper key={index} sx={{ mb: 1 }}>
                  <ListItem
                    secondaryAction={
                      <Button
                        variant="outlined"
                        size="small"
                        startIcon={<Restore />}
                        onClick={() => handleResumeFromCheckpoint(cp.sequence_id)}
                        disabled={isActive}
                      >
                        Resume
                      </Button>
                    }
                  >
                    <ListItemIcon>
                      {cp.state === 'paused' ? (
                        <Pause color="warning" />
                      ) : cp.state === 'error' ? (
                        <Error color="error" />
                      ) : (
                        <CheckCircle color="info" />
                      )}
                    </ListItemIcon>
                    <ListItemText
                      primary={
                        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                          <Typography variant="subtitle1" fontWeight="bold">
                            {cp.target_name || 'Unnamed'}
                          </Typography>
                          <Chip
                            label={cp.filter_name || 'N/A'}
                            size="small"
                            variant="outlined"
                          />
                          <Chip
                            label={stateToLabel[cp.state] || cp.state}
                            size="small"
                            color={stateToColor[cp.state] || 'default'}
                          />
                        </Box>
                      }
                      secondary={
                        <>
                          <Typography variant="body2">
                            Progress: {cp.progress?.toFixed(1) || 0}% | 
                            Filter: {cp.filter_name} | 
                            Total: {cp.total_exposure_seconds || 0}s
                          </Typography>
                          <Typography variant="caption" color="text.secondary">
                            ID: {cp.sequence_id}
                          </Typography>
                        </>
                      }
                    />
                  </ListItem>
                </Paper>
              ))}
            </List>
          </CardContent>
        </Card>
      )}

      <Card sx={{ mt: 3 }}>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            About Breakpoint Resume
          </Typography>
          <Divider sx={{ mb: 2 }} />
          <Grid container spacing={2}>
            <Grid item xs={12} md={4}>
              <Typography variant="subtitle1" gutterBottom fontWeight="bold">
                Frame-Based Exposure
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Long exposures are automatically split into multiple shorter frames.
                This protects against data loss if the sequence is interrupted.
              </Typography>
            </Grid>
            <Grid item xs={12} md={4}>
              <Typography variant="subtitle1" gutterBottom fontWeight="bold">
                Automatic Checkpoints
              </Typography>
              <Typography variant="body2" color="text.secondary">
                After each frame completes, a checkpoint is saved.
                If the sequence is interrupted (power loss, error, etc.),
                you can resume from the last completed frame.
              </Typography>
            </Grid>
            <Grid item xs={12} md={4}>
              <Typography variant="subtitle1" gutterBottom fontWeight="bold">
                Auto-Recovery
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Transient errors (network timeout, temporary hardware issues)
                trigger automatic retries. The system will attempt to recover
                up to 3 times before pausing for manual intervention.
              </Typography>
            </Grid>
          </Grid>
        </CardContent>
      </Card>
    </Box>
  );
}

function formatDuration(seconds) {
  if (!seconds || seconds < 0) return '0s';
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = Math.floor(seconds % 60);
  
  if (h > 0) return `${h}h ${m}m ${s}s`;
  if (m > 0) return `${m}m ${s}s`;
  return `${s}s`;
}

export default AdvancedExposureControl;
