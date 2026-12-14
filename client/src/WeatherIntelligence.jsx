import { API_BASE_URL } from "./api";

import { useEffect, useMemo, useState } from "react";
import axios from "axios";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip
} from "recharts";

import {
  CloudRain,
  Thermometer,
  Droplets,
  Wind,
  RefreshCw,
  AlertTriangle,
  Sprout,
  Waves
} from "lucide-react";

import "./WeatherIntelligence.css";

const API = API_BASE_URL;

const fmt = (value, decimals = 1) =>
  value == null || value === "" || !Number.isFinite(Number(value))
    ? "—"
    : Number(value).toFixed(decimals);

const shortDate = (value) =>
  value
    ? new Date(`${value}T12:00:00`).toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short"
      })
    : "—";


function getRiskLevel(score) {
  if (score >= 70) return "High concern";
  if (score >= 40) return "Moderate concern";
  if (score >= 20) return "Watch";
  return "Low concern";
}


// This is an experimental screening index, NOT a flood/drought probability.
function riskFromEvidence(weather, drought) {
  const deficit = Number(weather?.rainfall_deficit_pct);
  const normalRain = Number(
    weather?.historical_comparison?.seasonal_31day_rainfall_normal_mm
  );

  const ndviAnomaly = Number(drought?.anomaly_percentage);

  const validRainfall =
    weather?.rainfall_deficit_pct != null &&
    Number.isFinite(deficit) &&
    Number.isFinite(normalRain) &&
    normalRain >= 10;

  const validNDVI =
    drought?.anomaly_percentage != null &&
    Number.isFinite(ndviAnomaly);

  if (!validRainfall && !validNDVI) return null;

  const rainScore = validRainfall
    ? Math.min(60, Math.max(0, deficit))
    : 0;

  const vegetationScore = validNDVI
    ? Math.min(40, Math.max(0, -ndviAnomaly))
    : 0;

  let score;
  let basis;

  if (validRainfall && validNDVI) {
    score = Math.round(rainScore + vegetationScore);
    basis = "Rainfall deficit + NDVI anomaly";
  } else if (validNDVI) {
    score = Math.round((vegetationScore / 40) * 100);
    basis = "NDVI only; rainfall baseline too low or unavailable";
  } else {
    score = Math.round((rainScore / 60) * 100);
    basis = "Rainfall only; NDVI record unavailable";
  }

  return {
    score,
    level: getRiskLevel(score),
    rainScore: Math.round(rainScore),
    vegetationScore: Math.round(vegetationScore),
    basis,
    validRainfall,
    validNDVI
  };
}


export default function WeatherIntelligence({
  district,
  drought,
  flood,
  mode = "overview"
}) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const isFlood = mode === "flood";
  const isDrought = mode === "drought";

  const showDrought = mode === "overview" || isDrought;
  const showFlood = mode === "overview" || isFlood;

  async function load() {
    if (!district) return;

    setLoading(true);
    setError("");

    try {
      const response = await axios.get(
        `${API}/api/weather/${encodeURIComponent(district)}`,
        { timeout: 90000 }
      );

      setData(response.data);
    } catch (e) {
      setError(
        e.response?.data?.detail ||
        e.message ||
        "Weather data could not be loaded."
      );

      setData(null);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [district]);

  const chartData = useMemo(() => {
    if (!data) return [];

    const observed = (data.recent_30day?.daily || [])
      .filter((item) => item.date)
      .map((item) => ({
        date: item.date,
        label: shortDate(item.date),
        observed: item.rainfall_mm == null
          ? null
          : Number(item.rainfall_mm),
        forecast: null
      }));

    const forecast = (data.next_7day?.daily || [])
      .filter((item) => item.date)
      .map((item) => ({
        date: item.date,
        label: shortDate(item.date),
        observed: null,
        forecast: item.precipitation_mm == null
          ? null
          : Number(item.precipitation_mm)
      }));

    return [...observed, ...forecast];
  }, [data]);

  const deficit = data?.rainfall_deficit_pct;

  const forecastRain = data?.next_7day?.rainfall_total_mm;

  const seasonalNormal = Number(
    data?.historical_comparison?.seasonal_31day_rainfall_normal_mm
  );

  const lowRainBaseline =
    Number.isFinite(seasonalNormal) && seasonalNormal < 10;

  const combined = riskFromEvidence(data, drought);

  const rainfallLevel = String(
    data?.flood_screening?.level || ""
  );

  const floodRiskClass =
    rainfallLevel.includes("High")
      ? "bad"
      : rainfallLevel.includes("Elevated") ||
        rainfallLevel.includes("Insufficient") ||
        rainfallLevel.includes("Unavailable")
        ? "warn"
        : "good";

  const ndviAnomaly =
    drought?.anomaly_percentage == null
      ? NaN
      : Number(drought.anomaly_percentage);


  return (
    <section className="weather-intel panel">

      {/* HEADER */}
      <div className="wi-heading">
        <div>
          <div className="wi-eyebrow">
            WEATHER + CLIMATE INTELLIGENCE
          </div>

          <h2>
            {isFlood
              ? "Rainfall outlook & flood context"
              : isDrought
                ? "Rainfall deficit & drought evidence"
                : "Weather intelligence"}
          </h2>

          <p>
            {district?.replaceAll("_", " ")}, Rajasthan
            {" · "}
            Open-Meteo forecast + historical reanalysis
          </p>
        </div>

        <button
          className="wi-refresh"
          onClick={load}
          disabled={loading}
        >
          <RefreshCw
            size={15}
            className={loading ? "spin" : ""}
          />

          {loading ? "Updating" : "Refresh"}
        </button>
      </div>


      {/* ERROR */}
      {error && (
        <div className="wi-error">
          <AlertTriangle size={17} />

          <span>{error}</span>

          <button onClick={load}>Retry</button>
        </div>
      )}


      {/* LOADING */}
      {loading && !data && (
        <div className="wi-loading">
          <RefreshCw className="spin" size={18} />

          Fetching historical climate and forecast data…
        </div>
      )}


      {data && (
        <>

          {/* WEATHER SUMMARY */}
          <div className="wi-current-grid">

            <div className="wi-stat">
              <span>
                <Thermometer size={15} />
                AIR TEMPERATURE
              </span>

              <strong>
                {fmt(data.current_weather?.temperature_c)}°C
              </strong>

              <small>Current model estimate</small>
            </div>


            <div className="wi-stat">
              <span>
                <Droplets size={15} />
                HUMIDITY
              </span>

              <strong>
                {fmt(
                  data.current_weather?.relative_humidity_pct,
                  0
                )}%
              </strong>

              <small>Relative humidity</small>
            </div>


            <div className="wi-stat">
              <span>
                <CloudRain size={15} />
                RECENT 30-DAY RAIN
              </span>

              <strong>
                {fmt(data.recent_30day?.rainfall_mm)}
                <i> mm</i>
              </strong>

              <small>
                {data.recent_30day?.period_start}
                {" to "}
                {data.recent_30day?.period_end}
              </small>
            </div>


            <div className="wi-stat">
              <span>
                <Wind size={15} />
                NEXT 7-DAY RAIN
              </span>

              <strong>
                {fmt(forecastRain)}
                <i> mm</i>
              </strong>

              <small>Forecast accumulation</small>
            </div>

          </div>


          {/* ANALYSIS CARDS */}
          <div className="wi-analysis-grid">

            {/* DROUGHT CARD */}
            {showDrought && (
              <article className="wi-analysis-card">

                <div className="wi-card-title">
                  <Sprout size={17} />

                  <strong>Drought evidence</strong>
                </div>


                <div className="wi-main-reading">
                  <strong>
                    {deficit == null
                      ? "—"
                      : `${fmt(deficit)}%`}
                  </strong>

                  <span>
                    rainfall deficit vs seasonal normal
                  </span>
                </div>


                <div className="wi-meter">
                  <i
                    style={{
                      width: `${
                        lowRainBaseline
                          ? 0
                          : Math.min(
                              100,
                              Math.max(0, Number(deficit || 0))
                            )
                      }%`
                    }}
                  />
                </div>


                <div className="wi-explain">
                  Seasonal 31-day normal:{" "}
                  <b>
                    {fmt(seasonalNormal)} mm
                  </b>
                  .
                  <br />

                  Historical years used:{" "}
                  <b>
                    {(
                      data.historical_comparison?.years_used || []
                    ).join(", ") || "—"}
                  </b>
                  .
                </div>


                {lowRainBaseline && (
                  <div className="wi-explain">
                    <b>Low rainfall baseline:</b>{" "}
                    Seasonal normal is below 10 mm.
                    A high percentage deficit can be misleading
                    when the normal rainfall is this small.
                    Rainfall deficit is excluded from the combined
                    screening score.
                  </div>
                )}


                <div className="wi-explain">
                  NDVI anomaly:{" "}

                  <b>
                    {Number.isFinite(ndviAnomaly)
                      ? `${ndviAnomaly > 0 ? "+" : ""}${fmt(ndviAnomaly)}%`
                      : "Unavailable"}
                  </b>

                  <br />

                  {Number.isFinite(ndviAnomaly)
                    ? ndviAnomaly < 0
                      ? "Negative anomaly indicates vegetation conditions below the reference baseline."
                      : ndviAnomaly > 0
                        ? "Positive anomaly indicates vegetation conditions above the reference baseline."
                        : "Vegetation index is close to its reference baseline."
                    : "No NDVI anomaly record is available for this district."}
                </div>


                <div
                  className={`wi-risk-tag ${
                    !combined
                      ? "good"
                      : combined.score >= 70
                        ? "bad"
                        : combined.score >= 40
                          ? "warn"
                          : "good"
                  }`}
                >
                  {combined
                    ? `${combined.level} · ${combined.score}/100`
                    : "Insufficient evidence"}
                </div>


                <small className="wi-footnote">
                  {combined
                    ? `Screening basis: ${combined.basis}.`
                    : "A screening score cannot be calculated without usable rainfall or NDVI evidence."}

                  {" "}
                  This is an experimental index, not a validated
                  drought probability or confirmed drought event.
                </small>

              </article>
            )}


            {/* FLOOD CARD */}
            {showFlood && (
              <article className="wi-analysis-card">

                <div className="wi-card-title">
                  <Waves size={17} />

                  <strong>Flood rainfall watch</strong>
                </div>


                <div className="wi-main-reading">
                  <strong>
                    {fmt(forecastRain)} mm
                  </strong>

                  <span>
                    forecast rainfall over next 7 days
                  </span>
                </div>


                <div
                  className={`wi-risk-tag ${floodRiskClass}`}
                >
                  {data.flood_screening?.level ||
                    "Unavailable"}
                </div>


                <div className="wi-explain">
                  {data.flood_screening?.explanation ||
                    "No rainfall-based flood screening explanation is available."}
                </div>


                <div className="wi-explain">
                  <b>Sentinel-1 water screening:</b>{" "}

                  {flood?.water_status ||
                    "No saved flood assessment for this district."}
                </div>


                <small className="wi-footnote">
                  Rainfall forecast and satellite water-area
                  screening are supporting indicators only.
                  Rainfall alone cannot confirm a flood event.
                </small>

              </article>
            )}

          </div>


          {/* RAINFALL CHART */}
          <div className="wi-chart-wrap">

            <div className="wi-chart-head">

              <div>
                <strong>Rainfall timeline</strong>

                <span>
                  Past 30 days (historical/modelled data)
                  {" + "}
                  next 7 days (forecast)
                </span>
              </div>


              <div className="wi-legend">
                <i className="obs" />
                Recent

                <i className="fc" />
                Forecast
              </div>

            </div>


            <div className="wi-chart">

              <ResponsiveContainer width="100%" height="100%">

                <AreaChart
                  data={chartData}
                  margin={{
                    top: 8,
                    right: 12,
                    left: 0,
                    bottom: 0
                  }}
                >

                  <defs>

                    <linearGradient
                      id="rainObs"
                      x1="0"
                      y1="0"
                      x2="0"
                      y2="1"
                    >
                      <stop
                        offset="0%"
                        stopColor="#7f8f54"
                        stopOpacity={0.28}
                      />

                      <stop
                        offset="95%"
                        stopColor="#7f8f54"
                        stopOpacity={0}
                      />
                    </linearGradient>


                    <linearGradient
                      id="rainFc"
                      x1="0"
                      y1="0"
                      x2="0"
                      y2="1"
                    >
                      <stop
                        offset="0%"
                        stopColor="#c47a4d"
                        stopOpacity={0.28}
                      />

                      <stop
                        offset="95%"
                        stopColor="#c47a4d"
                        stopOpacity={0}
                      />
                    </linearGradient>

                  </defs>


                  <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                    stroke="#e9ece4"
                  />


                  <XAxis
                    dataKey="label"
                    tick={{
                      fontSize: 10,
                      fill: "#7c8275"
                    }}
                    interval={4}
                  />


                  <YAxis
                    tick={{
                      fontSize: 10,
                      fill: "#7c8275"
                    }}
                    unit=" mm"
                  />


                  <Tooltip
                    formatter={(value, name) => [
                      `${fmt(value)} mm`,
                      name === "observed"
                        ? "Recent rainfall"
                        : "Forecast rainfall"
                    ]}
                  />


                  <Area
                    type="monotone"
                    dataKey="observed"
                    name="observed"
                    stroke="#71804e"
                    fill="url(#rainObs)"
                    strokeWidth={2}
                    connectNulls={false}
                  />


                  <Area
                    type="monotone"
                    dataKey="forecast"
                    name="forecast"
                    stroke="#c47a4d"
                    fill="url(#rainFc)"
                    strokeWidth={2}
                    strokeDasharray="5 4"
                    connectNulls={false}
                  />

                </AreaChart>

              </ResponsiveContainer>

            </div>
          </div>


          {/* DATA SOURCES */}
          <div className="wi-source-note">

            <span>DATA SOURCES</span>

            <b>
              {data.weather_provider
                ? `${data.weather_provider} Forecast API`
                : "Weather provider unavailable"}
            </b>
            {" · "}
            <b>ERA5 / ERA5-Land historical reanalysis</b>

            <p>{data.data_note}</p>

          </div>

        </>
      )}

    </section>
  );
}
