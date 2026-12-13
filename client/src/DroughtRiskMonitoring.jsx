import { API_BASE_URL } from "./api";
import { useEffect, useMemo, useState } from "react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip
} from "recharts";
import "./DroughtRiskMonitoring.css";

const API = API_BASE_URL;

function getCategoryClass(category) {
  return String(category || "unknown").toLowerCase().replace(/\s+/g, "-");
}

export default function DroughtRiskMonitoring({ district }) {
  const [data, setData] = useState([]);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function loadRiskData() {
      setLoading(true);
      setError("");

      try {
        const query = district
          ? `?district=${encodeURIComponent(district)}`
          : "";

        const response = await fetch(
          `${API}/api/drought-risk/results${query}`,
          { signal: controller.signal }
        );

        if (!response.ok) {
          throw new Error(`API request failed (${response.status})`);
        }

        const result = await response.json();

        if (result.status !== "success") {
          throw new Error("Unexpected API response.");
        }

        setData(result.results || []);
        setSummary(result.summary || null);
      } catch (err) {
        if (err.name !== "AbortError") {
          setError(err.message || "Unable to load drought risk data.");
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    loadRiskData();
    return () => controller.abort();
  }, [district]);

  const chartData = useMemo(() => {
    return [...data]
      .filter(row => row.drought_risk_score !== null &&
                     row.drought_risk_score !== undefined)
      .sort((a, b) =>
        a.year - b.year || a.month - b.month
      )
      .map(row => ({
        period: `${row.year}-${String(row.month).padStart(2, "0")}`,
        score: Number(row.drought_risk_score),
        category: row.drought_risk_category,
        quality: row.data_quality
      }));
  }, [data]);

  const latest = chartData.length
    ? chartData[chartData.length - 1]
    : null;

  const realCount = data.filter(
    row => row.data_quality === "REAL_COLLECTED_DATA"
  ).length;

  const syntheticCount = data.filter(
    row => row.data_quality === "SYNTHETIC_DEMO_ONLY"
  ).length;

  if (loading) {
    return (
      <section className="risk-panel">
        <p>Loading drought risk assessment...</p>
      </section>
    );
  }

  if (error) {
    return (
      <section className="risk-panel">
        <h2>Drought Risk Screening</h2>
        <p className="risk-error">{error}</p>
      </section>
    );
  }

  return (
    <section className="risk-panel">
      <div className="risk-heading">
        <div>
          <span className="risk-eyebrow">ENVIRONMENTAL ASSESSMENT</span>
          <h2>Drought Risk Screening</h2>
          <p>
            Multi-indicator anomaly screening for {district || "Rajasthan"}.
            Assessment period: 2024–2025.
          </p>
        </div>
        <span className="risk-experimental">EXPERIMENTAL</span>
      </div>

      <div className="risk-metrics">
        <div className="risk-metric">
          <span>Latest risk score</span>
          <strong>{latest ? `${latest.score.toFixed(1)} / 100` : "N/A"}</strong>
          <small>{latest ? latest.period : "No assessment available"}</small>
        </div>

        <div className="risk-metric">
          <span>Latest risk category</span>
          <strong className={`risk-category ${getCategoryClass(latest?.category)}`}>
            {latest?.category || "Insufficient data"}
          </strong>
          <small>Based on the latest available assessment</small>
        </div>

        <div className="risk-metric">
          <span>Valid assessments</span>
          <strong>{summary?.valid_assessments ?? chartData.length}</strong>
          <small>Records with a calculated score</small>
        </div>

        <div className="risk-metric">
          <span>Average risk score</span>
          <strong>
            {summary?.average_risk_score != null
              ? Number(summary.average_risk_score).toFixed(1)
              : "N/A"}
          </strong>
          <small>Across the selected records</small>
        </div>
      </div>

      <div className="risk-chart-card">
        <div className="risk-section-heading">
          <div>
            <h3>Monthly drought risk trend</h3>
            <p>Experimental score from 0 to 100</p>
          </div>
        </div>

        {chartData.length ? (
          <div className="risk-chart">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="period" minTickGap={24} />
                <YAxis domain={[0, 100]} />
                <Tooltip
                  formatter={(value) => [`${Number(value).toFixed(1)}`, "Risk score"]}
                  labelFormatter={(label) => `Month: ${label}`}
                />
                <Line
                  type="monotone"
                  dataKey="score"
                  stroke="#a36b36"
                  strokeWidth={2.5}
                  dot={{ r: 3 }}
                  activeDot={{ r: 5 }}
                  connectNulls={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p className="risk-empty">
            No valid risk scores are available for this district.
          </p>
        )}
      </div>

      <div className="risk-data-quality">
        <h3>Data coverage</h3>
        <div>
          <span>Original collected records</span>
          <strong>{realCount}</strong>
        </div>
        <div>
          <span>Synthetic demonstration records</span>
          <strong>{syntheticCount}</strong>
        </div>
      </div>

      <div className="risk-conclusion">
        <h3>Assessment conclusion</h3>
        {latest ? (
          <p>
            The latest available assessment for {district || "this selection"}
            is <strong>{latest.category}</strong>, with an experimental score
            of <strong>{latest.score.toFixed(1)}/100</strong> for {latest.period}.
            This indicates the level of environmental anomalies captured by
            the available indicators; it is not a confirmed drought event.
          </p>
        ) : (
          <p>
            There is insufficient indicator data to calculate a drought risk
            score for this selection.
          </p>
        )}
      </div>

      <div className="risk-method-note">
        <strong>How to interpret this section</strong>
        <p>
          The screening combines NDVI deficit, rainfall deficit, soil-moisture
          deficit and temperature increase using weighted environmental
          anomalies. Scores are calculated against the same district and
          calendar-month baseline from 2021–2023. At least two indicators are
          required for an assessment.
        </p>
        <p>
          Original observations are available for 7 districts. Other district
          records are synthetic demonstration data and must not be interpreted
          as real satellite or NASA observations. This method is experimental
          and has not been validated against independent drought-event labels.
          It is not a trained or validated drought prediction model.
        </p>
      </div>
    </section>
  );
}
