import React, { useState, useEffect } from 'react';
import { Routes, Route } from 'react-router-dom';
import {
  Box,
  Drawer,
  AppBar,
  Toolbar,
  Typography,
  IconButton,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  useTheme,
  useMediaQuery,
  Chip,
} from '@mui/material';
import {
  Menu as MenuIcon,
  ChevronLeft as ChevronLeftIcon,
  Satellite as SatelliteIcon,
  Search as SearchIcon,
  Camera as CameraIcon,
  Image as ImageIcon,
  History as HistoryIcon,
  Timeline as TimelineIcon,
  Settings as SettingsIcon,
  Notifications as NotificationsIcon,
} from '@mui/icons-material';
import { telescopeApi } from './services/api';
import ControlPanel from './components/ControlPanel';
import TargetSelector from './components/TargetSelector';
import CameraSettings from './components/CameraSettings';
import ImageViewer from './components/ImageViewer';
import ObservationLog from './components/ObservationLog';
import SystemMonitor from './components/SystemMonitor';
import AdvancedExposure from './components/AdvancedExposure';

const drawerWidth = 240;

function App() {
  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down('sm'));
  const [drawerOpen, setDrawerOpen] = useState(!isMobile);
  const [telescopeStatus, setTelescopeStatus] = useState(null);

  useEffect(() => {
    fetchStatus();
    const interval = setInterval(fetchStatus, 2000);
    return () => clearInterval(interval);
  }, []);

  const fetchStatus = async () => {
    try {
      const response = await telescopeApi.getStatus();
      setTelescopeStatus(response.data);
    } catch (error) {
      console.error('Failed to fetch status:', error);
    }
  };

  const menuItems = [
    { text: 'Control Panel', icon: <SatelliteIcon />, path: '/' },
    { text: 'Target Selection', icon: <SearchIcon />, path: '/targets' },
    { text: 'Camera Settings', icon: <CameraIcon />, path: '/camera' },
    { text: 'Advanced Exposure', icon: <SettingsIcon />, path: '/advanced-exposure' },
    { text: 'Image Viewer', icon: <ImageIcon />, path: '/images' },
    { text: 'Observation Log', icon: <HistoryIcon />, path: '/log' },
    { text: 'System Monitor', icon: <TimelineIcon />, path: '/monitor' },
  ];

  const drawer = (
    <div>
      <Toolbar>
        <IconButton
          onClick={() => setDrawerOpen(false)}
          sx={{ display: { sm: 'none' } }}
        >
          <ChevronLeftIcon />
        </IconButton>
      </Toolbar>
      <List>
        {menuItems.map((item) => (
          <ListItem
            button
            key={item.text}
            component="a"
            href={item.path}
            sx={{
              '&.active': {
                backgroundColor: theme.palette.action.selected,
              },
            }}
          >
            <ListItemIcon sx={{ color: theme.palette.text.secondary }}>
              {item.icon}
            </ListItemIcon>
            <ListItemText primary={item.text} />
          </ListItem>
        ))}
      </List>
    </div>
  );

  return (
    <Box sx={{ display: 'flex' }}>
      <AppBar
        position="fixed"
        sx={{
          zIndex: theme.zIndex.drawer + 1,
          transition: theme.transitions.create(['width', 'margin'], {
            easing: theme.transitions.easing.sharp,
            duration: theme.transitions.duration.leavingScreen,
          }),
          ...(drawerOpen && {
            marginLeft: drawerWidth,
            width: `calc(100% - ${drawerWidth}px)`,
            transition: theme.transitions.create(['width', 'margin'], {
              easing: theme.transitions.easing.sharp,
              duration: theme.transitions.duration.enteringScreen,
            }),
          }),
        }}
      >
        <Toolbar>
          <IconButton
            color="inherit"
            edge="start"
            onClick={() => setDrawerOpen(!drawerOpen)}
            sx={{ mr: 2, ...(drawerOpen && { display: { sm: 'none' } }) }}
          >
            <MenuIcon />
          </IconButton>
          <Typography variant="h6" noWrap component="div" sx={{ flexGrow: 1 }}>
            Telescope Control Platform
          </Typography>
          {telescopeStatus && (
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
              <Typography variant="body2" color="inherit">
                RA: {telescopeStatus.telescope_position.ra.toFixed(2)}h
              </Typography>
              <Typography variant="body2" color="inherit">
                Dec: {telescopeStatus.telescope_position.dec.toFixed(2)}°
              </Typography>
              <Typography
                variant="body2"
                sx={{
                  color: telescopeStatus.is_tracking
                    ? theme.palette.success.main
                    : theme.palette.text.secondary,
                }}
              >
                {telescopeStatus.is_tracking ? '● Tracking' : '○ Idle'}
              </Typography>
            </Box>
          )}
        </Toolbar>
      </AppBar>

      <Drawer
        variant={isMobile ? 'temporary' : 'permanent'}
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        sx={{
          width: drawerWidth,
          flexShrink: 0,
          '& .MuiDrawer-paper': {
            width: drawerWidth,
            boxSizing: 'border-box',
          },
        }}
      >
        {drawer}
      </Drawer>

      <Box
        component="main"
        sx={{
          flexGrow: 1,
          p: 3,
          mt: 8,
          backgroundColor: theme.palette.background.default,
          minHeight: '100vh',
        }}
      >
        <Routes>
          <Route
            path="/"
            element={<ControlPanel telescopeStatus={telescopeStatus} />}
          />
          <Route
            path="/targets"
            element={<TargetSelector telescopeStatus={telescopeStatus} />}
          />
          <Route
            path="/camera"
            element={<CameraSettings telescopeStatus={telescopeStatus} />}
          />
          <Route
            path="/advanced-exposure"
            element={<AdvancedExposure />}
          />
          <Route path="/images" element={<ImageViewer />} />
          <Route path="/log" element={<ObservationLog />} />
          <Route path="/monitor" element={<SystemMonitor />} />
        </Routes>
      </Box>
    </Box>
  );
}

export default App;
