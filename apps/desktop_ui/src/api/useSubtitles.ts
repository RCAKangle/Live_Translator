import { useState, useEffect } from 'react';
import { API_BASE_URL, type SubtitleEntry } from './config';

export function useSubtitles(pollIntervalMs: number = 1000) {
    const [entries, setEntries] = useState<SubtitleEntry[]>([]);
    const [sessionActive, setSessionActive] = useState(false);
    const [sessionPaused, setSessionPaused] = useState(false);
    const [error, setError] = useState<Error | null>(null);

    useEffect(() => {
        let mounted = true;
        let sinceEntryId = 0;

        const fetchSubtitles = async () => {
            try {
                // To fetch partial updates efficiently, we specify the offset.
                const response = await fetch(`${API_BASE_URL}/session/entries?since_entry_id=${sinceEntryId}&limit=100`);
                if (!response.ok) {
                    throw new Error(`Subtitle fetch failed: ${response.status}`);
                }
                const data = await response.json();

                if (mounted) {
                    setSessionActive(Boolean(data.session_active));
                    setSessionPaused(Boolean(data.session_paused));

                    // If a new session started, the backend reset the entries index
                    if (data.index && data.index.first_entry_id === null && data.index.count === 0) {
                        setEntries([]);
                        sinceEntryId = 0;
                    } else if (data.entries && data.entries.length > 0) {
                        setEntries(prev => {
                            const newArray = [...prev];
                            for (const newEntry of data.entries) {
                                // Replace if exists (for partial updates), or append
                                const existingIndex = newArray.findIndex(e => e.entry_id === newEntry.entry_id);
                                if (existingIndex !== -1) {
                                    newArray[existingIndex] = newEntry;
                                } else {
                                    newArray.push(newEntry);
                                }
                            }
                            return newArray;
                        });
                        // update offset
                        sinceEntryId = data.entries[data.entries.length - 1].entry_id + 1;
                    }
                    setError(null);
                }
            } catch (err) {
                if (mounted) {
                    setError(err instanceof Error ? err : new Error(String(err)));
                }
            }
        };

        fetchSubtitles();
        const interval = setInterval(fetchSubtitles, pollIntervalMs);

        return () => {
            mounted = false;
            clearInterval(interval);
        };
    }, [pollIntervalMs]);

    return { entries, sessionActive, sessionPaused, error };
}
