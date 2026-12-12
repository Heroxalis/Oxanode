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

type OverviewProps = {
    onNavigate: (page: string) => void;
};

const stats = [
    {
        label: "CPU Usage",
        value: "—",
        unit: "Waiting for runner",
        icon: Cpu,
    },
    {
        label: "Memory",
        value: "—",
        unit: "Waiting for runner",
        icon: Activity,
    },
    {
        label: "Storage",
        value: "—",
        unit: "Waiting for runner",
        icon: HardDrive,
    },
    {
        label: "Applications",
        value: "0",
        unit: "No applications registered",
        icon: AppWindow,
    },
];

export default function Overview({ onNavigate }: OverviewProps) {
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
                    <strong>Waiting for Oxanode Runner</strong>
                    <p>
                        The dashboard is ready, but no host runner is connected.
                        System metrics and application information will appear
                        once a runner is configured.
                    </p>
                </div>
                <span className="ox-notice-badge">NOT CONNECTED</span>
            </div>

            <section className="ox-section">
                <div className="ox-section-heading">
                    <div>
                        <h2>System resources</h2>
                        <p>
                            Live resource utilization from your host machine.
                        </p>
                    </div>
                    <span className="ox-muted-label">NO DATA</span>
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
                                <span>Not connected</span>
                            </div>
                            <span className="ox-status-dot offline" />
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
                                <span>Not configured</span>
                            </div>
                            <span className="ox-status-dot pending" />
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