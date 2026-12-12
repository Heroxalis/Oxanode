"use client";

import { useCallback, useEffect, useState } from "react";

export type MetricsSnapshot = {
    timestamp: string;
    system: {
        uptime_seconds: number;
        boot_time: string;
        cpu: {
            usage_percent: number;
            logical_cores: number;
            physical_cores: number;
        };
        memory: {
            total_bytes: number;
            available_bytes: number;
            used_bytes: number;
            usage_percent: number;
        };
        swap: {
            total_bytes: number;
            used_bytes: number;
            free_bytes: number;
            usage_percent: number;
        };
        disk: {
            mountpoint: string;
            total_bytes: number;
            used_bytes: number;
            free_bytes: number;
            usage_percent: number;
        };
        network: {
            bytes_sent: number;
            bytes_received: number;
            packets_sent: number;
            packets_received: number;
            bytes_sent_per_second: number;
            bytes_received_per_second: number;
            packets_sent_per_second: number;
            packets_received_per_second: number;
        };
    };
};

export type MetricsStatus = {
    running: boolean;
    healthy: boolean;
    stale: boolean;
    last_successful_collection: string | null;
    snapshot_age_seconds: number | null;
    consecutive_failures: number;
    last_error: string | null;
};

export function useMetrics() {
    const [metrics, setMetrics] = useState<MetricsSnapshot | null>(null);
    const [status, setStatus] = useState<MetricsStatus | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    const refresh = useCallback(async () => {
        try {
            const [metricsResponse, statusResponse] = await Promise.all([
                fetch("/api/metrics/latest", {
                    credentials: "same-origin",
                    cache: "no-store",
                }),
                fetch("/api/metrics/status", {
                    credentials: "same-origin",
                    cache: "no-store",
                }),
            ]);

            if (!metricsResponse.ok || !statusResponse.ok) {
                throw new Error("Unable to retrieve system metrics.");
            }

            const [metricsData, statusData] = await Promise.all([
                metricsResponse.json(),
                statusResponse.json(),
            ]);

            setMetrics(metricsData);
            setStatus(statusData);
            setError(null);
        } catch (err) {
            setError(
                err instanceof Error ? err.message : "Unknown metrics error."
            );
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        refresh();

        const interval = setInterval(refresh, 2000);

        return () => clearInterval(interval);
    }, [refresh]);

    return { metrics, status, loading, error, refresh };
}