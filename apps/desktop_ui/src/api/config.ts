const API_BASE_OVERRIDE_QUERY_KEY = 'apiBaseUrl';
const API_BASE_OVERRIDE_STORAGE_KEY = 'live_translator.api_base_url';
const DEFAULT_PACKAGED_API_BASE_URL = 'http://127.0.0.1:18080/api';

function normalizeApiBaseUrl(rawValue: string | null): string | null {
    if (!rawValue) {
        return null;
    }
    const trimmed = rawValue.trim();
    if (!trimmed) {
        return null;
    }

    const stripped = trimmed.replace(/\/+$/, '');
    if (!stripped) {
        return null;
    }

    if (stripped.startsWith('/')) {
        return stripped;
    }

    try {
        const parsed = new URL(stripped);
        if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
            return null;
        }
        return `${parsed.origin}${parsed.pathname}`.replace(/\/+$/, '');
    } catch {
        return null;
    }
}

function resolveApiBaseOverride(): string | null {
    const fromQuery = normalizeApiBaseUrl(
        new URLSearchParams(window.location.search).get(API_BASE_OVERRIDE_QUERY_KEY),
    );
    if (fromQuery) {
        return fromQuery;
    }

    try {
        const fromStorage = normalizeApiBaseUrl(
            window.localStorage.getItem(API_BASE_OVERRIDE_STORAGE_KEY),
        );
        if (fromStorage) {
            return fromStorage;
        }
    } catch {
        // Ignore storage access errors and keep fallback behavior deterministic.
    }

    return null;
}

export function getApiBaseUrlOverride(): string | null {
    try {
        return normalizeApiBaseUrl(
            window.localStorage.getItem(API_BASE_OVERRIDE_STORAGE_KEY),
        );
    } catch {
        return null;
    }
}

export function setApiBaseUrlOverride(rawValue: string): string {
    const normalized = normalizeApiBaseUrl(rawValue);
    if (!normalized) {
        throw new Error('API Base URL must be a valid /api path or http(s) URL.');
    }
    window.localStorage.setItem(API_BASE_OVERRIDE_STORAGE_KEY, normalized);
    return normalized;
}

export function clearApiBaseUrlOverride(): void {
    try {
        window.localStorage.removeItem(API_BASE_OVERRIDE_STORAGE_KEY);
    } catch {
        // Ignore storage access failures to keep reset action safe.
    }
}

function resolveDefaultApiBaseUrl(): string {
    if (window.location.port === '5173') {
        return '/api';
    }
    return DEFAULT_PACKAGED_API_BASE_URL;
}

export const API_BASE_URL = resolveApiBaseOverride() ?? resolveDefaultApiBaseUrl();

export type ExecutionMode = 'api' | 'local';

export interface AppConfig {
    execution_mode: ExecutionMode;
    target_language: string;
}

export interface AudioStatus {
    source: string;
    sample_rate: number;
    channels: number;
    capturing: boolean;
    activity_level: number;
    peak_level: number;
    last_update_ms: number;
}

export interface SubtitleEntry {
    entry_id: number;
    session_id: string;
    source_text: string;
    translated_text: string;
    status: 'recognizing' | 'recognized' | 'translating' | 'translated' | 'failed';
    created_at_ms: number;
    source_language: string;
    e2e_latency_ms?: number;
}
