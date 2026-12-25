"""Geographic map HUD with live vehicle tracking and selectable imagery."""

import math
import os

from PySide6.QtCore import QSize, QUrl
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

try:
    from PySide6.QtWebEngineCore import QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
except ImportError:
    QWebEngineSettings = None
    QWebEngineView = None


_MAP_HTML = r"""<!doctype html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>
html,body,#map{height:100%;width:100%;margin:0;background:#07131c}
.leaflet-container{background:#07131c;font-family:monospace}
.leaflet-control-attribution{background:rgba(3,12,19,.78)!important;color:#8daab6!important}
.leaflet-control-attribution a{color:#55eaff!important}
.leaflet-control-zoom a{background:#081b27!important;color:#55eaff!important;border:1px solid #286071!important}
.vehicle-icon{width:34px;height:34px;position:relative}
.vehicle-dot{position:absolute;left:12px;top:12px;width:10px;height:10px;border-radius:50%;
 background:#ff304b;border:2px solid #fff;box-shadow:0 0 7px #ff304b,0 0 18px #ff304b,0 0 30px #ff304b}
.vehicle-ring{position:absolute;inset:1px;border:2px solid rgba(255,48,75,.9);border-radius:50%;
 box-shadow:0 0 12px #ff304b;animation:pulse 1.1s ease-out infinite}
.vehicle-arrow{position:absolute;left:13px;top:-2px;width:0;height:0;
 border-left:5px solid transparent;border-right:5px solid transparent;border-bottom:12px solid #ff5268;
 filter:drop-shadow(0 0 4px #ff304b)}
@keyframes pulse{0%{transform:scale(.55);opacity:1}100%{transform:scale(1.55);opacity:0}}
.hud-tag{position:absolute;z-index:800;top:10px;left:50%;transform:translateX(-50%);
 padding:5px 10px;border:1px solid rgba(85,234,255,.65);background:rgba(3,17,27,.78);
 color:#75efff;letter-spacing:2px;font:700 10px monospace;white-space:nowrap;
 box-shadow:0 0 12px rgba(85,234,255,.2);pointer-events:none}
.hud-crosshair{position:absolute;z-index:800;left:50%;top:50%;width:26px;height:26px;
 transform:translate(-50%,-50%);pointer-events:none;opacity:.55}
.hud-crosshair:before,.hud-crosshair:after{content:'';position:absolute;background:#55eaff}
.hud-crosshair:before{width:26px;height:1px;top:13px}.hud-crosshair:after{height:26px;width:1px;left:13px}
.leaflet-tile{filter:saturate(.82) contrast(1.08) brightness(.83)}
</style></head><body>
<div id="map"></div><div class="hud-tag" id="mapStatus">GPS HOME NOT SET · MAP PREVIEW</div>
<div class="hud-crosshair"></div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
(function(){
 if(!window.L){document.getElementById('mapStatus').textContent='MAP LIBRARY UNAVAILABLE';return;}
 const map=L.map('map',{zoomControl:true,attributionControl:true}).setView([20,0],2);
 const street=L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{
   maxZoom:19,attribution:'© OpenStreetMap contributors'});
 const satellite=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{
   maxZoom:19,attribution:'Imagery © Esri'});
 street.addTo(map);
 L.control.layers({'STREET MAP':street,'SATELLITE':satellite},{},{position:'topright',collapsed:false}).addTo(map);
 const icon=L.divIcon({className:'',html:'<div class="vehicle-icon"><div class="vehicle-ring"></div><div class="vehicle-arrow"></div><div class="vehicle-dot"></div></div>',iconSize:[34,34],iconAnchor:[17,17]});
 const marker=L.marker([0,0],{icon}).addTo(map);
 let origin=null, firstFix=true;
 window.setMapHome=function(lat,lon){
   if(!Number.isFinite(lat)||!Number.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180)return false;
   origin={lat,lon};map.setView([lat,lon],17);marker.setLatLng([lat,lon]);
   document.getElementById('mapStatus').textContent='GNSS SIMULATION · HOME '+lat.toFixed(5)+', '+lon.toFixed(5);
   firstFix=false;return true;
 };
 window.setVehiclePosition=function(east,north,alt,heading){
   if(!origin||![east,north,alt,heading].every(Number.isFinite))return;
   const lat=origin.lat+north/111320;
   const lon=origin.lon+east/(111320*Math.max(.01,Math.cos(origin.lat*Math.PI/180)));
   marker.setLatLng([lat,lon]);
   const el=marker.getElement();if(el){const arrow=el.querySelector('.vehicle-arrow');if(arrow)arrow.style.transform='rotate('+heading+'deg)';}
   document.getElementById('mapStatus').textContent='GNSS SIM · '+lat.toFixed(6)+', '+lon.toFixed(6)+' · ALT '+alt.toFixed(1)+' M';
   if(firstFix){map.setView([lat,lon],17);firstFix=false;}
 };
 window.setMapHome(0,0);
 document.getElementById('mapStatus').textContent='SET GPS HOME COORDINATES TO GEO-REFERENCE DRONE';
 setTimeout(()=>map.invalidateSize(),250);
})();
</script></body></html>"""


class VehiclePositionDisplay(QWidget):
    """Satellite/street map with a georeferenced ENU vehicle marker."""

    CYAN = "#55eaff"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._position = (0.0, 0.0, 0.0)
        self._heading = 0.0
        self._map_ready = False
        self._home = None
        self.setMinimumHeight(300)
        self.setMinimumWidth(300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        toolbar = QHBoxLayout()
        title = QLabel("GEOGRAPHIC TRACKING")
        title.setStyleSheet("color:#55eaff;font:800 9px monospace;letter-spacing:2px;")
        toolbar.addWidget(title)
        toolbar.addStretch(1)
        self.lat_input = QLineEdit(os.getenv("AEROS_HOME_LATITUDE", ""))
        self.lon_input = QLineEdit(os.getenv("AEROS_HOME_LONGITUDE", ""))
        for field, hint in ((self.lat_input, "HOME LAT"), (self.lon_input, "HOME LON")):
            field.setPlaceholderText(hint)
            field.setFixedWidth(108)
            field.setStyleSheet(
                "QLineEdit{background:#091923;color:#e8f7fb;border:1px solid #286071;"
                "border-radius:3px;padding:5px;font:10px monospace;}"
            )
            toolbar.addWidget(field)
        self.home_button = QPushButton("SET GPS HOME")
        self.home_button.setStyleSheet(
            "QPushButton{background:#0b2934;color:#65efff;border:1px solid #3bcde2;"
            "padding:5px 9px;font:800 9px monospace;}"
            "QPushButton:hover{background:#124252;}"
        )
        self.home_button.clicked.connect(self._set_home_from_fields)
        toolbar.addWidget(self.home_button)
        layout.addLayout(toolbar)

        self.status = QLabel("MAP INITIALIZING · ENTER GPS HOME COORDINATES")
        self.status.setStyleSheet(
            "color:#f0c56b;font:700 8px monospace;letter-spacing:1px;"
        )
        layout.addWidget(self.status)

        self.web = None
        if QWebEngineView is None:
            fallback = QLabel("QtWebEngine is required for geographic map tiles.")
            fallback.setStyleSheet("color:#f0c56b;padding:20px;")
            layout.addWidget(fallback, 1)
            return

        self.web = QWebEngineView(self)
        self.web.setMinimumHeight(245)
        self.web.setStyleSheet("background:#07131c;border:1px solid #286071;")
        settings = self.web.settings()
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True
        )
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        self.web.loadFinished.connect(self._on_map_ready)
        self.web.setHtml(_MAP_HTML, QUrl("https://aeros-map.local/"))
        layout.addWidget(self.web, 1)

        env_lat = os.getenv("AEROS_HOME_LATITUDE")
        env_lon = os.getenv("AEROS_HOME_LONGITUDE")
        if env_lat and env_lon:
            self._set_home_from_fields()

    def sizeHint(self):
        return QSize(560, 330)

    def _on_map_ready(self, ok):
        self._map_ready = bool(ok)
        if not ok:
            self.status.setText("MAP LOAD FAILED · CHECK INTERNET CONNECTION")
            return
        if self._home:
            self._publish_home()
        self._publish_position()

    def _set_home_from_fields(self):
        try:
            lat = float(self.lat_input.text().strip())
            lon = float(self.lon_input.text().strip())
            if not (
                math.isfinite(lat)
                and math.isfinite(lon)
                and -90 <= lat <= 90
                and -180 <= lon <= 180
            ):
                raise ValueError
        except ValueError:
            self.status.setText(
                "ENTER VALID HOME LATITUDE (-90..90) AND LONGITUDE (-180..180)"
            )
            return
        self._home = (lat, lon)
        self.status.setText(
            f"GPS HOME SET · {lat:.6f}, {lon:.6f} · SIMULATED ENU TRACK"
        )
        self._publish_home()
        self._publish_position()

    def _publish_home(self):
        if self._map_ready and self.web and self._home:
            lat, lon = self._home
            self.web.page().runJavaScript(f"window.setMapHome({lat:.9f},{lon:.9f});")

    def set_position(self, position, heading_deg):
        if len(position) != 3:
            raise ValueError("position must contain world X, Y, and Z")
        values = tuple(float(value) for value in position)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("vehicle position values must be finite")
        self._position = values
        self._heading = float(heading_deg) % 360.0
        self._publish_position()

    def _publish_position(self):
        if not self._map_ready or not self.web or not self._home:
            return
        east, north, up = self._position[1], self._position[0], self._position[2]
        self.web.page().runJavaScript(
            "window.setVehiclePosition("
            f"{east:.6f},{north:.6f},{up:.6f},{self._heading:.4f});"
        )
