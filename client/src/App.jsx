import { API_BASE_URL } from "./api";
import { useEffect, useMemo, useState } from "react";
import axios from "axios";
import {
  Activity, AlertTriangle, CloudRain, Droplets, Image as ImageIcon,
  LayoutDashboard, Leaf, MapPin, RefreshCw, Satellite, ShieldCheck,
  CalendarDays, Waves, ChevronRight, Menu, X, TrendingUp, Database
} from "lucide-react";
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, AreaChart, Area, BarChart, Bar
} from "recharts";
import {
  MapContainer, TileLayer, CircleMarker, Popup, useMap
} from "react-leaflet";
import "leaflet/dist/leaflet.css";
import "./App.css";
import WeatherIntelligence from "./WeatherIntelligence";
import FloodRiskMonitoring from "./FloodRiskMonitoring";
import RainfallMonitoring from "./RainfallMonitoring";
import SoilMoistureMonitoring from "./SoilMoistureMonitoring";

import TemperatureMonitoring from "./TemperatureMonitoring";
import DroughtRiskMonitoring from "./DroughtRiskMonitoring";
import HistoricalAnalysis from "./HistoricalAnalysis";

const API = API_BASE_URL;

const DISTRICT_LOCATIONS = {
  Jaipur:[26.9124,75.7873], Jodhpur:[26.2389,73.0243], Jaisalmer:[26.9157,70.9083],
  Barmer:[25.7532,71.4181], Bikaner:[28.0229,73.3119], Kota:[25.2138,75.8648],
  Udaipur:[24.5854,73.7125], Ajmer:[26.4499,74.6399], Alwar:[27.553,76.6346],
  Bharatpur:[27.2152,77.503], Sikar:[27.6094,75.1399], Pali:[25.7711,73.3234],
  Churu:[28.292,74.9618], Jhunjhunu:[28.1289,75.3995], Nagaur:[27.202,73.733],
  Tonk:[26.1667,75.7885], Bundi:[25.4305,75.6499], Bhilwara:[25.3407,74.6313],
  Chittorgarh:[24.8887,74.6269], Dungarpur:[23.8431,73.7147], Banswara:[23.5461,74.434],
  Jalore:[25.3456,72.615], Sirohi:[24.8853,72.8575], Dausa:[26.8932,76.3375],
  Karauli:[26.4983,77.027], Dholpur:[26.7025,77.8934], Sawai_Madhopur:[26.0173,76.5026],
  Rajsamand:[25.0715,73.883], Pratapgarh:[24.0319,74.781], Baran:[25.1011,76.5132],
  Jhalawar:[24.5967,76.164], Dudu:[26.7,75.3], Kekri:[25.97,75.15]
};

const PAGES = [
  { id:"overview", label:"Overview", icon:LayoutDashboard },
  { id:"drought", label:"Drought Monitoring", icon:Leaf },
  { id:"flood", label:"Flood Monitoring", icon:Waves },
  { id:"history", label:"Historical Analysis", icon:Activity }
];

const clean = value => String(value ?? "").replaceAll("_"," ");
const num = (value, digits=2) => {
  const n = Number(value);
  return Number.isFinite(n) ? n.toFixed(digits) : "—";
};
const dateLabel = value => value ? new Date(value).toLocaleDateString("en-IN",{day:"2-digit",month:"short",year:"numeric"}) : "Date unavailable";

function MapRecenter({center, zoom=8}) {
  const map = useMap();
  useEffect(() => { map.setView(center,zoom,{animate:true}); const t=setTimeout(()=>map.invalidateSize(),120); return ()=>clearTimeout(t); },[map,center,zoom]);
  return null;
}

function PanelTitle({icon:Icon, title, subtitle, right}) {
  return <div className="section-heading"><div className="section-title"><div className="section-icon"><Icon size={18}/></div><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div></div>{right}</div>;
}

function EmptyState({title,detail}) {
  return <div className="empty-state"><Database size={22}/><strong>{title}</strong><span>{detail}</span></div>;
}

function App() {
  const [page,setPage] = useState("overview");
  const [districts,setDistricts] = useState([]);
  const [selectedDistrict,setSelectedDistrict] = useState("Jaipur");
  const [apiStatus,setApiStatus] = useState("Checking");
  const [lastUpdated,setLastUpdated] = useState("");
  const [droughtResults,setDroughtResults] = useState([]);
  const [floodResults,setFloodResults] = useState([]);
  const [loading,setLoading] = useState(false);
  const [satelliteData,setSatelliteData] = useState(null);
  const [satelliteLoading,setSatelliteLoading] = useState(false);
  const [satelliteError,setSatelliteError] = useState("");
  const [mapLayer,setMapLayer] = useState("true_color");
  const [opacity,setOpacity] = useState(.92);
  const [mobileNav,setMobileNav] = useState(false);

  const selectedDrought = droughtResults.find(x=>clean(x.district)===clean(selectedDistrict));
  const selectedFlood = floodResults.find(x=>clean(x.district)===clean(selectedDistrict));
  const center = DISTRICT_LOCATIONS[selectedDistrict] || [26.9,73.8];
  const tileUrl = mapLayer==="ndvi" ? satelliteData?.ndvi_tile_url : satelliteData?.true_color_tile_url;

  async function loadDashboard() {
    setLoading(true);
    const endpoints = ["/api/health","/api/districts","/api/drought/results","/api/flood/results"];
    const responses = await Promise.allSettled(endpoints.map(path=>axios.get(API+path)));
    if(responses[0].status==="fulfilled"){
      const h=responses[0].value.data;
      setApiStatus(h.status==="healthy"?"Online":(h.status||"Online"));
      setLastUpdated(h.timestamp || "");
    } else setApiStatus("Offline");
    if(responses[1].status==="fulfilled"){
      const list=responses[1].value.data.districts||[];
      setDistricts(list);
      if(list.length && !list.some(d=>clean(d)===clean(selectedDistrict))) setSelectedDistrict(list[0]);
    }
    setDroughtResults(responses[2].status==="fulfilled" ? responses[2].value.data.results||[] : []);
    setFloodResults(responses[3].status==="fulfilled" ? responses[3].value.data.results||[] : []);
    setLoading(false);
  }

  async function fetchSatelliteData() {
    setSatelliteLoading(true); setSatelliteError("");
    try {
      const {data}=await axios.get(`${API}/api/ndvi/${encodeURIComponent(selectedDistrict)}/visualization`,{timeout:120000});
      if(data.status!=="success" || !data.true_color_tile_url || !data.ndvi_tile_url) throw new Error("Satellite tile URLs were not returned.");
      setSatelliteData(data); setMapLayer("true_color");
    } catch(e) {
      setSatelliteData(null);
      setSatelliteError(e.response?.data?.detail || e.message || "Satellite request failed.");
    } finally { setSatelliteLoading(false); }
  }

  useEffect(()=>{loadDashboard();},[]);
  useEffect(()=>{setSatelliteData(null);setSatelliteError("");setMapLayer("true_color");},[selectedDistrict]);

  const droughtHistory = useMemo(()=>{
    const raw=selectedDrought?.historical_yearly_ndvi ?? selectedDrought?.historical_ndvi ?? [];
    if(Array.isArray(raw)) return raw.map((item,i)=>({
      period:item.year ?? item.date ?? item.period ?? `Record ${i+1}`,
      ndvi:Number(item.ndvi ?? item.mean_ndvi ?? item.value)
    })).filter(x=>Number.isFinite(x.ndvi));
    if(raw && typeof raw==="object") return Object.entries(raw).map(([period,value])=>({
      period, ndvi:Number(typeof value==="object" ? value.ndvi ?? value.mean_ndvi : value)
    })).filter(x=>Number.isFinite(x.ndvi));
    return [];
  },[selectedDrought]);

  const floodDateRange=selectedFlood?.date_range;
  const stressCount=droughtResults.filter(x=>x.assessment && x.assessment!=="No Negative Vegetation Anomaly").length;
  const titleMap={
    overview:["Rajasthan overview","A district-level view of satellite-derived environmental indicators."],
    drought:["Drought monitoring","Vegetation condition and NDVI-based anomaly screening."],
    flood:["Flood monitoring","Potential surface-water changes from satellite observations."],
    history:["Historical analysis","Explore the historical records currently available in the saved dataset."]
  };
  const [heading,subheading]=titleMap[page];

  const changePage=id=>{setPage(id);setMobileNav(false);};

  return <div className="app-shell">
    <aside className={`sidebar ${mobileNav?"sidebar-open":""}`}>
      <div className="brand"><div className="brand-mark"><Satellite size={22}/></div><div><strong>GeoGuard AI</strong><span>Environmental intelligence</span></div><button className="mobile-close" onClick={()=>setMobileNav(false)}><X size={18}/></button></div>
      <div className="nav-caption">WORKSPACE</div>
      <nav>{PAGES.map(({id,label,icon:Icon})=><button key={id} className={`nav-link ${page===id?"active":""}`} onClick={()=>changePage(id)}><Icon size={18}/><span>{label}</span><ChevronRight className="nav-chevron" size={15}/></button>)}</nav>
      <div className="sidebar-footer"><div className="connection-card"><span className={`pulse ${apiStatus==="Online"?"pulse-on":"pulse-off"}`}/><div><small>BACKEND STATUS</small><strong>{apiStatus}</strong></div></div><small className="copyright">GeoGuard AI · Rajasthan</small></div>
    </aside>
    {mobileNav && <button className="nav-backdrop" onClick={()=>setMobileNav(false)} aria-label="Close navigation"/>}
    <main className="main">
      <header className="topbar">
        <div className="topbar-left"><button className="mobile-menu" onClick={()=>setMobileNav(true)}><Menu size={20}/></button><div><div className="eyebrow">RAJASTHAN · ENVIRONMENTAL MONITORING</div><h1>{heading}</h1><p>{subheading}</p></div></div>
        <div className="topbar-actions"><span className={`api-pill ${apiStatus==="Online"?"good":"bad"}`}><i/> API {apiStatus}</span><button className="icon-button" onClick={loadDashboard} disabled={loading} title="Refresh records"><RefreshCw size={17} className={loading?"spin":""}/></button><div className="avatar">GG</div></div>
      </header>

      <section className="filter-row">
        <div><span className="filter-kicker">ACTIVE LOCATION</span><strong><MapPin size={16}/> {clean(selectedDistrict)}, Rajasthan</strong></div>
        <label className="district-picker"><span>District</span><select value={selectedDistrict} onChange={e=>setSelectedDistrict(e.target.value)}>{(districts.length?districts:Object.keys(DISTRICT_LOCATIONS)).map(d=><option key={d} value={d}>{clean(d)}</option>)}</select></label>
      </section>

      {page==="overview" && <>
        <section className="metric-grid">
          <article className="metric-card"><div className="metric-top"><span className="metric-icon icon-olive"><MapPin size={18}/></span><span className="metric-label">DISTRICTS IN VIEW</span></div><strong className="metric-value">{districts.length||"—"}</strong><span className="metric-foot">District list from backend</span></article>
          <article className="metric-card"><div className="metric-top"><span className="metric-icon icon-rust"><Leaf size={18}/></span><span className="metric-label">VEGETATION SCREENING</span></div><strong className="metric-value compact">{selectedDrought?.assessment||"No saved record"}</strong><span className="metric-foot">{selectedDrought?`${num(selectedDrought.anomaly_percentage)}% NDVI anomaly`:"No assessment for this district"}</span></article>
          <article className="metric-card"><div className="metric-top"><span className="metric-icon icon-blue"><Waves size={18}/></span><span className="metric-label">WATER SCREENING</span></div><strong className="metric-value compact">{selectedFlood?.water_status||"No saved record"}</strong><span className="metric-foot">{selectedFlood?`${num(selectedFlood.water_area_anomaly_percentage)}% historical anomaly`:"No assessment for this district"}</span></article>
          <article className="metric-card"><div className="metric-top"><span className="metric-icon icon-gold"><Activity size={18}/></span><span className="metric-label">CURRENT NDVI</span></div><strong className="metric-value">{num(selectedDrought?.current_ndvi,4)}</strong><span className="metric-foot">Saved Sentinel-2 assessment</span></article>
        </section>
        <WeatherIntelligence district={selectedDistrict} drought={selectedDrought} flood={selectedFlood} mode="overview" />
        <section className="panel map-panel"><PanelTitle icon={MapPin} title="Explore Rajasthan" subtitle="Select a district from the list or map to inspect its saved assessment." right={<span className="source-tag">INTERACTIVE MAP</span>}/>
          <div className="map-layout"><div className="map-frame overview-map"><MapContainer center={center} zoom={6} minZoom={5} maxZoom={18} scrollWheelZoom className="geo-map"><MapRecenter center={center} zoom={6}/><TileLayer attribution='&copy; OpenStreetMap' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/>{Object.entries(DISTRICT_LOCATIONS).map(([name,coords])=><CircleMarker key={name} center={coords} radius={clean(selectedDistrict)===clean(name)?9:5} pathOptions={{color:"#fff",weight:2,fillColor:clean(selectedDistrict)===clean(name)?"#bd633e":"#71804e",fillOpacity:.9}} eventHandlers={{click:()=>setSelectedDistrict(name)}}><Popup><strong>{clean(name)}</strong><br/>Click district selector to inspect records.</Popup></CircleMarker>)}</MapContainer></div>
          <div className="district-list"><div className="list-heading"><strong>District records</strong><span>{districts.length} total</span></div><div className="district-scroll">{districts.map(d=>{const dr=droughtResults.find(x=>clean(x.district)===clean(d));const fl=floodResults.find(x=>clean(x.district)===clean(d));return <button key={d} className={`district-row ${clean(d)===clean(selectedDistrict)?"chosen":""}`} onClick={()=>setSelectedDistrict(d)}><span>{clean(d)}</span><small>{dr?.assessment||fl?.water_status||"No assessment"}</small></button>})}</div></div></div>
        </section>
        <section className="panel"><PanelTitle icon={ShieldCheck} title="Monitoring summary" subtitle="Saved assessment coverage"/><div className="summary-numbers"><div><strong>{droughtResults.length}</strong><span>Drought records</span></div><div><strong>{floodResults.length}</strong><span>Flood records</span></div><div><strong>{stressCount}</strong><span>Non-neutral vegetation records</span></div></div><p className="updated-note"><RefreshCw size={13}/> Backend timestamp: {lastUpdated?dateLabel(lastUpdated):"Not available"}</p></section>
      </>}

      {page==="drought" && <>
        <section className="metric-grid three"><article className="metric-card"><div className="metric-label">VEGETATION ASSESSMENT</div><strong className="metric-value compact">{selectedDrought?.assessment||"Unavailable"}</strong><span className="metric-foot">Saved classification</span></article><article className="metric-card"><div className="metric-label">CURRENT NDVI</div><strong className="metric-value">{num(selectedDrought?.current_ndvi,4)}</strong><span className="metric-foot">Sentinel-2 derived index</span></article><article className="metric-card"><div className="metric-label">NDVI ANOMALY</div><strong className="metric-value">{selectedDrought?`${num(selectedDrought.anomaly_percentage)}%`:"—"}</strong><span className="metric-foot">Compared with stored baseline</span></article></section>
        <WeatherIntelligence district={selectedDistrict} drought={selectedDrought} flood={selectedFlood} mode="drought" />
        <RainfallMonitoring district={selectedDistrict} latitude={center[0]} longitude={center[1]} />
  <SoilMoistureMonitoring district={selectedDistrict} />
            <TemperatureMonitoring district={selectedDistrict} latitude={center[0]} longitude={center[1]} />
      <DroughtRiskMonitoring district={selectedDistrict} />
        <section className="panel"><PanelTitle icon={Leaf} title="Vegetation condition" subtitle={`District: ${clean(selectedDistrict)} · historical values only where returned by the API`}/>{droughtHistory.length?<div className="chart-box"><ResponsiveContainer width="100%" height="100%"><LineChart data={droughtHistory}><CartesianGrid strokeDasharray="3 3" vertical={false}/><XAxis dataKey="period"/><YAxis domain={["auto","auto"]}/><Tooltip/><Line type="monotone" dataKey="ndvi" name="NDVI" stroke="#71804e" strokeWidth={3} dot={{r:4}}/></LineChart></ResponsiveContainer></div>:<EmptyState title="Historical NDVI series not available in this record" detail="The current results endpoint provides a district assessment, but not a complete monthly time series. This chart will populate when a dated historical series is exposed by the backend."/ >}</section>
        <section className="panel satellite-panel"><PanelTitle icon={Satellite} title="Satellite image explorer" subtitle="Fetch current available Sentinel-2 tiles for the selected district." right={<span className="source-tag">GOOGLE EARTH ENGINE</span>}/><div className="map-toolbar"><button className="primary-button" onClick={fetchSatelliteData} disabled={satelliteLoading}><RefreshCw size={15} className={satelliteLoading?"spin":""}/>{satelliteLoading?"Fetching…":"Fetch satellite image"}</button><div className="layer-switch"><button className={mapLayer==="true_color"?"selected":""} onClick={()=>setMapLayer("true_color")} disabled={!satelliteData}><ImageIcon size={15}/> True color</button><button className={mapLayer==="ndvi"?"selected":""} onClick={()=>setMapLayer("ndvi")} disabled={!satelliteData}><Leaf size={15}/> NDVI</button></div><label className="opacity-control">Opacity <input type="range" min=".2" max="1" step=".05" value={opacity} onChange={e=>setOpacity(Number(e.target.value))}/>{Math.round(opacity*100)}%</label></div>{satelliteError&&<div className="error-banner"><AlertTriangle size={16}/>{satelliteError}</div>}{satelliteData&&<div className="imagery-meta"><span>Acquisition date: <b>{satelliteData.acquisition_date||"Not provided"}</b></span><span>Scenes in search window: <b>{satelliteData.available_images_in_window ?? "?"}</b></span></div>}<div className="map-frame detail-map"><MapContainer center={center} zoom={8} className="geo-map"><MapRecenter center={center} zoom={8}/><TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/>{tileUrl&&<TileLayer key={tileUrl} url={tileUrl} opacity={opacity} zIndex={400}/>}<CircleMarker center={center} radius={7} pathOptions={{color:"#fff",weight:2,fillColor:"#bd633e",fillOpacity:1}}><Popup>{clean(selectedDistrict)}</Popup></CircleMarker></MapContainer>{!satelliteData&&<div className="map-empty"><Satellite size={25}/><strong>Satellite layer not loaded</strong><span>Fetch satellite image to display the overlay.</span></div>}{satelliteLoading&&<div className="map-loading">Requesting imagery…</div>}</div>{satelliteData&&<p className="data-note">{satelliteData.data_note||"Image metadata returned by the satellite service."}</p>}</section>
        <section className="panel"><PanelTitle icon={AlertTriangle} title="How to read this result" subtitle="Interpretation note"/><p className="plain-copy">NDVI anomaly indicates a difference in vegetation greenness relative to the configured baseline. It is a screening indicator, not proof of drought by itself. The current classifier is experimental and its labels are rule-derived.</p></section>
      </>}

      {page==="flood" && <>
        <section className="metric-grid three"><article className="metric-card"><div className="metric-label">WATER STATUS</div><strong className="metric-value compact">{selectedFlood?.water_status||"Unavailable"}</strong><span className="metric-foot">Potential surface-water screening</span></article><article className="metric-card"><div className="metric-label">POTENTIAL WATER AREA</div><strong className="metric-value">{num(selectedFlood?.potential_water_area_sq_km)} <small>km²</small></strong><span className="metric-foot">Satellite-derived estimate</span></article><article className="metric-card"><div className="metric-label">HISTORICAL ANOMALY</div><strong className="metric-value">{selectedFlood?`${num(selectedFlood.water_area_anomaly_percentage)}%`:"—"}</strong><span className="metric-foot">Compared with historical baseline</span></article></section>
        <WeatherIntelligence district={selectedDistrict} drought={selectedDrought} flood={selectedFlood} mode="flood" />
        <FloodRiskMonitoring district={selectedDistrict} flood={selectedFlood} />
        <section className="panel"><PanelTitle icon={Waves} title="Potential surface-water assessment" subtitle={`District: ${clean(selectedDistrict)}`}/><div className="flood-facts"><div><span>Assessment window</span><strong>{floodDateRange?.start||"—"} to {floodDateRange?.end||"—"}</strong></div><div><span>Satellite</span><strong>{selectedFlood?.satellite||"Sentinel-1 (as recorded)"}</strong></div><div><span>Indicator</span><strong>{selectedFlood?.indicator_type||"Rule-based surface-water screening"}</strong></div></div><p className="plain-copy">An increase in detected surface water is not automatically a flood. Permanent water, seasonal water bodies and image conditions must be considered. This output is a screening result, not a validated flood probability.</p></section>
        <section className="panel"><PanelTitle icon={Database} title="District flood records" subtitle="Select a row to change the active district."/><div className="table-wrap"><table className="assessment-table"><thead><tr><th>District</th><th>Potential water area</th><th>Historical anomaly</th><th>Status</th></tr></thead><tbody>{floodResults.map(row=><tr key={row.district} className={clean(row.district)===clean(selectedDistrict)?"active-row":""} onClick={()=>setSelectedDistrict(row.district)}><td>{clean(row.district)}</td><td>{num(row.potential_water_area_sq_km)} km²</td><td>{num(row.water_area_anomaly_percentage)}%</td><td>{row.water_status||"—"}</td></tr>)}</tbody></table></div></section>
      </>}

      {page==="history" && <HistoricalAnalysis selectedDistrict={selectedDistrict} />}

      <footer className="app-footer">GeoGuard AI · Satellite-based environmental monitoring · Rajasthan, India</footer>
    </main>
  </div>;
}
export default App;
