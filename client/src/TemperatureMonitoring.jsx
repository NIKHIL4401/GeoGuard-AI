import { API_BASE_URL } from "./api";
import { useCallback, useEffect, useState } from "react";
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
import "./TemperatureMonitoring.css";

const API = `${API_BASE_URL}/api/environment/temperature`;

function formatApiDate(date) {
  return date.replaceAll("-", "");
}

function TemperatureMonitoring({ district, latitude, longitude }) {
  const [startDate, setStartDate] = useState("2025-07-01");
  const [endDate, setEndDate] = useState("2025-08-31");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const fetchTemperature = useCallback(async () => {
    if (!latitude || !longitude) {
      setError("Location coordinates are unavailable.");
      return;
    }

    if (!startDate || !endDate || startDate > endDate) {
      setError("Please select a valid date range.");
      return;
    }

    setLoading(true);
    setError("");

    try {
      const response = await axios.get(API, {
        params: {
          latitude,
          longitude,
          start: formatApiDate(startDate),
          end: formatApiDate(endDate)
        },
        timeout: 60000
      });

      setData(response.data);
    } catch (err) {
      setData(null);
      setError(
        err.response?.data?.detail ||
        "Unable to fetch temperature data. Check the backend connection."
      );
    } finally {
      setLoading(false);
    }
  }, [latitude, longitude, startDate, endDate]);

  useEffect(() => {
    fetchTemperature();
  }, [district, fetchTemperature]);

  const averages = data?.averages;
  const records = data?.records || [];

  return (
    <section className="temperature-panel">
      <div className="temperature-heading">
        <div>
          <span className="temperature-eyebrow">ENVIRONMENTAL INTELLIGENCE</span>
          <h2>Temperature Monitoring</h2>
          <p>Daily air temperature trends and historical observations.</p>
        </div>
        <div className="temperature-status">
          <span className="temperature-status-dot" />
          NASA POWER DATA
        </div>
      </div>

      <div className="temperature-controls">
        <label>
          Start date
          <input
            type="date"
            value={startDate}
            max={endDate}
            onChange={(e) => setStartDate(e.target.value)}
          />
        </label>

        <label>
          End date
          <input
            type="date"
            value={endDate}
            min={startDate}
            onChange={(e) => setEndDate(e.target.value)}
          />
        </label>

        <button
          type="button"
          onClick={fetchTemperature}
          disabled={loading}
        >
          {loading ? "Loading..." : "Update data"}
        </button>
      </div>

      {error && (
        <div className="temperature-error">
          {error}
        </div>
      )}

      {loading && !data && (
        <div className="temperature-loading">
          Fetching temperature observations...
        </div>
      )}

      {data && (
        <>
          <div className="temperature-metrics">
            <div className="temperature-metric">
              <span>AVERAGE TEMPERATURE</span>
              <strong>{averages?.mean ?? "--"}<small>°C</small></strong>
              <p>Daily mean · T2M</p>
            </div>

            <div className="temperature-metric">
              <span>AVERAGE MAXIMUM</span>
              <strong>{averages?.maximum ?? "--"}<small>°C</small></strong>
              <p>Daily maximum · T2M_MAX</p>
            </div>

            <div className="temperature-metric">
              <span>AVERAGE MINIMUM</span>
              <strong>{averages?.minimum ?? "--"}<small>°C</small></strong>
              <p>Daily minimum · T2M_MIN</p>
            </div>

            <div className="temperature-metric">
              <span>VALID OBSERVATIONS</span>
              <strong>{data.total_records}</strong>
              <p>Daily records</p>
            </div>
          </div>

          <div className="temperature-chart-card">
            <div className="temperature-chart-heading">
              <div>
                <h3>Daily temperature trend</h3>
                <p>{district}, Rajasthan · Temperature in °C</p>
              </div>
              <span>{records.length} records</span>
            </div>

            <div className="temperature-chart">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={records}
                  margin={{ top: 12, right: 18, left: 0, bottom: 8 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e8e8df" />
                  <XAxis
                    dataKey="date"
                    tick={{ fontSize: 10, fill: "#77786f" }}
                    minTickGap={28}
                    tickFormatter={(value) => value.slice(5)}
                  />
                  <YAxis
                    tick={{ fontSize: 11, fill: "#77786f" }}
                    domain={["auto", "auto"]}
                    unit="°"
                  />
                  <Tooltip
                    labelFormatter={(value) => `Date: ${value}`}
                    formatter={(value, name) => [`${value} °C`, name]}
                  />
                  <Legend />
                  <Line
                    type="monotone"
                    dataKey="temperature_mean"
                    name="Mean"
                    stroke="#a56a3b"
                    strokeWidth={2.5}
                    dot={false}
                    connectNulls={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="temperature_max"
                    name="Maximum"
                    stroke="#c45b43"
                    strokeWidth={1.8}
                    dot={false}
                    connectNulls={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="temperature_min"
                    name="Minimum"
                    stroke="#668a83"
                    strokeWidth={1.8}
                    dot={false}
                    connectNulls={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="temperature-latest">
            <div>
              <span>LATEST OBSERVATION</span>
              <strong>{data.latest_observation?.date || "--"}</strong>
            </div>
            <div>
              <span>MEAN</span>
              <strong>{data.latest_observation?.temperature_mean ?? "--"}°C</strong>
            </div>
            <div>
              <span>MAXIMUM</span>
              <strong>{data.latest_observation?.temperature_max ?? "--"}°C</strong>
            </div>
            <div>
              <span>MINIMUM</span>
              <strong>{data.latest_observation?.temperature_min ?? "--"}°C</strong>
            </div>
          </div>

          <div className="temperature-source">
            <strong>Data source:</strong> NASA POWER Daily Point API ·
            T2M, T2M_MAX and T2M_MIN · 2-metre air temperature.
            <br />
            These are gridded model-based estimates for the selected
            coordinates, not direct weather-station measurements.
          </div>
        </>
      )}
    </section>
  );
}

export default TemperatureMonitoring;
