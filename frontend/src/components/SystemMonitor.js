import React, { useState, useEffect } from 'react';
import {
  Box,
  Grid,
  Card,
  CardContent,
  Typography,
  Chip,
  Divider,
  LinearProgress,
  CircularProgress,
  IconButton,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  Paper,
  Tooltip,
  useTheme,
} from '@mui/material';
import {
  CheckCircle,
  Error,
  Warning,
  HelpOutline,
  Notifications,
  Timeline,
  Thermostat,
  Cloud,
  Wifi,
  BatteryFull,
  Storage,
  Camera,
  Satellite,
  Visibility,
  Check,
  Close,
  Refresh,
} from '@mui/icons-material';
import axios from 'axios';

const API_BASE_URL = 'http://localhost:5000/api';

const statusToIcon = {
  online: CheckCircle,
  offline: Close,
  degraded: Warning,
  error: Error,
  unknown: HelpOutline,
};

const statusToColor = {
  online: 'success',
  offline: 'default',
  degraded: 'warning',
  error: 'error',
  unknown: 'default',
};

const severityToColor = {
  info: 'info',
  warning: 'warning',
  critical: 'error',
};

function SystemMonitor() {
  const theme = useTheme();
  const [monitorStatus, setMonitorStatus] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [healthStatus, setHealthStatus] = useState(null);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 3000);
    return () => clearInterval(interval);
  }, []);

  const fetchData = async () => {
    try {
      const [statusRes, alertsRes, healthRes] = await Promise.all([
        axios.get(`${API_BASE_URL}/monitor/status`),
        axios.get(`${API_BASE_URL}/monitor/alerts`),
        axios.get(`${API_BASE_URL}/health`),
      ]);
      
      setMonitorStatus(statusRes.data);
      setAlerts(alertsRes.data.alerts || []);
      setHealthStatus(healthRes.data);
    } catch (error) {
      console.error('Failed to fetch monitor data:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleAcknowledgeAlert = async (alertId) => {
    try {
      await axios.post(`${API_BASE_URL}/monitor/alerts/${alertId}/acknowledge`);
      fetchData();
    } catch (error) {
      console.error('Failed to acknowledge alert:', error);
    }
  };

  const handleResolveAlert = async (alertId) => {
    try {
      await axios.post(`${API_BASE_URL}/monitor/alerts/${alertId}/resolve`);
      fetchData();
    } catch (error) {
      console.error('Failed to resolve alert:', error);
    }
  };

  if (loading || !monitorStatus) {
    return (
      <Box sx={{ textAlign: 'center', mt: 4 }}>
        <CircularProgress />
        <Typography variant="h6" sx={{ mt: 2 }}>
          Loading system monitor...
        </Typography>
      </Box>
    );
  }

  const { components, active_alerts, overall_status } = monitorStatus;

  const componentInfo = {
    telescope_mount: { icon: Satellite, name: 'Telescope Mount' },
    camera: { icon: Camera, name: 'Camera' },
    filter_wheel: { icon: Visibility, name: 'Filter Wheel' },
    focuser: { icon: Visibility, name: 'Focuser' },
    weather_station: { icon: Cloud, name: 'Weather Station' },
    network: { icon: Wifi, name: 'Network' },
    power_supply: { icon: BatteryFull, name: 'Power Supply' },
    storage: { icon: Storage, name: 'Storage' },
  };

  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Typography variant="h4">
          <Timeline sx={{ verticalAlign: 'middle', mr: 2 }} />
          System Monitor
        </Typography>
        <IconButton onClick={fetchData}>
          <Refresh />
        </IconButton>
      </Box>

      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Grid container spacing={3} alignItems="center">
            <Grid item xs={12} sm={4}>
              <Box sx={{ display: 'flex', alignItems: 'center' }}>
                {(() => {
                  const Icon = statusToIcon[overall_status] || HelpOutline;
                  return (
                    <Icon
                      sx={{
                        fontSize: 48,
                        color: theme.palette[statusToColor[overall_status] || 'default'].main,
                        mr: 2,
                      }}
                    />
                  );
                })()}
                <Box>
                  <Typography variant="h6">Overall Status</Typography>
                  <Chip
                    label={overall_status?.toUpperCase() || 'UNKNOWN'}
                    color={statusToColor[overall_status] || 'default'}
                  />
                </Box>
              </Box>
            </Grid>
            <Grid item xs={12} sm={4}>
              <Typography variant="body2" color="text.secondary">
                Uptime
              </Typography>
              <Typography variant="h5">
                {healthStatus ? formatUptime(healthStatus.uptime_seconds) : '--:--:--'}
              </Typography>
            </Grid>
            <Grid item xs={12} sm={4}>
              <Typography variant="body2" color="text.secondary">
                Active Alerts
              </Typography>
              <Box sx={{ display: 'flex', alignItems: 'center' }}>
                <Notifications sx={{ mr: 1, color: alerts.length > 0 ? theme.palette.warning.main : 'inherit' }} />
                <Typography variant="h5" color={alerts.length > 0 ? 'error' : 'inherit'}>
                  {alerts.length}
                </Typography>
              </Box>
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      <Typography variant="h6" gutterBottom>
        Hardware Components
      </Typography>
      <Grid container spacing={2} sx={{ mb: 3 }}>
        {Object.entries(components || {}).map(([key, comp]) => {
          const info = componentInfo[key] || { icon: HelpOutline, name: key };
          const Icon = info.icon;
          
          return (
            <Grid item xs={12} sm={6} md={4} lg={3} key={key}>
              <Card
                sx={{
                  borderLeft: 4,
                  borderColor: theme.palette[statusToColor[comp.status] || 'default'].main,
                }}
              >
                <CardContent>
                  <Box sx={{ display: 'flex', alignItems: 'center', mb: 1 }}>
                    <Icon sx={{ mr: 1, color: theme.palette[statusToColor[comp.status] || 'default'].main }} />
                    <Typography variant="subtitle1" fontWeight="bold">
                      {info.name}
                    </Typography>
                  </Box>
                  <Chip
                    label={comp.status?.toUpperCase()}
                    size="small"
                    color={statusToColor[comp.status] || 'default'}
                    sx={{ mb: 1 }}
                  />
                  {comp.error_message && (
                    <Typography variant="caption" color="error">
                      {comp.error_message}
                    </Typography>
                  )}
                  {comp.metrics && (
                    <Box sx={{ mt: 1 }}>
                      {key === 'camera' && (
                        <>
                          <Typography variant="body2">
                            <Thermostat sx={{ fontSize: 14, mr: 0.5 }} />
                            Temp: {comp.metrics.temperature_c?.toFixed(1)}°C
                            {comp.metrics.target_temperature_c && ` / ${comp.metrics.target_temperature_c}°C`}
                          </Typography>
                          {comp.metrics.is_cooling && (
                            <Typography variant="body2" color="info.main">
                              Cooling: {comp.metrics.cooling_power_percent}%
                            </Typography>
                          )}
                          {comp.metrics.is_capturing && (
                            <Chip label="Capturing" color="primary" size="small" sx={{ mt: 0.5 }} />
                          )}
                        </>
                      )}
                      {key === 'weather_station' && (
                        <>
                          <Typography variant="body2">
                            Temp: {comp.metrics.temperature_c?.toFixed(1)}°C
                          </Typography>
                          <Typography variant="body2">
                            Humidity: {comp.metrics.humidity_percent?.toFixed(0)}%
                          </Typography>
                          <Typography variant="body2">
                            Wind: {comp.metrics.wind_speed_ms?.toFixed(1)} m/s
                          </Typography>
                          <Chip
                            label={comp.metrics.is_safe ? 'Safe' : 'Unsafe'}
                            color={comp.metrics.is_safe ? 'success' : 'error'}
                            size="small"
                            sx={{ mt: 0.5 }}
                          />
                        </>
                      )}
                      {key === 'storage' && (
                        <>
                          <Box sx={{ mb: 0.5 }}>
                            <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 0.5 }}>
                              <Typography variant="caption">
                                {comp.metrics.used_gb} GB / {comp.metrics.total_gb} GB
                              </Typography>
                              <Typography variant="caption">
                                {comp.metrics.free_percent?.toFixed(0)}% free
                              </Typography>
                            </Box>
                            <LinearProgress
                              variant="determinate"
                              value={100 - (comp.metrics.free_percent || 0)}
                              color={comp.metrics.free_percent < 15 ? 'error' : 'primary'}
                            />
                          </Box>
                        </>
                      )}
                      {key === 'power_supply' && (
                        <>
                          <Typography variant="body2">
                            Voltage: {comp.metrics.voltage_v?.toFixed(2)}V
                          </Typography>
                          <Typography variant="body2">
                            Power: {comp.metrics.power_w?.toFixed(1)}W
                          </Typography>
                          {comp.metrics.is_on_battery && (
                            <Chip
                              label={`Battery: ${comp.metrics.battery_percent}%`}
                              color={comp.metrics.battery_percent < 50 ? 'warning' : 'info'}
                              size="small"
                              sx={{ mt: 0.5 }}
                            />
                          )}
                        </>
                      )}
                      {key === 'network' && (
                        <>
                          <Typography variant="body2">
                            Ping: {comp.metrics.ping_ms?.toFixed(0)}ms
                          </Typography>
                          <Chip
                            label={comp.metrics.is_connected ? 'Connected' : 'Disconnected'}
                            color={comp.metrics.is_connected ? 'success' : 'error'}
                            size="small"
                            sx={{ mt: 0.5 }}
                          />
                        </>
                      )}
                      {key === 'telescope_mount' && (
                        <>
                          <Typography variant="body2">
                            RA: {comp.metrics.ra_position?.toFixed(4)}h
                          </Typography>
                          <Typography variant="body2">
                            Dec: {comp.metrics.dec_position?.toFixed(4)}°
                          </Typography>
                          {comp.metrics.is_slewing && (
                            <Chip label="Slewing" color="warning" size="small" sx={{ mt: 0.5, mr: 0.5 }} />
                          )}
                          {comp.metrics.is_tracking && (
                            <Chip label="Tracking" color="success" size="small" sx={{ mt: 0.5 }} />
                          )}
                          {comp.metrics.tracking_error_ra_arcsec !== undefined && (
                            <Typography variant="caption" color="text.secondary">
                              Tracking Error: RA={comp.metrics.tracking_error_ra_arcsec?.toFixed(2)}", 
                              Dec={comp.metrics.tracking_error_dec_arcsec?.toFixed(2)}"
                            </Typography>
                          )}
                        </>
                      )}
                    </Box>
                  )}
                </CardContent>
              </Card>
            </Grid>
          );
        })}
      </Grid>

      {alerts.length > 0 && (
        <>
          <Typography variant="h6" gutterBottom>
            <Notifications sx={{ verticalAlign: 'middle', mr: 1 }} />
            Active Alerts
          </Typography>
          <List>
            {alerts.map((alert) => (
              <Paper key={alert.alert_id} sx={{ mb: 1 }}>
                <ListItem
                  secondaryAction={
                    <Box>
                      {!alert.acknowledged && (
                        <Tooltip title="Acknowledge">
                          <IconButton
                            size="small"
                            onClick={() => handleAcknowledgeAlert(alert.alert_id)}
                          >
                            <Check />
                          </IconButton>
                        </Tooltip>
                      )}
                      <Tooltip title="Resolve">
                        <IconButton
                          size="small"
                          onClick={() => handleResolveAlert(alert.alert_id)}
                        >
                          <CheckCircle />
                        </IconButton>
                      </Tooltip>
                    </Box>
                  }
                >
                  <ListItemIcon>
                    {alert.severity === 'critical' ? (
                      <Error color="error" />
                    ) : alert.severity === 'warning' ? (
                      <Warning color="warning" />
                    ) : (
                      <Notifications color="info" />
                    )}
                  </ListItemIcon>
                  <ListItemText
                    primary={
                      <Box sx={{ display: 'flex', alignItems: 'center' }}>
                        <Typography variant="subtitle1" fontWeight="bold" sx={{ mr: 1 }}>
                          [{alert.component.toUpperCase()}]
                        </Typography>
                        <Chip
                          label={alert.severity.toUpperCase()}
                          size="small"
                          color={severityToColor[alert.severity] || 'default'}
                          sx={{ mr: 1 }}
                        />
                        {alert.acknowledged && (
                          <Chip label="Acknowledged" size="small" variant="outlined" />
                        )}
                      </Box>
                    }
                    secondary={
                      <>
                        <Typography variant="body2">{alert.message}</Typography>
                        <Typography variant="caption" color="text.secondary">
                          {new Date(alert.timestamp).toLocaleString()}
                        </Typography>
                      </>
                    }
                  />
                </ListItem>
              </Paper>
            ))}
          </List>
        </>
      )}
    </Box>
  );
}

function formatUptime(seconds) {
  if (!seconds) return '--:--:--';
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const secs = Math.floor(seconds % 60);
  return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
}

export default SystemMonitor;
