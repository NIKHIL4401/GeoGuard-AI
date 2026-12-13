import { API_BASE_URL } from "./api";
import { useEffect, useState } from "react";
import axios from "axios";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip
} from "recharts";
import { CloudRain, RefreshCw, CalendarDays, Droplets } from "lucide-react";
import "./RainfallMonitoring.css";

const API = API_BASE_URL;

export default function RainfallMonitoring({
  district,
  latitude,
  longitude
}) {
  const [startDate, setStartDate] = useState("2025-07-01");
  const [endDate, setEndDate] = useState("2025-08-31");
  const [records, setRecords] = useState([]);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function fetchRainfall() {
    if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) {
      setError("Coordinates are not available for this district.");
      return;
    }

    if (!startDate || !endDate || startDate > endDate) {
      setError("Please select a valid date range.");
      return;
    }

    setLoading(true);
    setError("");

    try {
      const start = startDate.replaceAll("-", "");
      const end = endDate.replaceAll("-", "");

      const { data } = await axios.get(
        `${API}/api/environment/rainfall`,
        {
          params: {
            latitude,
            longitude,
            start,
            end
          },
          timeout: 70000
        }
      );

      setRecords(data.records || []);
      setSummary(data);
    } catch (err) {
      setRecords([]);
      setSummary(null);
      setError(
        err.response?.data?.detail ||
        err.message ||
        "Unable to fetch rainfall data."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchRainfall();
  }, [district, latitude, longitude]);

  const validRecords = records.filter(
    item => item.rainfall_mm !== null &&
      Number.isFinite(Number(item.rainfall_mm))
  );

  const average = validRecords.length
    ? summary?.total_rainfall_mm / validRecords.length
    : 0;

  const chartData = validRecords.map(item => ({
    ...item,
    label: item.date.slice(5)
  }));

  return (
    <section className="panel rainfall-panel">
      <div className="rainfall-heading">
        <div>
          <div className="rainfall-eyebrow">
            <CloudRain size={15} /> ENVIRONMENTAL MONITORING
          </div>
          <h2>Rainfall Monitoring</h2>
          <p>
            Daily precipitation observations for {district}, Rajasthan.
          </p>
        </div>

        <span className="rainfall-source">NASA POWER</span>
      </div>

      <div className="rainfall-filters">
        <label>
          <span>Start date</span>
          <input
            type="date"
            value={startDate}
            max={endDate}
            onChange={e => setStartDate(e.target.value)}
          />
        </label>

        <label>
          <span>End date</span>
          <input
            type="date"
            value={endDate}
            min={startDate}
            onChange={e => setEndDate(e.target.value)}
          />
        </label>

        <button
          className="primary-button"
          onClick={fetchRainfall}
          disabled={loading}
        >
          <RefreshCw size={15} className={loading ? "spin" : ""} />
          {loading ? "Loading..." : "Update rainfall"}
        </button>
      </div>

      {error && (
        <div className="rainfall-error">
          {error}
        </div>
      )}

      {loading && !summary ? (
        <div className="rainfall-empty">
          <RefreshCw className="spin" size={22} />
          <span>Fetching rainfall observations...</span>
        </div>
      ) : summary ? (
        <>
          <div className="rainfall-metrics">
            <article>
              <span>Total rainfall</span>
              <strong>
                {Number(summary.total_rainfall_mm).toFixed(2)}
                <small> mm</small>
              </strong>
            </article>

            <article>
              <span>Average per valid day</span>
              <strong>
                {average.toFixed(2)}
                <small> mm/day</small>
              </strong>
            </article>

            <article>
              <span>Rainy days</span>
              <strong>{summary.rainy_days}</strong>
            </article>

            <article>
              <span>Daily records</span>
              <strong>{summary.valid_records}</strong>
            </article>
          </div>

          <div className="rainfall-chart-heading">
            <div>
              <h3>Daily precipitation</h3>
              <span>Corrected precipitation · mm/day</span>
            </div>
            <CalendarDays size={19} />
          </div>

          <div className="rainfall-chart">
            {chartData.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                  />
                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 11 }}
                    interval="preserveStartEnd"
                  />
                  <YAxis
                    tick={{ fontSize: 11 }}
                    unit=" mm"
                  />
                  <Tooltip
                    labelFormatter={(_, payload) =>
                      payload?.[0]?.payload?.date || ""
                    }
                    formatter={value => [
                      `${Number(value).toFixed(2)} mm`,
                      "Rainfall"
                    ]}
                  />
                  <Bar
                    dataKey="rainfall_mm"
                    name="Rainfall"
                    fill="#5489a0"
                    radius={[3, 3, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="rainfall-empty">
                No valid rainfall observations for this period.
              </div>
            )}
          </div>

          <div className="rainfall-footnote">
            <Droplets size={14} />
            Source: NASA POWER · PRECTOTCORR ·
            {summary.total_records} daily records ·
            {summary.start_date} to {summary.end_date}
          </div>
        </>
      ) : !loading && !error ? (
        <div className="rainfall-empty">
          No rainfall data loaded.
        </div>
      ) : null}

      <p className="rainfall-disclaimer">
        NASA POWER provides gridded, model-based precipitation estimates.
        These are not direct rain-gauge measurements or flood confirmations.
      </p>
    </section>
  );
}
