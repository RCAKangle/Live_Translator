import React, { useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useSubtitles } from '../api/useSubtitles';
import { type SubtitleEntry } from '../api/config';

interface SubtitleOverlayProps {
    maxDisplay?: number;
}

export const SubtitleOverlay: React.FC<SubtitleOverlayProps> = ({ maxDisplay = 4 }) => {
    const { entries } = useSubtitles(500);
    const containerRef = useRef<HTMLDivElement>(null);

    // Get the most recent N items
    const displayEntries = entries.slice(-maxDisplay);

    useEffect(() => {
        // Automatically scroll to the bottom when new entries arrive
        if (containerRef.current) {
            containerRef.current.scrollTop = containerRef.current.scrollHeight;
        }
    }, [entries]);

    return (
        <div
            ref={containerRef}
            className="w-full max-w-4xl mx-auto flex flex-col gap-4 max-h-[60vh] overflow-y-auto pr-4 custom-scrollbar"
            style={{ scrollBehavior: 'smooth' }}
        >
            <AnimatePresence initial={false} mode="popLayout">
                {displayEntries.map((entry) => (
                    <SubtitleItem key={entry.entry_id} entry={entry} />
                ))}
            </AnimatePresence>
        </div>
    );
};

const SubtitleItem: React.FC<{ entry: SubtitleEntry }> = ({ entry }) => {
    const isTranslating = entry.status === 'translating' || entry.status === 'recognized' || entry.status === 'recognizing';
    const isRecognizing = entry.status === 'recognizing';
    const isError = entry.status === 'failed';

    return (
        <motion.div
            layout
            initial={{ opacity: 0, y: 20, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, scale: 0.9, filter: 'blur(10px)' }}
            transition={{ type: 'spring', stiffness: 300, damping: 30 }}
            className={`flex flex-col gap-2 p-5 rounded-3xl backdrop-blur-xl border border-white/10 shadow-xl
                ${isError ? 'bg-red-500/10 border-red-500/30' : 'bg-black/40'}
            `}
        >
            {/* Status indicator pill */}
            <div className="flex items-center gap-2">
                <motion.div
                    className={`h-2 w-2 rounded-full ${isRecognizing ? 'bg-yellow-400' : isTranslating ? 'bg-purple-400' : isError ? 'bg-red-500' : 'bg-brand-400'}`}
                    animate={{ opacity: isTranslating ? [0.4, 1, 0.4] : 1 }}
                    transition={{ duration: 1.5, repeat: isTranslating ? Infinity : 0, ease: "easeInOut" }}
                />
                <span className="text-[11px] uppercase tracking-wider font-semibold text-gray-500">
                    {entry.status}
                </span>
            </div>

            {/* Content grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Source Column */}
                <div className="text-gray-400 font-medium leading-relaxed">
                    {entry.source_text ? (
                        <span className={isRecognizing ? 'animate-pulse' : ''}>{entry.source_text}</span>
                    ) : (
                        <span className="text-gray-600 italic">Listening...</span>
                    )}
                </div>

                {/* target Column */}
                <div className="text-white text-lg font-bold leading-relaxed">
                    {isTranslating && !entry.translated_text ? (
                        // Shimmer effect placeholder
                        <div className="w-3/4 h-6 bg-white/10 rounded overflow-hidden relative">
                            <motion.div
                                className="absolute inset-0 bg-gradient-to-r from-transparent via-white/20 to-transparent skew-x-12"
                                initial={{ x: '-100%' }}
                                animate={{ x: '100%' }}
                                transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
                            />
                        </div>
                    ) : (
                        entry.translated_text
                    )}
                </div>
            </div>
        </motion.div>
    );
};
