import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Play, Square, Pause } from 'lucide-react';
import { useAudioStatus } from '../api/useAudioStatus';
import { useSubtitles } from '../api/useSubtitles';
import { useSettings } from '../api/useSettings';
import { executeCommand } from '../api/commands';
import { AudioVisualizer } from './AudioVisualizer';

export const ControlCenter: React.FC = () => {
    const { audioStatus } = useAudioStatus(500);
    const { sessionActive, sessionPaused } = useSubtitles(2000);
    const { settings, updateSettings } = useSettings(5000);
    const [commandPending, setCommandPending] = useState(false);
    const [commandError, setCommandError] = useState<string | null>(null);

    const runSessionCommand = async (
        actionName: string,
        command: 'start' | 'pause' | 'stop',
    ) => {
        if (commandPending) {
            return;
        }
        setCommandPending(true);
        setCommandError(null);
        try {
            await executeCommand(command);
        } catch (error) {
            const message = error instanceof Error ? error.message : String(error);
            setCommandError(`${actionName} failed: ${message}`);
            console.error(`[ControlCenter] ${actionName} failed`, error);
        } finally {
            setCommandPending(false);
        }
    };

    const handleToggleState = async () => {
        if (!sessionActive) {
            await runSessionCommand('start', 'start');
            return;
        }
        if (sessionPaused) {
            await runSessionCommand('resume', 'start');
            return;
        }
        await runSessionCommand('pause', 'pause');
    };

    const handleStop = async () => {
        await runSessionCommand('stop', 'stop');
    };

    const capturing = audioStatus?.capturing || false;
    const level = audioStatus?.activity_level || 0;

    return (
        <motion.div
            className="p-4 backdrop-blur-xl bg-white/5 border border-white/10 rounded-3xl shadow-2xl flex flex-col gap-3"
            initial={{ y: -50, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ type: 'spring', damping: 20, stiffness: 300 }}
        >
            <div className="flex items-center gap-6">
                {/* Visualizer Island */}
                <div className="flex items-center gap-3 bg-black/40 rounded-full pl-2 pr-4 py-1 border border-white/5">
                    <AudioVisualizer activityLevel={level} capturing={capturing} />
                    <span className="text-sm font-medium text-gray-300">
                        {capturing ? 'Listening' : 'Ready'}
                    </span>
                </div>

                {/* Control Buttons */}
                <div className="flex items-center justify-center gap-3 min-w-[80px]">
                    <motion.button
                        whileHover={{ scale: commandPending ? 1 : 1.05 }}
                        whileTap={{ scale: commandPending ? 1 : 0.95 }}
                        onClick={handleToggleState}
                        disabled={commandPending}
                        className={`p-3 rounded-full flex items-center justify-center transition-colors shadow-lg disabled:opacity-60 disabled:cursor-not-allowed ${!sessionActive
                            ? 'bg-brand-600 hover:bg-brand-500 shadow-brand-500/30'
                            : (sessionPaused ? 'bg-orange-500 hover:bg-orange-400 shadow-orange-500/30' : 'bg-yellow-500 hover:bg-yellow-400 shadow-yellow-500/30')
                            }`}
                    >
                        {!sessionActive || sessionPaused ? <Play size={20} className="text-white" fill="currentColor" /> : <Pause size={20} className="text-white" fill="currentColor" />}
                    </motion.button>

                    <AnimatePresence>
                        {sessionActive && (
                            <motion.button
                                whileHover={{ scale: commandPending ? 1 : 1.05 }}
                                whileTap={{ scale: commandPending ? 1 : 0.95 }}
                                onClick={handleStop}
                                disabled={commandPending}
                                className="p-3 bg-red-600 hover:bg-red-500 text-white rounded-full flex items-center justify-center shadow-lg shadow-red-500/30 transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
                                initial={{ scale: 0, opacity: 0 }}
                                animate={{ scale: 1, opacity: 1 }}
                                exit={{ scale: 0, opacity: 0 }}
                                transition={{ type: "spring" }}
                            >
                                <Square size={20} fill="currentColor" />
                            </motion.button>
                        )}
                    </AnimatePresence>
                </div>

                {/* Language Selector */}
                <div className="flex bg-white/5 border border-white/10 rounded-xl overflow-hidden text-sm font-medium text-gray-300 transition-colors focus-within:border-brand-500/50">
                    <select
                        className="bg-transparent text-gray-300 py-2 pl-3 pr-2 outline-none appearance-none cursor-pointer hover:bg-white/5"
                        value={settings?.source_language || 'auto'}
                        onChange={(e) => updateSettings({ source_language: e.target.value })}
                        disabled={sessionActive || commandPending}
                    >
                        <option value="auto" className="bg-gray-800">Auto</option>
                        <option value="zh" className="bg-gray-800">Chinese</option>
                        <option value="en" className="bg-gray-800">English</option>
                        <option value="ja" className="bg-gray-800">Japanese</option>
                        <option value="ko" className="bg-gray-800">Korean</option>
                    </select>
                    <div className="flex items-center justify-center px-1 text-gray-500">&rarr;</div>
                    <select
                        className="bg-transparent text-gray-300 py-2 pl-2 pr-3 outline-none appearance-none cursor-pointer hover:bg-white/5"
                        value={settings?.target_language || 'zh-CN'}
                        onChange={(e) => updateSettings({ target_language: e.target.value })}
                        disabled={sessionActive || commandPending}
                    >
                        <option value="zh-CN" className="bg-gray-800">Chinese</option>
                        <option value="en" className="bg-gray-800">English</option>
                        <option value="ja" className="bg-gray-800">Japanese</option>
                        <option value="ko" className="bg-gray-800">Korean</option>
                    </select>
                </div>
            </div>
            {commandPending && (
                <div className="text-[11px] text-gray-300 text-center">Applying command...</div>
            )}
            {commandError && (
                <div className="text-[11px] text-red-300 bg-red-500/20 border border-red-500/30 rounded-lg px-3 py-1">
                    {commandError}
                </div>
            )}
        </motion.div>
    );
};
