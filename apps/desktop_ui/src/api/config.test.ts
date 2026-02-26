import { describe, it, expect, beforeEach, vi } from 'vitest';

const STORAGE_KEY = 'live_translator.api_base_url';

/** In-memory localStorage mock. */
function createLocalStorageMock() {
    const store: Record<string, string> = {};
    return {
        getItem: vi.fn((key: string) => store[key] ?? null),
        setItem: vi.fn((key: string, value: string) => { store[key] = value; }),
        removeItem: vi.fn((key: string) => { delete store[key]; }),
        clear: vi.fn(() => { for (const k of Object.keys(store)) delete store[k]; }),
        get length() { return Object.keys(store).length; },
        key: vi.fn((i: number) => Object.keys(store)[i] ?? null),
    };
}

/** Helper: dynamically import config.ts with a fresh module so module-level
 *  code re-runs against the current mock state. */
async function importConfig() {
    // Bust the module cache so the top-level `API_BASE_URL` re-evaluates.
    const mod = await import('./config.ts?t=' + Date.now());
    return mod;
}

describe('API Base URL Override', () => {
    let storageMock: ReturnType<typeof createLocalStorageMock>;

    beforeEach(() => {
        storageMock = createLocalStorageMock();
        vi.stubGlobal('localStorage', storageMock);
        // Provide a default location so module-level code doesn't crash.
        vi.stubGlobal('location', { port: '5173', search: '', href: 'http://localhost:5173/' });
    });

    describe('setApiBaseUrlOverride', () => {
        it('accepts valid http URL and normalizes trailing slash', async () => {
            const { setApiBaseUrlOverride } = await importConfig();
            const result = setApiBaseUrlOverride('http://127.0.0.1:18080/api/');
            expect(result).toBe('http://127.0.0.1:18080/api');
        });

        it('accepts valid https URL', async () => {
            const { setApiBaseUrlOverride } = await importConfig();
            const result = setApiBaseUrlOverride('https://example.com/api');
            expect(result).toBe('https://example.com/api');
        });

        it('accepts relative /api path', async () => {
            const { setApiBaseUrlOverride } = await importConfig();
            const result = setApiBaseUrlOverride('/api');
            expect(result).toBe('/api');
        });

        it('strips multiple trailing slashes', async () => {
            const { setApiBaseUrlOverride } = await importConfig();
            const result = setApiBaseUrlOverride('http://localhost:8080///');
            expect(result).toBe('http://localhost:8080');
        });

        it('throws on empty string', async () => {
            const { setApiBaseUrlOverride } = await importConfig();
            expect(() => setApiBaseUrlOverride('')).toThrow();
        });

        it('throws on whitespace-only string', async () => {
            const { setApiBaseUrlOverride } = await importConfig();
            expect(() => setApiBaseUrlOverride('   ')).toThrow();
        });

        it('throws on invalid protocol (ftp)', async () => {
            const { setApiBaseUrlOverride } = await importConfig();
            expect(() => setApiBaseUrlOverride('ftp://example.com')).toThrow();
        });

        it('throws on random non-URL string', async () => {
            const { setApiBaseUrlOverride } = await importConfig();
            expect(() => setApiBaseUrlOverride('not a url')).toThrow();
        });

        it('persists value to localStorage', async () => {
            const { setApiBaseUrlOverride } = await importConfig();
            setApiBaseUrlOverride('http://10.0.0.1:18080/api');
            expect(storageMock.setItem).toHaveBeenCalledWith(STORAGE_KEY, 'http://10.0.0.1:18080/api');
        });
    });

    describe('getApiBaseUrlOverride', () => {
        it('returns null when nothing is stored', async () => {
            const { getApiBaseUrlOverride } = await importConfig();
            expect(getApiBaseUrlOverride()).toBeNull();
        });

        it('returns normalized value from localStorage', async () => {
            storageMock.setItem(STORAGE_KEY, 'http://host:9090/api/');
            const { getApiBaseUrlOverride } = await importConfig();
            expect(getApiBaseUrlOverride()).toBe('http://host:9090/api');
        });

        it('returns null for invalid stored value', async () => {
            storageMock.setItem(STORAGE_KEY, 'ftp://bad');
            const { getApiBaseUrlOverride } = await importConfig();
            expect(getApiBaseUrlOverride()).toBeNull();
        });
    });

    describe('clearApiBaseUrlOverride', () => {
        it('removes stored override', async () => {
            const { setApiBaseUrlOverride, clearApiBaseUrlOverride, getApiBaseUrlOverride } = await importConfig();
            setApiBaseUrlOverride('http://localhost:18080/api');
            clearApiBaseUrlOverride();
            expect(getApiBaseUrlOverride()).toBeNull();
        });

        it('does not throw when nothing is stored', async () => {
            const { clearApiBaseUrlOverride } = await importConfig();
            expect(() => clearApiBaseUrlOverride()).not.toThrow();
        });
    });
});
