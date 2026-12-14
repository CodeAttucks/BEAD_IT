"use client";

import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const schedule = [
  { period: "Jan", baseline: 18, forecast: 18 },
  { period: "Feb", baseline: 34, forecast: 32 },
  { period: "Mar", baseline: 50, forecast: 48 },
  { period: "Apr", baseline: 68, forecast: 61 },
  { period: "May", baseline: 82, forecast: 78 },
  { period: "Jun", baseline: 100, forecast: 96 },
];

const budget = [
  { category: "Construction", budget: 38, forecast: 40 },
  { category: "Engineering", budget: 14, forecast: 13 },
  { category: "Operations", budget: 9, forecast: 10 },
];

const roles = [
  { key: "executive", label: "Executive" },
  { key: "program", label: "Program manager" },
  { key: "project", label: "Project manager" },
] as const;

export default function Dashboard() {
  const [role, setRole] = useState<(typeof roles)[number]["key"]>("executive");

  return (
    <main>
      <div className="topbar">
        <div>
          <div className="eyebrow">BEAD_IT / Synthetic portfolio</div>
          <h1>Executive Command Center</h1>
        </div>
        <div className="tabs" aria-label="Dashboard role">
          {roles.map((item) => (
            <button
              key={item.key}
              className={`tab ${role === item.key ? "active" : ""}`}
              onClick={() => setRole(item.key)}
              type="button"
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      <section className="grid" aria-label={`${role} KPIs`}>
        <article className="card">
          <div className="kpi-label">Schedule performance</div>
          <div className="kpi-value positive">96%</div>
        </article>
        <article className="card">
          <div className="kpi-label">Budget forecast</div>
          <div className="kpi-value caution">-3.2%</div>
        </article>
        <article className="card">
          <div className="kpi-label">Construction progress</div>
          <div className="kpi-value">61%</div>
        </article>
        <article className="card">
          <div className="kpi-label">Contractor performance</div>
          <div className="kpi-value missing">Missing data</div>
        </article>
      </section>

      <section className="charts">
        <article className="card chart">
          <h2>Baseline vs. forecast</h2>
          <ResponsiveContainer width="100%" height="85%" initialDimension={{ width: 600, height: 260 }}>
            <LineChart data={schedule}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="period" />
              <YAxis unit="%" />
              <Tooltip />
              <Line type="monotone" dataKey="baseline" stroke="#627d98" />
              <Line type="monotone" dataKey="forecast" stroke="#1769aa" />
            </LineChart>
          </ResponsiveContainer>
        </article>
        <article className="card chart">
          <h2>Budget vs. forecast</h2>
          <ResponsiveContainer width="100%" height="85%" initialDimension={{ width: 400, height: 260 }}>
            <BarChart data={budget}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="category" />
              <YAxis unit="M" />
              <Tooltip />
              <Bar dataKey="budget" fill="#627d98" />
              <Bar dataKey="forecast" fill="#1769aa" />
            </BarChart>
          </ResponsiveContainer>
        </article>
      </section>
    </main>
  );
}
