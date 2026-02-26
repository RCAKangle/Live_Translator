import React, { useState } from 'react';
import { Minus, Square, X } from 'lucide-react';
import { getCurrentWindow } from '@tauri-apps/api/window';

export const TitleBar: React.FC = () => {
    const [actionError, setActionError] = useState<string | null>(null);

    const runWindowAction = async (
        actionName: string,
        action: () => Promise<void>,
    ) => {
        try {
            setActionError(null);
            await action();
        } catch (error) {
            const message = error instanceof Error ? error.message : String(error);
            setActionError(`${actionName} failed: ${message}`);
            console.error(`[TitleBar] ${actionName} failed`, error);
        }
    };

    const handleMinimize = () => {
        void runWindowAction('minimize', async () => {
            await getCurrentWindow().minimize();
        });
    };

    const handleMaximize = () => {
        void runWindowAction('toggle maximize', async () => {
            const win = getCurrentWindow();
            const maximized = await win.isMaximized();
            if (maximized) {
                await win.unmaximize();
            } else {
                await win.maximize();
            }
        });
    };

    const handleClose = () => {
        void runWindowAction('close', async () => {
            await getCurrentWindow().close();
        });
    };

    return (
        <div className="fixed top-0 left-0 right-0 z-[9999] bg-gray-950 border-b border-white/5 opacity-90 hover:opacity-100 transition-opacity">
            <div className="h-10 select-none flex justify-between items-center">
                <div data-tauri-drag-region className="flex items-center gap-2 h-full grow px-4 text-xs tracking-widest uppercase font-semibold text-white/50 cursor-move">
                    Live Translator
                </div>
                <div className="flex h-full shrink-0">
                    <button onClick={handleMinimize} className="h-full px-4 hover:bg-white/10 text-gray-400 transition-colors active:bg-white/20">
                        <Minus size={16} />
                    </button>
                    <button onClick={handleMaximize} className="h-full px-4 hover:bg-white/10 text-gray-400 transition-colors active:bg-white/20">
                        <Square size={13} />
                    </button>
                    <button onClick={handleClose} className="h-full px-4 hover:bg-red-500 hover:text-white text-gray-400 transition-colors active:bg-red-600">
                        <X size={16} />
                    </button>
                </div>
            </div>
            {actionError && (
                <div className="px-4 py-1 text-[11px] text-red-300 bg-red-500/20 border-t border-red-500/30">
                    {actionError}
                </div>
            )}
        </div>
    );
};
