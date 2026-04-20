# Active Fire Monitoring Dashboard - Modern Frontend

A modern, responsive web dashboard for visualizing global fire monitoring data from NASA FIRMS satellites.

## Features

- **📊 Interactive Dashboard**: Real-time overview of global fire statistics
- **🗺️ Interactive Map**: Visualize fire locations with filtering capabilities
- **📈 Analytics Charts**: Multiple chart types showing fire patterns and trends
- **🚨 Proximity Alerts**: City proximity warnings for major urban areas
- **📱 Responsive Design**: Works on desktop, tablet, and mobile devices
- **⚡ Modern Tech Stack**: Vanilla JavaScript, HTML5, CSS3, Chart.js, Leaflet

## Technology Stack

- **Frontend**: HTML5, CSS3, Vanilla JavaScript (ES6+)
- **Maps**: Leaflet.js with OpenStreetMap tiles
- **Charts**: Chart.js for data visualization
- **Backend**: Node.js with Express.js
- **Styling**: Modern CSS with Grid, Flexbox, and CSS Variables

## Quick Start

### Prerequisites
- Node.js (v14 or higher)
- npm or yarn

### Installation

1. Navigate to the frontend directory:
```bash
cd frontend
```

2. Install dependencies:
```bash
npm install
```

3. Start the development server:
```bash
npm start
```

4. Open your browser and go to:
```
http://localhost:3000
```

## Project Structure

```
frontend/
├── index.html          # Main HTML structure
├── styles.css          # Modern CSS styling
├── app.js             # Main JavaScript application
├── server.js          # Express.js backend server
├── package.json       # Node.js dependencies
└── README.md          # This file
```

## API Endpoints

The backend provides the following API endpoints:

- `GET /api/health` - Health check
- `GET /api/data` - List available data files
- `GET /api/data/:filename` - Get specific CSV data file
- `GET /api/fires` - Get fire location data with filtering

### Fire Data API Parameters

- `region` - Filter by region (asia, africa, europe, etc.)
- `source` - Filter by satellite source (VIIRS, MODIS)
- `minFrp` - Minimum Fire Radiative Power filter

Example:
```
GET /api/fires?region=asia&source=VIIRS&minFrp=100
```

## Features Overview

### 1. Overview Dashboard
- Total active fires count
- Total radiative power (MW)
- Regions affected
- City proximity alerts

### 2. Interactive Fire Map
- Real-time fire locations
- Color-coded by intensity
- Clickable markers with details
- Filtering by region, source, and FRP

### 3. Analytics Section
- Fires by region (bar chart)
- Day vs night distribution (doughnut chart)
- Fire intensity trends (line chart)
- Sensor comparison (dual-axis chart)
- Confidence levels (pie chart)

### 4. Proximity Alerts
- Cities within 100km of active fires
- Alert severity levels
- Fire details and locations

## Data Sources

The dashboard visualizes data from:
- **NASA FIRMS VIIRS**: Visible Infrared Imaging Radiometer Suite
- **NASA FIRMS MODIS**: Moderate Resolution Imaging Spectroradiometer

Data includes:
- Geographic coordinates (latitude/longitude)
- Fire Radiative Power (FRP) in megawatts
- Detection confidence levels
- Satellite source information
- Regional classifications

## Development

### Available Scripts

- `npm start` - Start the development server
- `npm run dev` - Start with auto-reload (requires nodemon)

### Building for Production

The application is designed to run directly from the development server. For production deployment:

1. Set the `NODE_ENV` environment variable to `production`
2. Configure a reverse proxy (nginx/apache) for the `/api` routes
3. Set up proper CORS policies
4. Implement rate limiting and security measures

## Browser Support

- Chrome 70+
- Firefox 65+
- Safari 12+
- Edge 79+

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## License

This project is part of the Active Fire Monitoring Pipeline and follows the same licensing terms.

## Data Attribution

Fire data provided by NASA FIRMS. Please cite NASA FIRMS when using this data for publications or presentations.