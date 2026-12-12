"use client";

import {
    Activity,
    AppWindow,
    ChevronRight,
    Cpu,
    Database,
    HardDrive,
    Plus,
    Server,
    ShieldCheck,
    Zap,
} from "lucide-react";

import { useMetrics } from "@/features/dashboard/hooks/use-metrics";

type OverviewProps = {
    onNavigate: (page: string) => void;
};

function formatBytes(bytes: number): string {
    if (!Number.isFinite(bytes) || bytes < 0) return "—";

    const units = ["B", "KiB", "MiB", "GiB", "TiB"];
    let value = bytes;
    let unitIndex = 0;

    while (value >= 1024 && unitIndex < units.length - 1) {
        value /= 1024;
        unitIndex++;
    }

    return `${value.toFixed(2)} ${units[unitIndex]}`;
}

function formatUptime(seconds: number): string {
    if (!Number.isFinite(seconds) || seconds < 0) return "—";

    const days = Math.floor(seconds / 86400);
    const hours = Math.floor((seconds % 86400) / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);

    return `${days}d ${hours}h ${minutes}m`;
}

export default function Overview({ onNavigate }: OverviewProps) {
    const { metrics, status, loading, error } = useMetrics();

    const system = metrics?.system;
    const connected = status?.running === true &&
        status?.healthy === true &&
        status?.stale === false;

    const stats = [
        {
            label: "CPU Usage",
            value: system ? `${system.cpu.usage_percent.toFixed(1)}%` : "—",
            unit: system
                ? `${system.cpu.logical_cores} logical cores`
                : "Waiting for metrics",
            icon: Cpu,
        },
        {
            label: "Memory",
            value: system ? `${system.memory.usage_percent.toFixed(1)}%` : "—",
            unit: system
                ? `${formatBytes(system.memory.used_bytes)} / ${formatBytes(system.memory.total_bytes)}`
                : "Waiting for metrics",
            icon: Activity,
        },
        {
            label: "Storage",
            value: system ? `${system.disk.usage_percent.toFixed(1)}%` : "—",
            unit: system
                ? `${formatBytes(system.disk.used_bytes)} / ${formatBytes(system.disk.total_bytes)}`
                : "Waiting for metrics",
            icon: HardDrive,
        },
        {
            label: "Applications",
            value: "0",
            unit: "No applications registered",
            icon: AppWindow,
        },
    ];

    return (
        <>
            <div className="ox-page-heading">
                <div>
                    <div className="ox-eyebrow">
                        <Zap size={13} />
                        INFRASTRUCTURE
                    </div>
                    <h1>Overview</h1>
                    <p>
                        Monitor and manage your applications and host system.
                    </p>
                </div>

                <button
                    className="ox-primary-button"
                    onClick={() => onNavigate("Applications")}
                >
                    <Plus size={17} />
                    Register application
                </button>
            </div>

            <div className="ox-notice">
                <div className="ox-notice-icon">
                    <ShieldCheck size={20} />
                </div>
                <div className="ox-notice-content">
                    <strong>
                        {connected
                            ? "Oxanode Runner Connected"
                            : loading
                                ? "Connecting to Oxanode Runner"
                                : "Oxanode Runner Unavailable"}
                    </strong>
                    <p>
                        {connected
                            ? `Your host is reporting live system metrics. Uptime: ${formatUptime(system?.uptime_seconds ?? 0)}.`
                            : error
                                ? error
                                : "Waiting for a healthy connection to the Management API and Host Runner."}
                    </p>
                </div>
                <span className="ox-notice-badge">
                    {connected ? "CONNECTED" : loading ? "CONNECTING" : "DISCONNECTED"}
                </span>
            </div>

            <section className="ox-section">
                <div className="ox-section-heading">
                    <div>
                        <h2>System resources</h2>
                        <p>
                            Live resource utilization from your host machine.
                        </p>
                    </div>
                    <span className="ox-muted-label">
                        {connected ? "LIVE METRICS" : "NO DATA"}
                    </span>
                </div>

                <div className="ox-stats-grid">
                    {stats.map(({ label, value, unit, icon: Icon }) => (
                        <article className="ox-stat-card" key={label}>
                            <div className="ox-stat-top">
                                <div className="ox-stat-icon">
                                    <Icon size={19} />
                                </div>
                                <span className="ox-stat-indicator" />
                            </div>
                            <div className="ox-stat-value">{value}</div>
                            <div className="ox-stat-label">{label}</div>
                            <div className="ox-stat-description">{unit}</div>
                        </article>
                    ))}
                </div>
            </section>

            <div className="ox-content-grid">
                <section className="ox-panel">
                    <div className="ox-panel-heading">
                        <div>
                            <h2>Registered applications</h2>
                            <p>
                                Applications managed by this Oxanode instance.
                            </p>
                        </div>
                        <button
                            className="ox-text-button"
                            onClick={() => onNavigate("Applications")}
                        >
                            View all <ChevronRight size={15} />
                        </button>
                    </div>

                    <div className="ox-empty-state">
                        <div className="ox-empty-icon">
                            <AppWindow size={25} />
                        </div>
                        <strong>No applications yet</strong>
                        <p>
                            Register a project directory to start managing
                            applications with Oxanode.
                        </p>
                        <button
                            className="ox-secondary-button"
                            onClick={() => onNavigate("Applications")}
                        >
                            <Plus size={16} />
                            Add your first application
                        </button>
                    </div>
                </section>

                <section className="ox-panel ox-activity-panel">
                    <div className="ox-panel-heading">
                        <div>
                            <h2>System status</h2>
                            <p>
                                Current infrastructure connection status.
                            </p>
                        </div>
                    </div>

                    <div className="ox-status-list">
                        <div className="ox-status-row">
                            <div className="ox-status-row-icon">
                                <Server size={17} />
                            </div>
                            <div className="ox-status-row-info">
                                <strong>Host runner</strong>
                                <span>
                                    {connected ? "Collecting metrics" : "Unavailable"}
                                </span>
                            </div>
                            <span className={`ox-status-dot ${connected ? "online" : "offline"}`} />
                        </div>

                        <div className="ox-status-row">
                            <div className="ox-status-row-icon">
                                <Database size={17} />
                            </div>
                            <div className="ox-status-row-info">
                                <strong>Local database</strong>
                                <span>Not initialized</span>
                            </div>
                            <span className="ox-status-dot pending" />
                        </div>

                        <div className="ox-status-row">
                            <div className="ox-status-row-icon">
                                <Activity size={17} />
                            </div>
                            <div className="ox-status-row-info">
                                <strong>Management API</strong>
                                <span>
                                    {status?.running
                                        ? "Running"
                                        : "Unavailable"}
                                </span>
                            </div>
                            <span className={`ox-status-dot ${status?.running ? "online" : "offline"}`} />
                        </div>
                    </div>
                </section>
            </div>

            <footer className="ox-footer">
                <span>
                    OXANODE{" "}
                    <span className="ox-footer-version">v0.1.0-dev</span>
                </span>
                <span>Developed by Heroxalis</span>
            </footer>
        </>
    );
}