import { useState, useEffect } from 'react';
import { API_BASE_URL, type AudioStatus } from './config';

export function useAudioStatus(pollIntervalMs: number = 1000) {
    const [audioStatus, setAudioStatus] = useState<AudioStatus | null>(null);
    const [error, setError] = useState<Error | null>(null);

    useEffect(() => {
        let mounted = true;

        const fetchStatus = async () => {
            try {
                const response = await fetch(`${API_BASE_URL}/audio/status`);
                if (!response.ok) {
                    throw new Error(`Audio status failed: ${response.status}`);
                }
                const data = await response.json();
                if (mounted) {
                    setAudioStatus(data);
                    setError(null);
                }
            } catch (err) {
                if (mounted) {
                    setError(err instanceof Error ? err : new Error(String(err)));
                }
            }
        };

        fetchStatus();
        const interval = setInterval(fetchStatus, pollIntervalMs);

        return () => {
            mounted = false;
            clearInterval(interval);
        };
    }, [pollIntervalMs]);

    return { audioStatus, error };
}
