// GeoFire Monitor - Advanced Geospatial Fire Analysis
class FireDashboard {
    constructor() {
        this.data = {};
        this.map = null;
        this.charts = {};
        this.markers = [];
        this.layers = {};
        this.measurementLayer = null;
        this.measurementClickHandler = this.onMeasurementClick.bind(this);
        this.isMeasuring = false;
        this.measurementPoints = [];

        this.init();
    }

    async init() {
        try {
            this.showLoading();
            await this.loadData();
            this.setupEventListeners();
            this.initializeMap();
            this.createCharts();
            this.updateStats();
            this.updateLastUpdate();
            this.hideLoading();
        } catch (error) {
            console.error('Failed to initialize dashboard:', error);
            this.showNotification('Failed to load fire data. Please check the data pipeline.', 'error');
            this.hideLoading();
        }
    }

    showLoading() {
        document.getElementById('loadingOverlay').style.display = 'flex';
    }

    hideLoading() {
        document.getElementById('loadingOverlay').style.display = 'none';
    }

    showNotification(message, type = 'info') {
        const container = document.getElementById('notificationContainer');
        const notification = document.createElement('div');
        notification.className = `notification ${type}`;
        notification.innerHTML = `
            <div class="notification-content">
                <i class="fas fa-${type === 'success' ? 'check-circle' : type === 'error' ? 'exclamation-circle' : 'info-circle'}"></i>
                <span>${message}</span>
                <button class="notification-close">&times;</button>
            </div>
        `;

        container.appendChild(notification);

        // Auto remove after 5 seconds
        setTimeout(() => {
            if (notification.parentNode) {
                notification.remove();
            }
        }, 5000);

        // Close button
        notification.querySelector('.notification-close').addEventListener('click', () => {
            notification.remove();
        });
    }

    async loadData() {
        const dataFiles = [
            'global_summary',
            'fires_by_region',
            'top_fires_by_frp',
            'high_confidence_fires',
            'fires_near_cities',
            'day_night_split',
            'sensor_comparison'
        ];

        for (const file of dataFiles) {
            try {
                const response = await fetch(`/api/data/${file}`);
                if (response.ok) {
                    const csvText = await response.text();
                    this.data[file] = this.parseCSV(csvText);
                }
            } catch (error) {
                console.warn(`Failed to load ${file}:`, error);
            }
        }

        // Load fire location data from API
        try {
            const response = await fetch('/api/fires');
            if (response.ok) {
                this.fireData = await response.json();
            }
        } catch (error) {
            console.warn('Failed to load fire location data:', error);
        }
    }

    parseCSV(csvText) {
        const lines = csvText.trim().split('\n');
        const headers = lines[0].split(',').map(h => h.replace(/"/g, '').trim());
        const rows = lines.slice(1).map(line => {
            const values = line.split(',').map(v => v.replace(/"/g, '').trim());
            const obj = {};
            headers.forEach((header, index) => {
                obj[header] = values[index] || '';
            });
            return obj;
        });
        return rows;
    }

    setupEventListeners() {
        // Sidebar toggles
        document.getElementById('layersToggle').addEventListener('click', () => {
            document.querySelector('.left-sidebar').classList.toggle('collapsed');
        });

        document.getElementById('analyticsToggle').addEventListener('click', () => {
            document.querySelector('.right-sidebar').classList.toggle('collapsed');
        });

        // Layer controls
        document.getElementById('activeFiresLayer').addEventListener('change', (e) => {
            this.toggleLayer('fires', e.target.checked);
        });

        document.getElementById('heatMapLayer').addEventListener('change', (e) => {
            this.toggleLayer('heatmap', e.target.checked);
        });

        document.getElementById('cityBuffersLayer').addEventListener('change', (e) => {
            this.toggleLayer('cityBuffers', e.target.checked);
        });

        document.getElementById('fireClustersLayer').addEventListener('change', (e) => {
            this.toggleLayer('fireClusters', e.target.checked);
        });

        // Base map controls
        document.querySelectorAll('input[name="basemap"]').forEach(radio => {
            radio.addEventListener('change', (e) => {
                this.changeBaseMap(e.target.value);
            });
        });

        // Map controls
        document.getElementById('zoomIn').addEventListener('click', () => {
            this.map.zoomIn();
        });

        document.getElementById('zoomOut').addEventListener('click', () => {
            this.map.zoomOut();
        });

        document.getElementById('fullscreenBtn').addEventListener('click', () => {
            this.toggleFullscreen();
        });

        // Measurement tools
        document.getElementById('measureDistance').addEventListener('click', () => {
            this.startMeasurement('distance');
        });

        document.getElementById('measureArea').addEventListener('click', () => {
            this.startMeasurement('area');
        });

        // Filters
        document.getElementById('regionFilter').addEventListener('change', () => this.updateMap());
        document.getElementById('sourceFilter').addEventListener('change', () => this.updateMap());
        document.getElementById('frpRange').addEventListener('input', (e) => {
            document.getElementById('frpValue').textContent = e.target.value + '+';
            this.updateMap();
        });

        // Layer refresh
        document.getElementById('refreshFires').addEventListener('click', () => {
            this.refreshFireData();
        });

        // Search
        document.getElementById('locationSearch').addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                this.searchLocation(e.target.value);
            }
        });

        document.querySelector('.search-btn').addEventListener('click', () => {
            const query = document.getElementById('locationSearch').value;
            this.searchLocation(query);
        });
    }

    initializeMap() {
        // Initialize map with default view
        this.map = L.map('fireMap', {
            center: [20, 0],
            zoom: 2,
            zoomControl: false // We'll add custom controls
        });

        // Add default base layer
        this.addBaseLayer('osm');

        // Initialize layers object
        this.layers = {
            fires: L.layerGroup().addTo(this.map),
            heatmap: L.layerGroup(),
            cityBuffers: L.layerGroup(),
            fireClusters: L.layerGroup()
        };

        // Add measurement layer
        this.measurementLayer = L.layerGroup().addTo(this.map);

        this.updateMap();
    }

    addBaseLayer(type) {
        // Remove existing base layer
        this.map.eachLayer((layer) => {
            if (layer instanceof L.TileLayer) {
                this.map.removeLayer(layer);
            }
        });

        let tileLayer;
        switch (type) {
            case 'satellite':
                tileLayer = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
                    attribution: '© Esri &mdash; Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS User Community'
                });
                break;
            case 'terrain':
                tileLayer = L.tileLayer('https://stamen-tiles-{s}.a.ssl.fastly.net/terrain/{z}/{x}/{y}{r}.{ext}', {
                    attribution: 'Map tiles by <a href="http://stamen.com">Stamen Design</a>, <a href="http://creativecommons.org/licenses/by/3.0">CC BY 3.0</a> &mdash; Map data &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
                    subdomains: 'abcd',
                    ext: 'png'
                });
                break;
            default: // osm
                tileLayer = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                    attribution: '© OpenStreetMap contributors'
                });
        }

        tileLayer.addTo(this.map);
    }

    changeBaseMap(type) {
        this.addBaseLayer(type);
        this.showNotification(`Base map changed to ${type}`, 'success');
    }

    toggleLayer(layerName, visible) {
        if (visible) {
            this.layers[layerName].addTo(this.map);
            if (layerName === 'heatmap' && this.fireData) {
                this.renderHeatMapLayer(this.fireData);
            }
            if (layerName === 'cityBuffers' && this.fireData) {
                this.renderCityBuffersLayer(this.fireData);
            }
            if (layerName === 'fireClusters' && this.fireData) {
                this.renderFireClustersLayer(this.fireData);
            }
        } else {
            this.map.removeLayer(this.layers[layerName]);
        }
    }

    async updateMap() {
        this.layers.fires.clearLayers();
        this.layers.heatmap.clearLayers();
        this.layers.cityBuffers.clearLayers();
        this.layers.fireClusters.clearLayers();

        const regionFilter = document.getElementById('regionFilter').value;
        const sourceFilter = document.getElementById('sourceFilter').value;
        const minFrp = parseInt(document.getElementById('frpRange').value);

        try {
            const params = new URLSearchParams({
                region: regionFilter,
                source: sourceFilter,
                minFrp: minFrp
            });

            const response = await fetch(`/api/fires?${params}`);
            if (!response.ok) throw new Error('Failed to fetch fire data');

            const fireData = await response.json();

            fireData.forEach(fire => {
                const marker = this.createFireMarker(fire);
                this.layers.fires.addLayer(marker);
            });

            if (document.getElementById('heatMapLayer').checked) {
                this.renderHeatMapLayer(fireData);
            }
            if (document.getElementById('cityBuffersLayer').checked) {
                this.renderCityBuffersLayer(fireData);
            }
            if (document.getElementById('fireClustersLayer').checked) {
                this.renderFireClustersLayer(fireData);
            }

            this.updateStats();
        } catch (error) {
            console.error('Failed to update map:', error);
            this.showNotification('Failed to update fire data', 'error');
        }
    }

    createFireMarker(fire) {
        const intensity = fire.frp > 300 ? 'high' : fire.frp > 100 ? 'medium' : 'low';
        const color = this.getIntensityColor(intensity);

        const marker = L.circleMarker([fire.latitude, fire.longitude], {
            color,
            fillColor: color,
            fillOpacity: 0.8,
            radius: Math.min(fire.frp / 20 + 4, 18),
            weight: 2
        });

        marker.bindPopup(`
            <div class="fire-popup">
                <h4>Active Fire Detected</h4>
                <p><strong>Location:</strong> ${fire.latitude.toFixed(3)}, ${fire.longitude.toFixed(3)}</p>
                <p><strong>FRP:</strong> ${fire.frp.toFixed(1)} MW</p>
                <p><strong>Region:</strong> ${fire.region.replace('_', ' ')}</p>
                <p><strong>Source:</strong> ${fire.source}</p>
                <p><strong>Confidence:</strong> ${fire.confidence}</p>
            </div>
        `);

        return marker;
    }

    getIntensityColor(intensity) {
        switch (intensity) {
            case 'high': return '#ef4444';
            case 'medium': return '#fbbf24';
            case 'low': return '#38bdf8';
            default: return '#38bdf8';
        }
    }

    renderHeatMapLayer(fireData) {
        this.layers.heatmap.clearLayers();
        fireData.forEach(fire => {
            const radius = Math.min(fire.frp * 150, 120000);
            L.circle([fire.latitude, fire.longitude], {
                color: 'transparent',
                fillColor: 'rgba(239, 68, 68, 0.18)',
                fillOpacity: 0.4,
                radius
            }).addTo(this.layers.heatmap);
        });
    }

    renderCityBuffersLayer(fireData) {
        this.layers.cityBuffers.clearLayers();
        const cityPoints = (this.data.fires_near_cities || []).filter(d => d.latitude && d.longitude);

        if (cityPoints.length > 0) {
            cityPoints.slice(0, 6).forEach(alert => {
                L.circle([alert.latitude, alert.longitude], {
                    color: '#7c3aed',
                    fillColor: 'rgba(124, 58, 237, 0.12)',
                    fillOpacity: 0.18,
                    weight: 3,
                    radius: (alert.distance_km ? alert.distance_km * 1000 : 25000)
                }).bindPopup(`<strong>Risk Zone</strong><br>${alert.city || 'City Area'}<br>Distance: ${alert.distance_km || 'N/A'} km`).addTo(this.layers.cityBuffers);
            });
            return;
        }

        const highRisk = fireData
            .sort((a, b) => b.frp - a.frp)
            .slice(0, 5);

        highRisk.forEach(fire => {
            L.circle([fire.latitude, fire.longitude], {
                color: '#7c3aed',
                fillColor: 'rgba(124, 58, 237, 0.12)',
                fillOpacity: 0.18,
                weight: 3,
                radius: 25000
            }).bindPopup(`<strong>Risk Buffer</strong><br>FRP: ${fire.frp.toFixed(1)} MW`).addTo(this.layers.cityBuffers);
        });
    }

    renderFireClustersLayer(fireData) {
        this.layers.fireClusters.clearLayers();
        const clusters = {};

        fireData.forEach(fire => {
            const key = `${Math.round(fire.latitude * 5) / 5}_${Math.round(fire.longitude * 5) / 5}`;
            clusters[key] = clusters[key] || { points: [], lat: 0, lon: 0 };
            clusters[key].points.push(fire);
            clusters[key].lat += fire.latitude;
            clusters[key].lon += fire.longitude;
        });

        Object.values(clusters).forEach(cluster => {
            const count = cluster.points.length;
            const center = [cluster.lat / count, cluster.lon / count];
            L.circleMarker(center, {
                radius: Math.min(12 + count * 0.75, 30),
                color: '#22d3ee',
                fillColor: '#22d3ee',
                fillOpacity: 0.35,
                weight: 2
            }).bindPopup(`<strong>Cluster</strong><br>Detections: ${count}`).addTo(this.layers.fireClusters);
        });
    }

    startMeasurement(type) {
        if (this.isMeasuring) {
            this.stopMeasurement();
            return;
        }

        this.isMeasuring = true;
        this.measurementType = type;
        this.measurementPoints = [];

        this.showNotification(`Click on the map to ${type === 'distance' ? 'measure distance' : 'measure area'}`, 'info');
        this.map.on('click', this.measurementClickHandler);
        document.getElementById('fireMap').style.cursor = 'crosshair';
    }

    onMeasurementClick(e) {
        this.measurementPoints.push(e.latlng);

        if (this.measurementType === 'distance' && this.measurementPoints.length === 2) {
            this.finishDistanceMeasurement();
        } else if (this.measurementType === 'area' && this.measurementPoints.length >= 3) {
            this.finishAreaMeasurement();
        }
    }

    finishDistanceMeasurement() {
        const [p1, p2] = this.measurementPoints;
        const distance = this.map.distance(p1, p2);
        const distanceKm = (distance / 1000).toFixed(2);

        this.showNotification(`Distance: ${distanceKm} km`, 'success');
        L.polyline([p1, p2], { color: '#7c3aed', weight: 4 }).addTo(this.measurementLayer);

        this.stopMeasurement();
    }

    finishAreaMeasurement() {
        const area = L.GeometryUtil.geodesicArea(this.measurementPoints);
        const areaKm2 = (area / 1000000).toFixed(2);

        this.showNotification(`Area: ${areaKm2} km²`, 'success');
        L.polygon(this.measurementPoints, {
            color: '#7c3aed',
            fillColor: '#7c3aed',
            fillOpacity: 0.16,
            weight: 3
        }).addTo(this.measurementLayer);

        this.stopMeasurement();
    }

    stopMeasurement() {
        this.isMeasuring = false;
        this.map.off('click', this.measurementClickHandler);
        document.getElementById('fireMap').style.cursor = '';
    }

    toggleFullscreen() {
        if (!document.fullscreenElement) {
            document.documentElement.requestFullscreen();
        } else {
            document.exitFullscreen();
        }
    }

    searchLocation(query) {
        if (!query.trim()) return;

        // Simple geocoding - in production, use a proper geocoding service
        fetch(`https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(query)}`)
            .then(response => response.json())
            .then(data => {
                if (data.length > 0) {
                    const result = data[0];
                    this.map.setView([result.lat, result.lon], 10);
                    this.showNotification(`Found location: ${result.display_name}`, 'success');
                } else {
                    this.showNotification('Location not found', 'error');
                }
            })
            .catch(error => {
                console.error('Geocoding error:', error);
                this.showNotification('Failed to search location', 'error');
            });
    }

    async refreshFireData() {
        this.showNotification('Refreshing fire data...', 'info');
        await this.loadData();
        this.updateMap();
        this.updateStats();
        this.updateCharts();
        this.showNotification('Fire data refreshed', 'success');
    }

    createCharts() {
        this.createRegionChart();
        this.createDayNightChart();
    }

    createRegionChart() {
        const ctx = document.getElementById('regionChart').getContext('2d');
        const regionData = this.data.fires_by_region || [];

        const labels = regionData.map(d => d.region || d.region_name);
        const values = regionData.map(d => parseInt(d.fire_count || d.count || 0));

        this.charts.region = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Fire Count',
                    data: values,
                    backgroundColor: 'rgba(37, 99, 235, 0.6)',
                    borderColor: 'rgba(37, 99, 235, 1)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: { precision: 0 }
                    }
                }
            }
        });
    }

    createDayNightChart() {
        const ctx = document.getElementById('dayNightChart').getContext('2d');
        const dayNightData = this.data.day_night_split || [];

        const labels = dayNightData.map(d => d.period === 'D' ? 'Daytime' : 'Nighttime');
        const values = dayNightData.map(d => parseInt(d.fire_count || 0));

        this.charts.dayNight = new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: labels,
                datasets: [{
                    data: values,
                    backgroundColor: [
                        'rgba(251, 191, 36, 0.8)',
                        'rgba(30, 41, 59, 0.8)'
                    ],
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: { position: 'bottom' }
                }
            }
        });
    }

    updateCharts() {
        if (this.charts.region) {
            this.charts.region.update();
        }
        if (this.charts.dayNight) {
            this.charts.dayNight.update();
        }
    }

    updateStats() {
        const summary = this.data.global_summary?.[0] || {};

        document.getElementById('totalFires').textContent =
            (summary.total_fire_detections || summary.total_fires || '0').toLocaleString();

        document.getElementById('totalFRP').textContent =
            Math.round(summary.total_frp_mw || summary.total_frp || 0).toLocaleString() + ' MW';

        document.getElementById('regionsAffected').textContent =
            summary.regions_affected || this.data.fires_by_region?.length || '0';

        // Update alerts
        this.updateAlerts();
    }

    updateAlerts() {
        const alertsList = document.getElementById('alertsList');
        const cityAlerts = this.data.fires_near_cities || [];

        alertsList.innerHTML = '';

        if (cityAlerts.length === 0) {
            alertsList.innerHTML = '<p class="no-alerts">No proximity alerts at this time</p>';
            return;
        }

        cityAlerts.slice(0, 5).forEach(alert => {
            const alertItem = document.createElement('div');
            alertItem.className = 'alert-item danger';
            alertItem.innerHTML = `
                <div class="alert-content">
                    <strong>${alert.city || 'Unknown City'}</strong>
                    <div class="alert-details">
                        Distance: ${alert.distance_km || 'N/A'} km<br>
                        FRP: ${alert.frp || 'N/A'} MW
                    </div>
                </div>
            `;
            alertsList.appendChild(alertItem);
        });
    }

    updateLastUpdate() {
        const now = new Date();
        document.getElementById('lastUpdate').textContent =
            now.toLocaleString();
    }
}

// Initialize dashboard when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new FireDashboard();
});