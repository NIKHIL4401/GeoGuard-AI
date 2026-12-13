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
import "./FloodRiskMonitoring.css";

const formatNumber = (value, digits = 2) => {
  const number = Number(value);
  return Number.isFinite(number) ? number.toFixed(digits) : "N/A";
};

export default function FloodRiskMonitoring({ district, flood }) {
  if (!flood) {
    return (
      <section className="flood-risk-panel">
        <h2>Flood trend analysis</h2>
        <p>No flood assessment is available for {district || "this district"}.</p>
      </section>
    );
  }

  const history = [...(flood.historical_data || [])]
    .sort((a, b) => a.year - b.year);

  const currentArea = Number(flood.potential_water_area_sq_km);
  const baseline = Number(flood.historical_baseline_sq_km);
  const anomaly = Number(flood.water_area_anomaly_sq_km);
  const percentage = Number(flood.water_area_anomaly_percentage);

  const status = flood.water_status || "Unavailable";
  const statusClass = status.toLowerCase().includes("above")
    ? "above"
    : status.toLowerCase().includes("below")
      ? "below"
      : "near";

  const latestHistory = history.length
    ? history[history.length - 1]
    : null;

  let conclusion = "The detected potential surface-water area is near the recorded historical baseline.";

  if (statusClass === "above") {
    conclusion = "The detected potential surface-water area is above the recorded historical baseline. This may warrant further investigation using rainfall, terrain and local flood reports.";
  } else if (statusClass === "below") {
    conclusion = "The detected potential surface-water area is below the recorded historical baseline. This does not establish that the district is free from flood risk.";
  }

  return (
    <section className="flood-risk-panel">
      <div className="flood-risk-heading">
        <div>
          <span className="flood-risk-eyebrow">SATELLITE WATER ANALYSIS</span>
          <h2>Historical Water-Area Analysis</h2>
          <p>
            District: {district} · Historical observations: 2021–2025
          </p>
        </div>
        <span className={`flood-status-badge ${statusClass}`}>
          {status}
        </span>
      </div>

      <div className="flood-risk-metrics">
        <article>
          <span>Potential water area</span>
          <strong>{formatNumber(currentArea)} km²</strong>
          <small>Latest assessment window</small>
        </article>

        <article>
          <span>Historical baseline</span>
          <strong>{formatNumber(baseline)} km²</strong>
          <small>API-provided reference value</small>
        </article>

        <article>
          <span>Area anomaly</span>
          <strong>{formatNumber(anomaly)} km²</strong>
          <small>Difference from baseline</small>
        </article>

        <article>
          <span>Anomaly percentage</span>
          <strong>
            {Number.isFinite(percentage)
              ? `${formatNumber(percentage)}%`
              : "N/A"}
          </strong>
          <small>Relative change from baseline</small>
        </article>
      </div>

      <div className="flood-risk-chart-card">
        <div>
          <h3>Annual potential water-area trend</h3>
          <p>Historical Sentinel-1 records for {district}</p>
        </div>

        {history.length ? (
          <div className="flood-risk-chart">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={history}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis
                  dataKey="year"
                  tickFormatter={value => String(value)}
                />
                <YAxis
                  domain={["auto", "auto"]}
                  tickFormatter={value => `${value}`}
                />
                <Tooltip
                  formatter={(value, name) => [
                    `${formatNumber(value)} km²`,
                    name
                  ]}
                  labelFormatter={value => `Year: ${value}`}
                />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="potential_water_area_sq_km"
                  name="Potential water area"
                  stroke="#527b83"
                  strokeWidth={2.5}
                  dot={{ r: 4 }}
                  activeDot={{ r: 6 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p>No historical observations are available.</p>
        )}
      </div>

      <div className="flood-risk-details">
        <div>
          <h3>Observation details</h3>
          <p>
            <span>Observation period</span>
            <strong>
              {flood.date_range?.start || "N/A"} to {flood.date_range?.end || "N/A"}
            </strong>
          </p>
          <p>
            <span>Satellite</span>
            <strong>{flood.satellite || "Sentinel-1 SAR"}</strong>
          </p>
          <p>
            <span>Detection method</span>
            <strong>{flood.method || "SAR backscatter threshold"}</strong>
          </p>
          <p>
            <span>Backscatter threshold</span>
            <strong>
              {Number.isFinite(Number(flood.threshold_db))
                ? `${flood.threshold_db} dB`
                : "N/A"}
            </strong>
          </p>
          <p>
            <span>Images in latest assessment</span>
            <strong>{flood.satellite_images ?? "N/A"}</strong>
          </p>
          {latestHistory && (
            <p>
              <span>Latest historical year</span>
              <strong>
                {latestHistory.year} · {formatNumber(latestHistory.potential_water_area_sq_km)} km²
              </strong>
            </p>
          )}
        </div>

        <div className="flood-risk-conclusion">
          <h3>Assessment conclusion</h3>
          <p>{conclusion}</p>
          <p>
            This result describes detected surface-water extent relative to
            the API-provided baseline. It is not a flood probability,
            confirmed flood event or safety assessment.
          </p>
        </div>
      </div>

      <div className="flood-risk-method">
        <strong>How to read this data</strong>
        <p>
          Sentinel-1 SAR uses radar backscatter observations to screen for
          potential surface water. The recorded method applies a VV
          backscatter threshold and permanent-water exclusion.
        </p>
        <p>
          Seasonal water bodies, permanent water, terrain, image conditions
          and the observation period can affect the detected area. An
          above-baseline result indicates increased detected water extent,
          not confirmed flooding. A below-baseline result does not mean
          zero flood risk.
        </p>
        <small>
          Indicator: {flood.indicator_type || "Historical potential surface-water anomaly screening; not validated flood prediction"}
        </small>
      </div>
    </section>
  );
}
