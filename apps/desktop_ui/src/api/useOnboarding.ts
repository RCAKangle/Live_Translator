import { useState, useEffect } from 'react';
import { API_BASE_URL } from './config';

export interface OnboardingStatus {
    api_mode: { ready: boolean; steps: any[] };
    local_mode: { ready: boolean; guidance: any };
    needs_onboarding: boolean;
    recommended_mode: string;
}

export function useOnboarding(pollIntervalMs: number = 2000) {
    const [status, setStatus] = useState<OnboardingStatus | null>(null);
    const [error, setError] = useState<Error | null>(null);

    const fetchStatus = async () => {
        try {
            const response = await fetch(`${API_BASE_URL}/onboarding/status`);
            if (!response.ok) throw new Error('Failed to fetch onboarding status');
            const data = await response.json();
            setStatus(data);
            setError(null);
            return data;
        } catch (err) {
            const e = err instanceof Error ? err : new Error(String(err));
            setError(e);
            throw e;
        }
    };

    useEffect(() => {
        let mounted = true;

        const poll = async () => {
            try {
                await fetchStatus();
                // if onboarding is not needed anymore, we can stop aggressive polling maybe, but lets stick to simple interval for now
                if (!mounted) return;
            } catch (e) {
                // error swallowed for polling
            }
        };

        poll();
        const interval = setInterval(poll, pollIntervalMs);
        return () => {
            mounted = false;
            clearInterval(interval);
        };
    }, [pollIntervalMs]);

    const setRuntimeMode = async (mode: 'api' | 'local') => {
        const response = await fetch(`${API_BASE_URL}/runtime/mode?mode=${mode}`, { method: 'POST' });
        if (!response.ok) throw new Error(`Failed to set mode ${mode}`);
        await fetchStatus();
    };

    const quickstartApi = async (apiKey: string, baseUrl?: string) => {
        const encodedKey = encodeURIComponent(apiKey.trim());
        let url = encodedKey ? `${API_BASE_URL}/onboarding/quickstart/api?api_key=${encodedKey}` : `${API_BASE_URL}/onboarding/quickstart/api`;
        if (baseUrl && baseUrl.trim()) {
            url += `&base_url=${encodeURIComponent(baseUrl.trim())}`;
        }
        try {
            const response = await fetch(url, { method: 'POST' });
            if (!response.ok) {
                let errMessage = 'Failed to connect via API';
                try {
                    const errData = await response.json();
                    if (errData?.error?.message) {
                        errMessage = errData.error.message;
                    } else if (errData?.detail) {
                        errMessage = errData.detail;
                    }
                } catch {
                    // Ignore JSON parsing errors
                }
                throw new Error(errMessage);
            }
            await fetchStatus();
        } catch (err) {
            console.error('[quickstartApi] Fetch failed:', err);
            if (err instanceof TypeError && err.message.includes('fetch')) {
                throw new Error('Connection refused. The local backend server is not running or still starting up.');
            }
            throw err;
        }
    };

    return { status, error, refresh: fetchStatus, setRuntimeMode, quickstartApi };
}
