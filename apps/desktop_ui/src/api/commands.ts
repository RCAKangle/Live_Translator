import { API_BASE_URL } from './config';

export async function executeCommand(command: 'start' | 'pause' | 'stop' | 'clear') {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10000);

    let response: Response;
    try {
        response = await fetch(`${API_BASE_URL}/session/${command}`, {
            method: 'POST',
            signal: controller.signal,
        });
    } catch (error) {
        if (error instanceof DOMException && error.name === 'AbortError') {
            throw new Error(`Failed to ${command} session: request timeout`);
        }
        const message = error instanceof Error ? error.message : String(error);
        throw new Error(`Failed to ${command} session: backend unreachable (${API_BASE_URL}) - ${message}`);
    } finally {
        clearTimeout(timeout);
    }

    if (!response.ok) {
        let detail = '';
        try {
            const payload = await response.json();
            const mapped = payload?.error?.user_message || payload?.error?.developer_message || payload?.error?.message;
            if (mapped) {
                detail = ` - ${String(mapped)}`;
            }
        } catch {
            // keep fallback when body is not JSON
        }
        throw new Error(`Failed to ${command} session: ${response.status} ${response.statusText}${detail}`);
    }
    return response.json();
}
