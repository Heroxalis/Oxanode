
"use client";

import { useState } from "react";
import {
    Activity,
    AppWindow,
    Bell,
    ChevronRight,
    Command,
    Database,
    FolderOpen,
    LayoutDashboard,
    Menu,
    Moon,
    Network,
    PanelLeftClose,
    PanelLeftOpen,
    Server,
    Settings,
    Sun,
    Terminal,
    X,
} from "lucide-react";

import Overview from "@/features/dashboard/components/overview";

type Theme = "dark" | "light";


const navigation = [
    { label: "Overview", icon: LayoutDashboard, section: "GENERAL" },
    { label: "Applications", icon: AppWindow, section: "GENERAL" },
    { label: "Terminal", icon: Terminal, section: "TOOLS" },
    { label: "Logs", icon: FolderOpen, section: "TOOLS" },
    { label: "Monitoring", icon: Activity, section: "TOOLS" },
    { label: "Storage", icon: Database, section: "TOOLS" },
    { label: "Settings", icon: Settings, section: "SYSTEM" },
];

export default function DashboardShell() {
    const [theme, setTheme] = useState<Theme>("dark");
    const [collapsed, setCollapsed] = useState(false);
    const [mobileOpen, setMobileOpen] = useState(false);
    const [activePage, setActivePage] = useState("Overview");

    const isDark = theme === "dark";

    function changePage(label: string) {
        setActivePage(label);
        setMobileOpen(false);
    }

    return (
        <div className="ox-root" data-theme={theme}>
            <aside
                className={`ox-sidebar ${collapsed ? "is-collapsed" : ""} ${mobileOpen ? "mobile-open" : ""
                    }`}
            >
                <div className="ox-brand">
                    <div className="ox-brand-mark">
                        <Network size={23} strokeWidth={2.1} />
                    </div>

                    {!collapsed && (
                        <div className="ox-brand-name">
                            <span>OXANODE</span>
                        </div>
                    )}

                    <button
                        className="icon-button mobile-close"
                        onClick={() => setMobileOpen(false)}
                        aria-label="Close navigation"
                    >
                        <X size={19} />
                    </button>
                </div>

                <div className="ox-sidebar-content">
                    {["GENERAL", "TOOLS", "SYSTEM"].map((section) => (
                        <div className="ox-nav-section" key={section}>
                            {!collapsed && (
                                <div className="ox-nav-heading">{section}</div>
                            )}

                            {navigation
                                .filter((item) => item.section === section)
                                .map(({ label, icon: Icon }) => (
                                    <button
                                        key={label}
                                        onClick={() => changePage(label)}
                                        className={`ox-nav-item ${activePage === label ? "active" : ""
                                            }`}
                                        title={collapsed ? label : undefined}
                                    >
                                        <Icon size={19} strokeWidth={1.9} />
                                        {!collapsed && <span>{label}</span>}
                                        {activePage === label && (
                                            <span className="ox-active-indicator" />
                                        )}
                                    </button>
                                ))}
                        </div>
                    ))}
                </div>

                <div className="ox-sidebar-bottom">
                    <div className="ox-host-card">
                        <div className="ox-host-icon">
                            <Server size={19} />
                        </div>

                        {!collapsed && (
                            <div className="ox-host-info">
                                <strong>Local Host</strong>
                                <span>Runner not connected</span>
                            </div>
                        )}

                        {!collapsed && (
                            <span className="ox-status-dot offline" />
                        )}
                    </div>

                    <button
                        className="ox-nav-item collapse-button"
                        onClick={() => setCollapsed(!collapsed)}
                        aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
                    >
                        {collapsed ? (
                            <PanelLeftOpen size={19} />
                        ) : (
                            <PanelLeftClose size={19} />
                        )}
                        {!collapsed && <span>Collapse sidebar</span>}
                    </button>
                </div>
            </aside>

            {mobileOpen && (
                <button
                    className="ox-mobile-overlay"
                    onClick={() => setMobileOpen(false)}
                    aria-label="Close navigation overlay"
                />
            )}

            <main className="ox-main">
                <header className="ox-topbar">
                    <div className="ox-topbar-left">
                        <button
                            className="icon-button mobile-menu"
                            onClick={() => setMobileOpen(true)}
                            aria-label="Open navigation"
                        >
                            <Menu size={21} />
                        </button>

                        <div className="ox-breadcrumb">
                            <span>Oxanode</span>
                            <ChevronRight size={15} />
                            <strong>{activePage}</strong>
                        </div>
                    </div>

                    <div className="ox-topbar-actions">
                        <div className="ox-connection">
                            <span className="ox-status-dot offline" />
                            <span>Disconnected</span>
                        </div>

                        <button
                            className="icon-button"
                            onClick={() => setTheme(isDark ? "light" : "dark")}
                            title={`Switch to ${isDark ? "light" : "dark"} theme`}
                            aria-label="Toggle color theme"
                        >
                            {isDark ? <Sun size={19} /> : <Moon size={19} />}
                        </button>

                        <button
                            className="icon-button notification-button"
                            aria-label="Notifications"
                        >
                            <Bell size={19} />
                        </button>
                    </div>
                </header>

                <div className="ox-page-content">
                    {activePage === "Overview" ? (
                        <Overview onNavigate={changePage} />
                    ) : (
                        <section className="ox-placeholder-page">
                            <div className="ox-placeholder-icon">
                                <Command size={28} />
                            </div>
                            <h1>{activePage}</h1>
                            <p>
                                This section is part of the Oxanode roadmap. We're building it
                                one component at a time.
                            </p>
                            <span className="ox-placeholder-badge">
                                UNDER DEVELOPMENT
                            </span>
                        </section>
                    )}
                </div>
            </main>
        </div>
    );
}