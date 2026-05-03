import React, { useState, useEffect } from 'react';
import {
  Box,
  Grid,
  Card,
  CardContent,
  CardMedia,
  Typography,
  Chip,
  Divider,
  CircularProgress,
  Paper,
  Alert,
  useTheme,
} from '@mui/material';
import {
  Image as ImageIcon,
  Star,
  Timer,
  Palette,
} from '@mui/icons-material';
import { observationApi } from '../services/api';

function ImageViewer() {
  const theme = useTheme();
  const [observations, setObservations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    fetchObservations();
  }, []);

  const fetchObservations = async () => {
    try {
      const response = await observationApi.getObservations();
      setObservations(response.data.observations);
    } catch (error) {
      console.error('Failed to fetch observations:', error);
      setError('Failed to load observation records');
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <Box sx={{ textAlign: 'center', mt: 4 }}>
        <CircularProgress />
        <Typography variant="h6" sx={{ mt: 2 }}>
          Loading observations...
        </Typography>
      </Box>
    );
  }

  if (error) {
    return (
      <Box>
        <Alert severity="error">{error}</Alert>
      </Box>
    );
  }

  if (observations.length === 0) {
    return (
      <Box>
        <Typography variant="h4" gutterBottom>
          <ImageIcon sx={{ verticalAlign: 'middle', mr: 2 }} />
          Image Viewer
        </Typography>
        <Paper sx={{ p: 6, textAlign: 'center' }}>
          <ImageIcon sx={{ fontSize: 80, color: 'text.secondary', mb: 2 }} />
          <Typography variant="h5" gutterBottom color="text.secondary">
            No Images Yet
          </Typography>
          <Typography variant="body1" color="text.secondary">
            Go to Camera Settings and capture some images to see them here.
          </Typography>
        </Paper>
      </Box>
    );
  }

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        <ImageIcon sx={{ verticalAlign: 'middle', mr: 2 }} />
        Image Viewer
      </Typography>

      <Alert severity="info" sx={{ mb: 3 }}>
        This is a simulated environment. In a real deployment, images would be
        displayed from the actual camera captures. Currently showing {observations.length} records.
      </Alert>

      <Grid container spacing={3}>
        {observations.map((obs) => (
          <Grid item xs={12} md={6} lg={4} key={obs.id}>
            <Card>
              <CardMedia
                sx={{
                  height: 250,
                  backgroundColor: '#000011',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  position: 'relative',
                  overflow: 'hidden',
                }}
              >
                <Box
                  sx={{
                    position: 'absolute',
                    top: 0,
                    left: 0,
                    right: 0,
                    bottom: 0,
                    background: 'radial-gradient(circle at 30% 40%, #1a237e 0%, transparent 50%), radial-gradient(circle at 70% 60%, #0d47a1 0%, transparent 40%), #000022',
                  }}
                />
                {[...Array(30)].map((_, i) => (
                  <Box
                    key={i}
                    sx={{
                      position: 'absolute',
                      width: Math.random() * 3 + 1,
                      height: Math.random() * 3 + 1,
                      backgroundColor: '#fff',
                      borderRadius: '50%',
                      top: `${Math.random() * 100}%`,
                      left: `${Math.random() * 100}%`,
                      opacity: Math.random() * 0.8 + 0.2,
                    }}
                  />
                ))}
                <Box
                  sx={{
                    position: 'relative',
                    zIndex: 1,
                    textAlign: 'center',
                  }}
                >
                  <ImageIcon sx={{ fontSize: 60, color: 'rgba(255,255,255,0.3)', mb: 1 }} />
                  <Typography variant="body2" color="rgba(255,255,255,0.5)">
                    Simulated Image
                  </Typography>
                </Box>
              </CardMedia>
              <CardContent>
                <Box sx={{ display: 'flex', alignItems: 'center', mb: 1 }}>
                  <Star sx={{ mr: 1, fontSize: '1.1rem' }} />
                  <Typography variant="h6" noWrap>
                    {obs.target_name || 'Unknown'}
                  </Typography>
                </Box>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  {new Date(obs.timestamp).toLocaleString()}
                </Typography>
                <Divider sx={{ my: 1 }} />
                <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1, mb: 1 }}>
                  <Chip
                    icon={<Palette sx={{ fontSize: '0.8rem' }} />}
                    label={`Filter: ${obs.filter}`}
                    size="small"
                    color="primary"
                    variant="outlined"
                  />
                  <Chip
                    icon={<Timer sx={{ fontSize: '0.8rem' }} />}
                    label={`${obs.exposure_time}s`}
                    size="small"
                    color="secondary"
                    variant="outlined"
                  />
                </Box>
                <Typography variant="caption" color="text.secondary">
                  RA: {obs.ra?.toFixed(4)}h | Dec: {obs.dec?.toFixed(4)}°
                </Typography>
              </CardContent>
            </Card>
          </Grid>
        ))}
      </Grid>
    </Box>
  );
}

export default ImageViewer;
