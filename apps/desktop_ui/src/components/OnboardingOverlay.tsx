import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useOnboarding } from '../api/useOnboarding';
import { clearApiBaseUrlOverride, getApiBaseUrlOverride, setApiBaseUrlOverride } from '../api/config';
import { Cloud, Cpu, ArrowRight, X } from 'lucide-react';

interface Props {
    isOpen?: boolean;
    onClose?: () => void;
}

export const OnboardingOverlay: React.FC<Props> = ({ isOpen, onClose }) => {
    const { status, error, setRuntimeMode, quickstartApi } = useOnboarding(1000);
    const [apiKey, setApiKey] = useState('');
    const [baseUrl, setBaseUrl] = useState('');
    const [backendApiBaseUrl, setBackendApiBaseUrl] = useState(getApiBaseUrlOverride() ?? '');
    const [backendApiBaseError, setBackendApiBaseError] = useState<string | null>(null);
    const [isSubmitting, setIsSubmitting] = useState(false);

    const isFallback = !status && !!error;
    const needsOnboarding = status?.needs_onboarding || isFallback || false;
    const shouldShow = isOpen || needsOnboarding;

    if (!shouldShow || (!status && !isFallback && !isOpen)) {
        return null; // hide overlay
    }

    const localModeReady = status?.local_mode?.ready || false;
    const showBackendApiConfig = Boolean(isOpen || isFallback);

    const handleSaveApi = async () => {
        setIsSubmitting(true);
        try {
            await quickstartApi(apiKey, baseUrl);
            // Optionally set runtime mode specifically if you want the API to force it
            await setRuntimeMode('api');
            if (onClose && !needsOnboarding) onClose();
        } catch (e) {
            console.error(e);
        } finally {
            setIsSubmitting(false);
        }
    };

    const handleUseLocal = async () => {
        try {
            await setRuntimeMode('local');
            if (onClose && !needsOnboarding) onClose();
        } catch (e) {
            console.error(e);
        }
    };

    const handleApplyBackendApiBase = () => {
        try {
            setBackendApiBaseError(null);
            setApiBaseUrlOverride(backendApiBaseUrl);
            window.location.reload();
        } catch (e) {
            const message = e instanceof Error ? e.message : String(e);
            setBackendApiBaseError(message);
        }
    };

    const handleResetBackendApiBase = () => {
        clearApiBaseUrlOverride();
        setBackendApiBaseUrl('');
        setBackendApiBaseError(null);
        window.location.reload();
    };

    return (
        <AnimatePresence>
            <motion.div
                className="fixed inset-0 z-[100] flex items-center justify-center bg-gray-950/90 backdrop-blur-2xl px-6"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0, filter: 'blur(10px)' }}
                transition={{ duration: 0.6, ease: "easeInOut" }}
            >
                {/* Decorative background glow */}
                <div className="absolute w-[600px] h-[600px] bg-brand-600/20 rounded-full blur-[100px] pointer-events-none mix-blend-screen" />

                <motion.div
                    className="relative w-full max-w-4xl flex flex-col items-center gap-12"
                    initial={{ y: 30, opacity: 0, scale: 0.95 }}
                    animate={{ y: 0, opacity: 1, scale: 1 }}
                    transition={{ type: "spring", damping: 30, stiffness: 200, delay: 0.2 }}
                >
                    <div className="text-center space-y-4 relative w-full">
                        {!needsOnboarding && (
                            <button
                                onClick={onClose}
                                className="absolute right-0 top-0 p-2 text-gray-500 hover:text-white transition-colors bg-white/5 rounded-full"
                            >
                                <X size={20} />
                            </button>
                        )}
                        <h1 className="text-5xl font-extrabold text-transparent bg-clip-text bg-gradient-to-r from-white to-gray-400">
                            {isFallback ? 'Connection Error' : 'Welcome to Live Translator'}
                        </h1>
                        <p className="text-xl text-gray-400 font-light">
                            {isFallback ? 'Cannot reach backend. Please configure API Base URL to reconnect, or ensure local engine is running.' : 'Choose your transcription & translation engine to begin.'}
                        </p>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-8 w-full">
                        {/* API Mode Card */}
                        <motion.div
                            className="group relative flex flex-col p-8 rounded-3xl bg-white/5 border border-white/10 hover:border-brand-500/50 transition-colors shadow-2xl overflow-hidden"
                            whileHover={{ y: -5 }}
                        >
                            <div className="absolute top-0 right-0 p-8 transform translate-x-1/4 -translate-y-1/4">
                                <Cloud className="w-32 h-32 text-brand-500/10 group-hover:text-brand-500/20 transition-colors" />
                            </div>
                            <div className="relative z-10 flex flex-col h-full gap-6">
                                <div>
                                    <div className="flex items-center gap-3 mb-2">
                                        <div className="p-3 rounded-2xl bg-brand-500/20 text-brand-400">
                                            <Cloud size={24} />
                                        </div>
                                        <h2 className="text-2xl font-bold text-white">API Mode</h2>
                                    </div>
                                    <p className="text-gray-400 text-sm leading-relaxed">
                                        Powered by OpenAI compatible endpoints. Ultra-fast, highly accurate, and consumes almost zero local resources. Recommended for most users.
                                    </p>
                                </div>

                                <div className="mt-auto flex flex-col gap-3">
                                    <div className="flex flex-col gap-2">
                                        <input
                                            type="text"
                                            value={baseUrl}
                                            onChange={(e) => setBaseUrl(e.target.value)}
                                            placeholder="Base URL (e.g. https://api.openai.com/v1)"
                                            className="w-full bg-black/40 border border-white/10 hover:border-white/30 focus:border-brand-500 focus:ring-1 focus:ring-brand-500 rounded-xl px-4 py-3 text-sm text-white placeholder-gray-600 outline-none transition-all shadow-inner"
                                        />
                                        <input
                                            type="password"
                                            value={apiKey}
                                            onChange={(e) => setApiKey(e.target.value)}
                                            placeholder="Paste your API Key here (sk-...)"
                                            className="w-full bg-black/40 border border-white/10 hover:border-white/30 focus:border-brand-500 focus:ring-1 focus:ring-brand-500 rounded-xl px-4 py-3 text-sm text-white placeholder-gray-600 outline-none transition-all shadow-inner"
                                        />
                                    </div>
                                    <button
                                        onClick={handleSaveApi}
                                        disabled={isSubmitting || !apiKey.trim()}
                                        className="w-full flex items-center justify-center gap-2 py-3 bg-brand-600 hover:bg-brand-500 disabled:opacity-50 disabled:cursor-not-allowed rounded-xl font-semibold text-white transition-colors shadow-lg shadow-brand-500/20 group-hover:shadow-brand-500/40"
                                    >
                                        Connect via API
                                        <ArrowRight size={18} />
                                    </button>
                                </div>
                            </div>
                        </motion.div>

                        {/* Local Mode Card */}
                        <motion.div
                            className="group relative flex flex-col p-8 rounded-3xl bg-white/5 border border-white/10 hover:border-emerald-500/50 transition-colors shadow-2xl overflow-hidden"
                            whileHover={{ y: -5 }}
                        >
                            <div className="absolute top-0 right-0 p-8 transform translate-x-1/4 -translate-y-1/4">
                                <Cpu className="w-32 h-32 text-emerald-500/10 group-hover:text-emerald-500/20 transition-colors" />
                            </div>
                            <div className="relative z-10 flex flex-col h-full gap-6">
                                <div>
                                    <div className="flex items-center gap-3 mb-2">
                                        <div className="p-3 rounded-2xl bg-emerald-500/20 text-emerald-400">
                                            <Cpu size={24} />
                                        </div>
                                        <h2 className="text-2xl font-bold text-white">Local Mode</h2>
                                    </div>
                                    <p className="text-gray-400 text-sm leading-relaxed">
                                        100% private. Runs entirely on your machine using Ollama. Requires a powerful GPU and slightly higher latency, but guarantees data sovereignty.
                                    </p>
                                </div>

                                <div className="mt-auto flex flex-col gap-3 pt-4 border-t border-white/5">
                                    <div className="flex items-center justify-between text-sm">
                                        <span className="text-gray-500">Ollama Status</span>
                                        {localModeReady ? (
                                            <span className="text-emerald-400 font-medium px-2 py-0.5 rounded bg-emerald-500/10">Detected</span>
                                        ) : (
                                            <span className="text-orange-400 font-medium px-2 py-0.5 rounded bg-orange-500/10">Not Detected</span>
                                        )}
                                    </div>
                                    <button
                                        onClick={handleUseLocal}
                                        className="w-full flex items-center justify-center gap-2 py-3 bg-white/10 hover:bg-white/20 rounded-xl font-semibold text-white transition-colors"
                                    >
                                        Use Local Models
                                    </button>
                                </div>
                            </div>
                        </motion.div>
                    </div>

                    {showBackendApiConfig && (
                        <div className="w-full rounded-2xl border border-white/10 bg-black/30 p-4 space-y-3">
                            <div>
                                <h3 className="text-sm font-semibold text-white">Desktop Backend API URL</h3>
                                <p className="text-xs text-gray-400 mt-1">
                                    Optional override for desktop connection endpoint. Example: http://127.0.0.1:18080/api
                                </p>
                            </div>
                            <div className="flex flex-col md:flex-row gap-2">
                                <input
                                    type="text"
                                    value={backendApiBaseUrl}
                                    onChange={(e) => setBackendApiBaseUrl(e.target.value)}
                                    placeholder="Leave empty to use default"
                                    className="flex-1 bg-black/40 border border-white/10 hover:border-white/30 focus:border-brand-500 focus:ring-1 focus:ring-brand-500 rounded-xl px-4 py-3 text-sm text-white placeholder-gray-600 outline-none transition-all"
                                />
                                <button
                                    onClick={handleApplyBackendApiBase}
                                    className="px-4 py-3 bg-brand-600 hover:bg-brand-500 text-white rounded-xl text-sm font-semibold transition-colors"
                                >
                                    Apply
                                </button>
                                <button
                                    onClick={handleResetBackendApiBase}
                                    className="px-4 py-3 bg-white/10 hover:bg-white/20 text-white rounded-xl text-sm font-semibold transition-colors"
                                >
                                    Reset
                                </button>
                            </div>
                            {backendApiBaseError && (
                                <div className="text-xs text-red-300 bg-red-500/20 border border-red-500/30 rounded-lg px-3 py-2">
                                    {backendApiBaseError}
                                </div>
                            )}
                        </div>
                    )}

                    <div className="text-gray-500 text-sm mt-4">
                        You can always change these settings later from the drawer menu.
                    </div>
                </motion.div>
            </motion.div>
        </AnimatePresence>
    );
};
