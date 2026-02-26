import { useState } from 'react'
import { Settings } from 'lucide-react'
import './App.css'
import { ControlCenter } from './components/ControlCenter'
import { SubtitleOverlay } from './components/SubtitleOverlay'
import { OnboardingOverlay } from './components/OnboardingOverlay'
import { TitleBar } from './components/TitleBar'

function App() {
  const [showSettings, setShowSettings] = useState(false)

  return (
    <div className="min-h-screen relative overflow-hidden bg-gray-950 font-sans">
      <TitleBar />

      {/* Background glow placeholder */}
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[800px] h-[800px] bg-brand-500/10 rounded-full blur-[120px] mix-blend-screen pointer-events-none" />

      {/* Onboarding Wizard overlays everything if needed */}
      <OnboardingOverlay isOpen={showSettings} onClose={() => setShowSettings(false)} />

      {/* Absolute Header Area */}
      <div className="fixed top-12 left-0 right-0 z-50 flex justify-center">
        <ControlCenter />
      </div>

      <button
        onClick={() => setShowSettings(true)}
        className="fixed bottom-6 right-6 p-3 bg-white/5 hover:bg-white/10 rounded-full text-gray-500 hover:text-white transition-colors z-40 backdrop-blur-md"
      >
        <Settings size={20} />
      </button>

      {/* Main Content Area */}
      <div className="pt-32 pb-10 w-full h-full flex items-center justify-center pointer-events-none">
        <SubtitleOverlay />
      </div>
    </div>
  )
}

export default App



