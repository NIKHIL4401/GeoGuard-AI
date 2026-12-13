import { API_BASE_URL } from "./api";
import { useEffect, useState } from "react";
import axios from "axios";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend
} from "recharts";
import {
  Droplets,
  RefreshCw,
  Activity,
  AlertCircle
} from "lucide-react";
import "./SoilMoistureMonitoring.css";

const API = API_BASE_URL;

function SoilMoistureMonitoring({ district }) {
  const [start, setStart] = useState("2025-07-01");
  const [end, setEnd] = useState("2025-08-31");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function fetchSoilMoisture() {
    if (!district || !start || !end) return;

    if (start > end) {
      setError("Start date must be before or equal to end date.");
      return;
    }

    setLoading(true);
    setError("");

    try {
      const response = await axios.get(
        `${API}/api/environment/soil-moisture`,
        {
          params: {
            district,
            start,
            end
          },
          timeout: 90000
        }
      );

      setData(response.data);
    } catch (err) {
      setData(null);
      setError(
        err.response?.data?.detail ||
        err.message ||
        "Unable to retrieve soil-moisture data."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchSoilMoisture();
  }, [district]);

  const records = data?.records || [];
  const latest = data?.latest_observation;

  const chartData = records.map(item => ({
    date: item.date,
    AM: item.soil_moisture_am,
    PM: item.soil_moisture_pm
  }));

  const formatValue = value =>
    value === null || value === undefined
      ? "—"
      : Number(value).toFixed(4);

  return (
    <section className="panel soil-panel">
      <div className="soil-heading">
        <div>
          <div className="soil-eyebrow">
            <Droplets size={14} />
            SATELLITE SOIL OBSERVATION
          </div>
          <h2>Soil Moisture Monitoring</h2>
          <p>
            Surface soil-moisture retrievals for {district}, Rajasthan.
          </p>
        </div>

        <button
          className="soil-refresh"
          onClick={fetchSoilMoisture}
          disabled={loading}
        >
          <RefreshCw size={15} className={loading ? "soil-spin" : ""} />
          {loading ? "Loading..." : "Refresh"}
        </button>
      </div>

      <div className="soil-date-controls">
        <label>
          Start date
          <input
            type="date"
            value={start}
            max={end}
            onChange={event => setStart(event.target.value)}
          />
        </label>

        <label>
          End date
          <input
            type="date"
            value={end}
            min={start}
            onChange={event => setEnd(event.target.value)}
          />
        </label>

        <button
          className="soil-update"
          onClick={fetchSoilMoisture}
          disabled={loading}
        >
          Update data
        </button>
      </div>

      {error && (
        <div className="soil-message soil-error">
          <AlertCircle size={17} />
          <span>{error}</span>
        </div>
      )}

      {loading && (
        <div className="soil-message">
          Retrieving SMAP observations for {district}...
        </div>
      )}

      {!loading && !error && data && (
        <>
          <div className="soil-metric-grid">
            <div className="soil-metric">
              <span>LATEST AM READING</span>
              <strong>{formatValue(latest?.soil_moisture_am)}</strong>
              <small>m³/m³ · Morning overpass</small>
            </div>

            <div className="soil-metric">
              <span>LATEST PM READING</span>
              <strong>{formatValue(latest?.soil_moisture_pm)}</strong>
              <small>m³/m³ · Afternoon overpass</small>
            </div>

            <div className="soil-metric">
              <span>AVERAGE AM MOISTURE</span>
              <strong>{formatValue(data.average_soil_moisture_am)}</strong>
              <small>m³/m³ · Selected period</small>
            </div>

            <div className="soil-metric">
              <span>AVERAGE PM MOISTURE</span>
              <strong>{formatValue(data.average_soil_moisture_pm)}</strong>
              <small>m³/m³ · Selected period</small>
            </div>
          </div>

          <div className="soil-observation-summary">
            <div>
              <Activity size={16} />
              <span>
                {data.valid_records} valid observation dates
              </span>
            </div>
            <div>
              <span>{data.total_images} satellite images in collection</span>
            </div>
            {latest?.date && (
              <div>
                <span>Latest observation: {latest.date}</span>
              </div>
            )}
          </div>

          {records.length > 0 ? (
            <div className="soil-chart-wrap">
              <div className="soil-chart-title">
                <h3>Historical surface soil moisture</h3>
                <span>Volumetric water content · m³/m³</span>
              </div>

              <ResponsiveContainer width="100%" height={280}>
                <LineChart
                  data={chartData}
                  margin={{ top: 10, right: 16, left: 0, bottom: 5 }}
                >
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="date"
                    tick={{ fontSize: 10 }}
                    minTickGap={25}
                  />
                  <YAxis
                    domain={["auto", "auto"]}
                    tick={{ fontSize: 11 }}
                    width={55}
                  />
                  <Tooltip
                    formatter={(value, name) => [
                      formatValue(value) + " m³/m³",
                      name
                    ]}
                  />
                  <Legend />
                  <Line
                    type="monotone"
                    dataKey="AM"
                    name="Morning (AM)"
                    stroke="#477b68"
                    strokeWidth={2}
                    dot={false}
                    connectNulls={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="PM"
                    name="Afternoon (PM)"
                    stroke="#bd8750"
                    strokeWidth={2}
                    dot={false}
                    connectNulls={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="soil-message">
              No valid soil-moisture observations were returned for this
              district and date range. Try another period.
            </div>
          )}

          <div className="soil-source-note">
            <strong>DATA SOURCE</strong>
            <p>
              NASA SMAP L3 Enhanced Radiometer · Approximately 9 km
              spatial resolution · Surface soil layer.
            </p>
            <p>
              District averages of quality-filtered satellite retrievals.
              Missing observations are not interpolated or replaced.
              Surface soil moisture is not a direct measurement of
              root-zone moisture and is not, by itself, proof of drought.
            </p>
          </div>
        </>
      )}
    </section>
  );
}

export default SoilMoistureMonitoring;
