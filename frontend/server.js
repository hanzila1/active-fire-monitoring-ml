const express = require('express');
const cors = require('cors');
const path = require('path');
const fs = require('fs');

const app = express();
const PORT = process.env.PORT || 3000;

// Middleware
app.use(cors());
app.use(express.json());
app.use(express.static(path.join(__dirname)));

// Serve data files
app.get('/api/data/:filename', (req, res) => {
    const filename = req.params.filename;
    const filePath = path.join(__dirname, '..', 'data', 'enriched', `${filename}.csv`);

    if (fs.existsSync(filePath)) {
        res.sendFile(filePath);
    } else {
        res.status(404).json({ error: 'Data file not found' });
    }
});

// API endpoint to get all available data files
app.get('/api/data', (req, res) => {
    const dataDir = path.join(__dirname, '..', 'data', 'enriched');

    if (!fs.existsSync(dataDir)) {
        return res.json({ files: [] });
    }

    const files = fs.readdirSync(dataDir)
        .filter(file => file.endsWith('.csv'))
        .map(file => file.replace('.csv', ''));

    res.json({ files });
});

// API endpoint to get fire locations (simplified - in production you'd convert parquet)
app.get('/api/fires', (req, res) => {
    // This is a simplified version. In production, you'd:
    // 1. Read parquet files
    // 2. Convert to JSON
    // 3. Apply filters
    // 4. Return paginated results

    const sampleFires = [
        { latitude: 34.052, longitude: -118.244, frp: 150, region: 'north_america', source: 'VIIRS', confidence: 'high' },
        { latitude: -23.550, longitude: -46.633, frp: 200, region: 'south_america', source: 'MODIS', confidence: 'nominal' },
        { latitude: 28.704, longitude: 77.102, frp: 300, region: 'asia', source: 'VIIRS', confidence: 'high' },
        { latitude: 6.524, longitude: 3.379, frp: 180, region: 'africa', source: 'MODIS', confidence: 'nominal' },
        { latitude: -33.869, longitude: 151.209, frp: 120, region: 'oceania', source: 'VIIRS', confidence: 'low' },
        { latitude: 51.507, longitude: -0.128, frp: 80, region: 'europe', source: 'MODIS', confidence: 'nominal' },
        { latitude: 39.906, longitude: 116.391, frp: 250, region: 'asia', source: 'VIIRS', confidence: 'high' },
        { latitude: 55.751, longitude: 37.618, frp: 90, region: 'europe', source: 'MODIS', confidence: 'low' },
        { latitude: 30.033, longitude: 31.233, frp: 160, region: 'africa', source: 'VIIRS', confidence: 'nominal' },
        { latitude: -34.604, longitude: -58.382, frp: 110, region: 'south_america', source: 'MODIS', confidence: 'low' }
    ];

    // Generate more sample data
    for (let i = 0; i < 90; i++) {
        const regions = ['asia', 'africa', 'europe', 'north_america', 'south_america', 'oceania'];
        const region = regions[Math.floor(Math.random() * regions.length)];

        let lat, lon;
        switch (region) {
            case 'asia':
                lat = Math.random() * 50;
                lon = 60 + Math.random() * 90;
                break;
            case 'africa':
                lat = -35 + Math.random() * 73;
                lon = -18 + Math.random() * 70;
                break;
            case 'europe':
                lat = 35 + Math.random() * 37;
                lon = -25 + Math.random() * 70;
                break;
            case 'north_america':
                lat = 15 + Math.random() * 60;
                lon = -170 + Math.random() * 120;
                break;
            case 'south_america':
                lat = -60 + Math.random() * 75;
                lon = -82 + Math.random() * 48;
                break;
            case 'oceania':
                lat = -50 + Math.random() * 60;
                lon = 110 + Math.random() * 70;
                break;
        }

        sampleFires.push({
            latitude: lat,
            longitude: lon,
            frp: Math.random() * 500 + 10,
            region: region,
            source: Math.random() > 0.5 ? 'VIIRS' : 'MODIS',
            confidence: ['low', 'nominal', 'high'][Math.floor(Math.random() * 3)]
        });
    }

    // Apply filters if provided
    let filteredFires = sampleFires;

    if (req.query.region && req.query.region !== 'all') {
        filteredFires = filteredFires.filter(fire => fire.region === req.query.region);
    }

    if (req.query.source && req.query.source !== 'all') {
        filteredFires = filteredFires.filter(fire => fire.source === req.query.source);
    }

    if (req.query.minFrp) {
        const minFrp = parseFloat(req.query.minFrp);
        filteredFires = filteredFires.filter(fire => fire.frp >= minFrp);
    }

    res.json(filteredFires);
});

// Health check endpoint
app.get('/api/health', (req, res) => {
    res.json({
        status: 'healthy',
        timestamp: new Date().toISOString(),
        version: '1.0.0'
    });
});

// Catch all handler: send back index.html for client-side routing
app.get('*', (req, res) => {
    res.sendFile(path.join(__dirname, 'index.html'));
});

app.listen(PORT, () => {
    console.log(`🚀 Active Fire Monitoring Dashboard running on http://localhost:${PORT}`);
    console.log(`📊 Data API available at http://localhost:${PORT}/api`);
    console.log(`🔥 Fire data endpoint: http://localhost:${PORT}/api/fires`);
});