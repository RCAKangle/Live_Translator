import React from 'react';
import { motion } from 'framer-motion';

interface AudioVisualizerProps {
    activityLevel: number;
    capturing: boolean;
}

export const AudioVisualizer: React.FC<AudioVisualizerProps> = ({ activityLevel, capturing }) => {
    // map activity level (0-1) to an scale or height
    const scale = capturing ? 1 + activityLevel * 0.5 : 1;
    const opacity = capturing ? 0.8 + activityLevel * 0.2 : 0.3;

    return (
        <div className="relative flex items-center justify-center w-12 h-12">
            {capturing && (
                <motion.div
                    className="absolute w-8 h-8 rounded-full bg-brand-500 blur-xl"
                    animate={{ scale, opacity }}
                    transition={{ type: 'spring', damping: 10, stiffness: 200 }}
                />
            )}
            <div className={`relative w-4 h-4 rounded-full ${capturing ? 'bg-brand-500' : 'bg-gray-600'} shadow-lg`} />
        </div>
    );
};
