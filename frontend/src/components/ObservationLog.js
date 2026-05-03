import React, { useState, useEffect } from 'react';
import {
  Box,
  Grid,
  Typography,
  Paper,
  CircularProgress,
  Alert,
  IconButton,
  Dialog,
  DialogTitle,
  DialogContent,
  Chip,
  Divider,
  Button,
  useTheme,
} from '@mui/material';
import {
  Delete as DeleteIcon,
  Visibility as VisibilityIcon,
  Close as CloseIcon,
  History,
  Star,
  Timer,
  Palette,
  LocationOn,
  Camera,
} from '@mui/icons-material';
import { DataGrid } from '@mui/x-data-grid';
import { observationApi } from '../services/api';

function ObservationLog() {
  const theme = useTheme();
  const [observations, setObservations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedObservation, setSelectedObservation] = useState(null);
  const [detailsOpen, setDetailsOpen] = useState(false);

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

  const handleDelete = async (id) => {
    if (window.confirm('Are you sure you want to delete this observation record?')) {
      try {
        await observationApi.deleteObservation(id);
        setObservations(observations.filter((obs) => obs.id !== id));
      } catch (error) {
        console.error('Failed to delete observation:', error);
        setError('Failed to delete observation');
      }
    }
  };

  const handleViewDetails = (row) => {
    setSelectedObservation(row);
    setDetailsOpen(true);
  };

  const columns = [
    {
      field: 'id',
      headerName: 'ID',
      width: 70,
      type: 'number',
    },
    {
      field: 'timestamp',
      headerName: 'Date & Time',
      width: 180,
      valueFormatter: (params) => {
        return new Date(params.value).toLocaleString();
      },
    },
    {
      field: 'target_name',
      headerName: 'Target',
      width: 200,
      renderCell: (params) => (
        <Box sx={{ display: 'flex', alignItems: 'center' }}>
          <Star sx={{ mr: 0.5, fontSize: '0.9rem', color: theme.palette.primary.main }} />
          <Typography variant="body2" noWrap>
            {params.value || 'Unknown'}
          </Typography>
        </Box>
      ),
    },
    {
      field: 'filter',
      headerName: 'Filter',
      width: 100,
      renderCell: (params) => (
        <Chip
          label={params.value}
          size="small"
          color="primary"
          variant="outlined"
        />
      ),
    },
    {
      field: 'exposure_time',
      headerName: 'Exposure',
      width: 100,
      type: 'number',
      valueFormatter: (params) => `${params.value}s`,
    },
    {
      field: 'ra',
      headerName: 'RA',
      width: 100,
      type: 'number',
      valueFormatter: (params) =>
        params.value !== null && params.value !== undefined
          ? `${params.value.toFixed(4)}h`
          : 'N/A',
    },
    {
      field: 'dec',
      headerName: 'Dec',
      width: 100,
      type: 'number',
      valueFormatter: (params) =>
        params.value !== null && params.value !== undefined
          ? `${params.value.toFixed(4)}°`
          : 'N/A',
    },
    {
      field: 'actions',
      headerName: 'Actions',
      width: 120,
      sortable: false,
      filterable: false,
      renderCell: (params) => (
        <Box>
          <IconButton
            size="small"
            color="primary"
            onClick={() => handleViewDetails(params.row)}
            title="View Details"
          >
            <VisibilityIcon fontSize="small" />
          </IconButton>
          <IconButton
            size="small"
            color="error"
            onClick={() => handleDelete(params.row.id)}
            title="Delete"
          >
            <DeleteIcon fontSize="small" />
          </IconButton>
        </Box>
      ),
    },
  ];

  if (loading) {
    return (
      <Box sx={{ textAlign: 'center', mt: 4 }}>
        <CircularProgress />
        <Typography variant="h6" sx={{ mt: 2 }}>
          Loading observation log...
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

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        <History sx={{ verticalAlign: 'middle', mr: 2 }} />
        Observation Log
      </Typography>

      {observations.length === 0 ? (
        <Paper sx={{ p: 6, textAlign: 'center' }}>
          <History sx={{ fontSize: 80, color: 'text.secondary', mb: 2 }} />
          <Typography variant="h5" gutterBottom color="text.secondary">
            No Observations Yet
          </Typography>
          <Typography variant="body1" color="text.secondary">
            Capture some images to generate observation records.
          </Typography>
        </Paper>
      ) : (
        <Paper sx={{ height: 600, width: '100%' }}>
          <DataGrid
            rows={observations}
            columns={columns}
            initialState={{
              pagination: {
                paginationModel: {
                  pageSize: 10,
                },
              },
              sorting: {
                sortModel: [{ field: 'id', sort: 'desc' }],
              },
            }}
            pageSizeOptions={[5, 10, 25]}
            disableRowSelectionOnClick
            sx={{
              '& .MuiDataGrid-cell': {
                display: 'flex',
                alignItems: 'center',
              },
            }}
          />
        </Paper>
      )}

      <Dialog
        open={detailsOpen}
        onClose={() => setDetailsOpen(false)}
        maxWidth="md"
        fullWidth
      >
        {selectedObservation && (
          <>
            <DialogTitle>
              <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <Box sx={{ display: 'flex', alignItems: 'center' }}>
                  <Star sx={{ mr: 1, color: theme.palette.primary.main }} />
                  <Typography variant="h6">
                    Observation Details
                  </Typography>
                </Box>
                <IconButton onClick={() => setDetailsOpen(false)}>
                  <CloseIcon />
                </IconButton>
              </Box>
            </DialogTitle>
            <DialogContent dividers>
              <Grid container spacing={3}>
                <Grid item xs={12} md={6}>
                  <Paper sx={{ p: 3 }}>
                    <Typography variant="h6" gutterBottom>
                      <Star sx={{ verticalAlign: 'middle', mr: 1, fontSize: '1.1rem' }} />
                      Target Information
                    </Typography>
                    <Divider sx={{ mb: 2 }} />
                    <Typography variant="h5" gutterBottom>
                      {selectedObservation.target_name || 'Unknown'}
                    </Typography>
                    <Box sx={{ mt: 2 }}>
                      <Typography variant="body2" color="text.secondary" gutterBottom>
                        <LocationOn sx={{ verticalAlign: 'middle', mr: 0.5, fontSize: '0.9rem' }} />
                        Coordinates
                      </Typography>
                      <Typography variant="body1">
                        <strong>RA:</strong> {selectedObservation.ra?.toFixed(4) || 'N/A'} hours
                      </Typography>
                      <Typography variant="body1">
                        <strong>Dec:</strong> {selectedObservation.dec?.toFixed(4) || 'N/A'}°
                      </Typography>
                    </Box>
                  </Paper>
                </Grid>

                <Grid item xs={12} md={6}>
                  <Paper sx={{ p: 3 }}>
                    <Typography variant="h6" gutterBottom>
                      <Camera sx={{ verticalAlign: 'middle', mr: 1, fontSize: '1.1rem' }} />
                      Camera Settings
                    </Typography>
                    <Divider sx={{ mb: 2 }} />
                    <Box sx={{ mb: 2 }}>
                      <Typography variant="body2" color="text.secondary" gutterBottom>
                        <Palette sx={{ verticalAlign: 'middle', mr: 0.5, fontSize: '0.9rem' }} />
                        Filter
                      </Typography>
                      <Chip
                        label={selectedObservation.filter}
                        color="primary"
                        variant="outlined"
                        sx={{ fontSize: '1rem', px: 1 }}
                      />
                    </Box>
                    <Box sx={{ mb: 2 }}>
                      <Typography variant="body2" color="text.secondary" gutterBottom>
                        <Timer sx={{ verticalAlign: 'middle', mr: 0.5, fontSize: '0.9rem' }} />
                        Exposure Time
                      </Typography>
                      <Typography variant="h5">
                        {selectedObservation.exposure_time} seconds
                      </Typography>
                    </Box>
                    <Box>
                      <Typography variant="body2" color="text.secondary" gutterBottom>
                        Observation Time
                      </Typography>
                      <Typography variant="body1">
                        {new Date(selectedObservation.timestamp).toLocaleString()}
                      </Typography>
                    </Box>
                  </Paper>
                </Grid>

                <Grid item xs={12}>
                  <Paper sx={{ p: 3 }}>
                    <Typography variant="h6" gutterBottom>
                      Image Files
                    </Typography>
                    <Divider sx={{ mb: 2 }} />
                    <Grid container spacing={2}>
                      <Grid item xs={12} sm={6}>
                        <Typography variant="body2" color="text.secondary" gutterBottom>
                          Original Image Path
                        </Typography>
                        <Typography variant="body1" fontFamily="monospace">
                          {selectedObservation.original_image_path || 'N/A'}
                        </Typography>
                      </Grid>
                      <Grid item xs={12} sm={6}>
                        <Typography variant="body2" color="text.secondary" gutterBottom>
                          Processed Image Path
                        </Typography>
                        <Typography variant="body1" fontFamily="monospace">
                          {selectedObservation.processed_image_path || 'N/A'}
                        </Typography>
                      </Grid>
                    </Grid>
                  </Paper>
                </Grid>

                {selectedObservation.notes && (
                  <Grid item xs={12}>
                    <Paper sx={{ p: 3 }}>
                      <Typography variant="h6" gutterBottom>
                        Notes
                      </Typography>
                      <Divider sx={{ mb: 2 }} />
                      <Typography variant="body1">
                        {selectedObservation.notes}
                      </Typography>
                    </Paper>
                  </Grid>
                )}
              </Grid>
            </DialogContent>
            <Box sx={{ p: 2, display: 'flex', justifyContent: 'flex-end' }}>
              <Button onClick={() => setDetailsOpen(false)} variant="outlined">
                Close
              </Button>
            </Box>
          </>
        )}
      </Dialog>
    </Box>
  );
}

export default ObservationLog;
