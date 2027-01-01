import { MODE_LABEL, type Mode } from '../types'

interface Props {
  mode: Mode
  onChange: (mode: Mode) => void
}

export default function ModeSwitch({ mode, onChange }: Props) {
  return (
    <div role="group" aria-label="模式" className="flex rounded-full bg-accent-soft p-1">
      {(Object.keys(MODE_LABEL) as Mode[]).map((value) => (
        <button
          key={value}
          type="button"
          aria-pressed={mode === value}
          onClick={() => onChange(value)}
          className={`rounded-full px-4 py-1 text-sm font-semibold transition ${
            mode === value ? 'bg-accent text-white shadow' : 'text-muted hover:text-ink'
          }`}
        >
          {MODE_LABEL[value]}
        </button>
      ))}
    </div>
  )
}
