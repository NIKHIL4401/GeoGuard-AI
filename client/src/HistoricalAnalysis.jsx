import { API_BASE_URL } from "./api";
import { useEffect, useMemo, useState } from "react";
import axios from "axios";
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis,
  CartesianGrid, Tooltip, Legend, AreaChart, Area
} from "recharts";
import {
  Activity, Database, CalendarDays, Waves, Leaf,
  AlertTriangle, RefreshCw
} from "lucide-react";
import "./HistoricalAnalysis.css";

const API = API_BASE_URL;

const normalize = value =>
  String(value ?? "").trim().replaceAll("_", " ").toLowerCase();

const displayName = value =>
  String(value ?? "").replaceAll("_", " ");

const average = values => {
  const valid = values.filter(Number.isFinite);
  return valid.length
    ? valid.reduce((sum, value) => sum + value, 0) / valid.length
    : null;
};

function StatCard({ label, value, note }) {
  return (
    <article className="history-stat">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{note}</small>
    </article>
  );
}

function HistoryPanel({ title, subtitle, icon: Icon, children }) {
  return (
    <section className="panel history-panel">
      <div className="section-heading">
        <div className="section-title">
          <div className="section-icon"><Icon size={18} /></div>
          <div>
            <h2>{title}</h2>
            <p>{subtitle}</p>
          </div>
        </div>
      </div>
      {children}
    </section>
  );
}

function EmptyHistory({ children }) {
  return (
    <div className="history-empty">
      <Database size={22} />
      <strong>No observations available</strong>
      <span>{children}</span>
    </div>
  );
}

export default function HistoricalAnalysis({ selectedDistrict }) {
  const [source, setSource] = useState("satellite");
  const [droughtRecords, setDroughtRecords] = useState([]);
  const [floodRecords, setFloodRecords] = useState([]);
  const [overview, setOverview] = useState(null);
  const [comparisonDistrict, setComparisonDistrict] = useState("");
  const [selectedYear, setSelectedYear] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    async function loadHistory() {
      setLoading(true);
      setError("");

      const results = await Promise.allSettled([
        axios.get(`${API}/api/history/overview`),
        axios.get(`${API}/api/history/drought`, {
          params: { source }
        }),
        axios.get(`${API}/api/history/flood`)
      ]);

      if (!active) return;

      if (results[0].status === "fulfilled") {
        setOverview(results[0].value.data);
      }

      if (results[1].status === "fulfilled") {
        setDroughtRecords(results[1].value.data.records || []);
      } else {
        setDroughtRecords([]);
        setError("Drought history could not be loaded. Check the backend API.");
      }

      if (results[2].status === "fulfilled") {
        setFloodRecords(results[2].value.data.records || []);
      } else {
        setFloodRecords([]);
        setError(previous =>
          previous
            ? `${previous} Flood history could not be loaded.`
            : "Flood history could not be loaded. Check the backend API."
        );
      }

      setLoading(false);
    }

    loadHistory();

    return () => {
      active = false;
    };
  }, [source]);

  const droughtDistricts = useMemo(
    () => [...new Set(droughtRecords.map(row => row.district))]
      .sort((a, b) => a.localeCompare(b)),
    [droughtRecords]
  );

  const floodDistricts = useMemo(
    () => [...new Set(floodRecords.map(row => row.district))]
      .sort((a, b) => a.localeCompare(b)),
    [floodRecords]
  );

  useEffect(() => {
    const alternative = droughtDistricts.find(
      district => normalize(district) !== normalize(selectedDistrict)
    );
    setComparisonDistrict(alternative || droughtDistricts[0] || "");
  }, [droughtDistricts, selectedDistrict]);

  const availableYears = useMemo(
    () => [...new Set(droughtRecords.map(row => row.year))]
      .sort((a, b) => a - b),
    [droughtRecords]
  );

  const districtDrought = useMemo(() => {
    return droughtRecords
      .filter(row => normalize(row.district) === normalize(selectedDistrict))
      .filter(row => selectedYear === "all" || row.year === Number(selectedYear))
      .sort((a, b) => a.year - b.year || a.month - b.month)
      .map(row => ({
        ...row,
        label: new Date(row.year, row.month - 1, 1)
          .toLocaleDateString("en-IN", { month: "short", year: "2-digit" })
      }));
  }, [droughtRecords, selectedDistrict, selectedYear]);

  const droughtComparison = useMemo(() => {
    const districtsToCompare = [
      selectedDistrict,
      comparisonDistrict
    ].filter((value, index, array) =>
      value && array.findIndex(x => normalize(x) === normalize(value)) === index
    );

    const years = [...new Set(droughtRecords.map(row => row.year))]
      .sort((a, b) => a - b);

    return years.map(year => {
      const result = { year: String(year) };

      districtsToCompare.forEach(district => {
        const values = droughtRecords
          .filter(row =>
            normalize(row.district) === normalize(district) &&
            row.year === year
          )
          .map(row => Number(row.ndvi));

        result[district] = average(values);
      });

      return result;
    });
  }, [droughtRecords, selectedDistrict, comparisonDistrict]);

  const districtFlood = useMemo(() => {
    const districtsToCompare = [
      selectedDistrict,
      comparisonDistrict
    ].filter((value, index, array) =>
      value && array.findIndex(x => normalize(x) === normalize(value)) === index
    );

    const years = [...new Set(floodRecords.map(row => row.year))]
      .sort((a, b) => a - b);

    return years.map(year => {
      const result = { year: String(year) };

      districtsToCompare.forEach(district => {
        const record = floodRecords.find(row =>
          normalize(row.district) === normalize(district) &&
          row.year === year
        );

        result[district] = record
          ? Number(record.potential_water_area_sq_km)
          : null;
      });

      return result;
    });
  }, [floodRecords, selectedDistrict, comparisonDistrict]);

  const selectedFloodRecords = useMemo(
    () => floodRecords
      .filter(row => normalize(row.district) === normalize(selectedDistrict))
      .sort((a, b) => a.year - b.year),
    [floodRecords, selectedDistrict]
  );

  const selectedDroughtAverage = average(
    districtDrought.map(row => Number(row.ndvi))
  );

  const latestFlood = selectedFloodRecords.at(-1);

  const sourceDescription = source === "satellite"
    ? "Sentinel satellite observations only."
    : "Synthetic training records. These are not real satellite observations.";

  if (loading) {
    return (
      <div className="history-loading">
        <RefreshCw size={20} className="spin" />
        <span>Loading historical datasets...</span>
      </div>
    );
  }

  return (
    <div className="history-content">
      {error && (
        <div className="history-error">
          <AlertTriangle size={17} />
          {error}
        </div>
      )}

      <section className="filter-explain">
        <CalendarDays size={19} />
        <div>
          <strong>Historical record explorer</strong>
          <span>
            Explore the available historical observations for Rajasthan.
            Missing months and years are not filled with estimated values.
          </span>
        </div>
      </section>

      <section className="history-controls">
        <label>
          <span>Drought dataset source</span>
          <select value={source} onChange={event => {
            setSource(event.target.value);
            setSelectedYear("all");
          }}>
            <option value="satellite">Satellite observations</option>
            <option value="synthetic">Synthetic training data</option>
          </select>
        </label>

        <label>
          <span>Compare with district</span>
          <select
            value={comparisonDistrict}
            onChange={event => setComparisonDistrict(event.target.value)}
          >
            {droughtDistricts.map(district => (
              <option key={district} value={district}>
                {displayName(district)}
              </option>
            ))}
          </select>
        </label>

        <label>
          <span>NDVI chart year</span>
          <select
            value={selectedYear}
            onChange={event => setSelectedYear(event.target.value)}
          >
            <option value="all">All years</option>
            {availableYears.map(year => (
              <option key={year} value={year}>{year}</option>
            ))}
          </select>
        </label>
      </section>

      <div className={`history-source-note ${source === "synthetic" ? "synthetic" : ""}`}>
        <Database size={16} />
        <span>{sourceDescription}</span>
      </div>

      <section className="history-stats">
        <StatCard
          label="DROUGHT OBSERVATIONS"
          value={droughtRecords.length.toLocaleString("en-IN")}
          note={`${droughtDistricts.length} districts in selected source`}
        />
        <StatCard
          label="FLOOD OBSERVATIONS"
          value={floodRecords.length.toLocaleString("en-IN")}
          note={`${floodDistricts.length} districts · yearly records`}
        />
        <StatCard
          label="SELECTED DISTRICT NDVI"
          value={selectedDroughtAverage == null
            ? "—"
            : selectedDroughtAverage.toFixed(3)}
          note="Average of visible monthly observations"
        />
        <StatCard
          label="LATEST WATER AREA"
          value={latestFlood
            ? `${Number(latestFlood.potential_water_area_sq_km).toFixed(1)}`
            : "—"}
          note={latestFlood
            ? `km² · ${latestFlood.year} · potential surface water`
            : "No yearly record for this district"}
        />
      </section>

      <HistoryPanel
        icon={Leaf}
        title="Monthly vegetation trend"
        subtitle={`${displayName(selectedDistrict)} · NDVI · ${selectedYear === "all" ? "all available years" : selectedYear}`}
      >
        {districtDrought.length ? (
          <>
            <div className="chart-box history-chart">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={districtDrought}>
                  <defs>
                    <linearGradient id="ndviFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#71804e" stopOpacity={0.32} />
                      <stop offset="95%" stopColor="#71804e" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" minTickGap={22} />
                  <YAxis domain={[0, 1]} />
                  <Tooltip
                    formatter={value => [Number(value).toFixed(4), "NDVI"]}
                    labelFormatter={label => `Observation: ${label}`}
                  />
                  <Area
                    type="monotone"
                    dataKey="ndvi"
                    name="NDVI"
                    stroke="#71804e"
                    fill="url(#ndviFill)"
                    strokeWidth={2}
                    connectNulls={false}
                    dot={false}
                    activeDot={{ r: 5 }}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
            <p className="history-chart-note">
              {source === "satellite"
                ? "Each point represents a monthly satellite-derived NDVI observation."
                : "Each point represents a monthly synthetic NDVI record. These values are simulated and are not actual satellite measurements."}
              Higher NDVI generally indicates greener vegetation; NDVI is not a
              standalone drought measurement.
            </p>
          </>
        ) : (
          <EmptyHistory>
            {source === "satellite" ? (
              <>
                No satellite NDVI observations are available for {displayName(selectedDistrict)}.
                <span>
                  This district may have synthetic historical records, but those are simulated
                  values and must not be interpreted as actual satellite measurements.
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setSource("synthetic");
                    setSelectedYear("all");
                  }}
                  style={{
                    marginTop: "12px",
                    padding: "9px 16px",
                    borderRadius: "8px",
                    border: "1px solid #71804e",
                    background: "#71804e",
                    color: "#ffffff",
                    cursor: "pointer",
                    fontWeight: 600
                  }}
                >
                  View synthetic records
                </button>
              </>
            ) : (
              <>
                No synthetic NDVI observations are available for {displayName(selectedDistrict)}.
                Try another district or select satellite observations.
              </>
            )}
          </EmptyHistory>
        )}
      </HistoryPanel>

      <HistoryPanel
        icon={Activity}
        title="District-wise NDVI comparison"
        subtitle="Annual average of available monthly observations"
      >
        {droughtComparison.length ? (
          <div className="chart-box history-chart">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={droughtComparison}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="year" />
                <YAxis domain={[0, 1]} />
                <Tooltip formatter={value =>
                  value == null ? ["No data"] : [Number(value).toFixed(4), "Mean NDVI"]
                } />
                <Legend />
                <Line
                  type="monotone"
                  dataKey={selectedDistrict}
                  name={displayName(selectedDistrict)}
                  stroke="#71804e"
                  strokeWidth={3}
                  connectNulls
                  dot={{ r: 4 }}
                />
                {comparisonDistrict &&
                  normalize(comparisonDistrict) !== normalize(selectedDistrict) && (
                    <Line
                      type="monotone"
                      dataKey={comparisonDistrict}
                      name={displayName(comparisonDistrict)}
                      stroke="#bd633e"
                      strokeWidth={2}
                      connectNulls
                      dot={{ r: 4 }}
                    />
                  )}
              </LineChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <EmptyHistory>No district comparison data is available.</EmptyHistory>
        )}
      </HistoryPanel>

      <HistoryPanel
        icon={Waves}
        title="Historical potential surface-water area"
        subtitle={`${displayName(selectedDistrict)} and comparison district · yearly satellite-derived estimates`}
      >
        {selectedFloodRecords.length ? (
          <>
            <div className="chart-box history-chart">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={districtFlood}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="year" />
                  <YAxis />
                  <Tooltip formatter={value =>
                    value == null
                      ? ["No data"]
                      : [`${Number(value).toFixed(3)} km²`, "Potential water area"]
                  } />
                  <Legend />
                  <Line
                    type="monotone"
                    dataKey={selectedDistrict}
                    name={displayName(selectedDistrict)}
                    stroke="#397d91"
                    strokeWidth={3}
                    connectNulls
                    dot={{ r: 4 }}
                  />
                  {comparisonDistrict &&
                    floodDistricts.some(d => normalize(d) === normalize(comparisonDistrict)) &&
                    normalize(comparisonDistrict) !== normalize(selectedDistrict) && (
                      <Line
                        type="monotone"
                        dataKey={comparisonDistrict}
                        name={displayName(comparisonDistrict)}
                        stroke="#bd633e"
                        strokeWidth={2}
                        connectNulls
                        dot={{ r: 4 }}
                      />
                    )}
                </LineChart>
              </ResponsiveContainer>
            </div>

            <div className="table-wrap history-table-wrap">
              <table className="assessment-table">
                <thead>
                  <tr>
                    <th>Year</th>
                    <th>Potential water area</th>
                    <th>Satellite images</th>
                    <th>Source</th>
                  </tr>
                </thead>
                <tbody>
                  {selectedFloodRecords.map(record => (
                    <tr key={`${record.district}-${record.year}`}>
                      <td>{record.year}</td>
                      <td>{Number(record.potential_water_area_sq_km).toFixed(3)} km²</td>
                      <td>{record.satellite_images ?? "—"}</td>
                      <td>{record.data_source}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          <EmptyHistory>
            No yearly potential surface-water observations are available for this district.
          </EmptyHistory>
        )}
        <p className="history-chart-note">
          Potential surface-water extent is not a confirmed flood-event record
          and should not be interpreted as a validated flood prediction.
        </p>
      </HistoryPanel>

      <div className="history-coverage">
        <strong>Dataset coverage and limitations</strong>
        <p>
          Drought satellite monthly observations currently cover 7 districts.
          Synthetic drought records are a separate training dataset and must
          not be interpreted as satellite measurements. Flood historical
          observations cover 33 districts from 2021â€“2025.
        </p>
        {overview && (
          <small>
            Dataset summary loaded from backend · Rajasthan
          </small>
        )}
      </div>
    </div>
  );
}
