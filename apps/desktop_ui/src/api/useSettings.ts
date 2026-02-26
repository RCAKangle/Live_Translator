import { useState, useEffect } from 'react';
import { API_BASE_URL } from './config';

export function useSettings(pollIntervalMs: number = 2000) {
    const [settings, setSettings] = useState<any>(null);
    const [mode, setMode] = useState<any>(null);
    const [error, setError] = useState<Error | null>(null);
    const [trigger, setTrigger] = useState(0);

    const refresh = () => setTrigger(t => t + 1);

    useEffect(() => {
        let mounted = true;

        const fetchSettings = async () => {
            try {
                const [settingsRes, modeRes] = await Promise.all([
                    fetch(`${API_BASE_URL}/settings/basic`),
                    fetch(`${API_BASE_URL}/runtime/mode`)
                ]);

                if (!settingsRes.ok || !modeRes.ok) throw new Error('Failed to fetch settings');

                const settingsData = await settingsRes.json();
                const modeData = await modeRes.json();

                if (mounted) {
                    setSettings(settingsData);
                    setMode(modeData);
                    setError(null);
                }
            } catch (err) {
                if (mounted) {
                    setError(err instanceof Error ? err : new Error(String(err)));
                }
            }
        };

        fetchSettings();
        const interval = setInterval(fetchSettings, pollIntervalMs);

        return () => {
            mounted = false;
            clearInterval(interval);
        };
    }, [pollIntervalMs, trigger]);

    const updateSettings = async (newSettings: Record<string, any>) => {
        const queryParams = new URLSearchParams();
        for (const [k, v] of Object.entries(newSettings)) {
            if (v !== undefined && v !== null) {
                queryParams.append(k, String(v));
            }
        }
        const response = await fetch(`${API_BASE_URL}/settings/basic?${queryParams.toString()}`, {
            method: 'POST'
        });
        if (!response.ok) throw new Error('Failed to update settings');
        refresh();
    };

    return { settings, mode, error, refresh, updateSettings };
}
