import { useEffect, useRef, type ReactNode } from 'react'

interface Props {
  label: string
  className: string
  onClose: () => void
  children: ReactNode
}

/** 原生 <dialog>：內建焦點管理與 Esc 關閉；點背景也會關閉。 */
export default function Dialog({ label, className, onClose, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = ref.current!
    if (!dialog.open) dialog.showModal()
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = overflow
    }
  }, [])

  return (
    <dialog
      ref={ref}
      aria-label={label}
      className={`bg-surface text-ink backdrop:bg-black/70 ${className}`}
      onCancel={(e) => {
        e.preventDefault()
        onClose()
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      {children}
    </dialog>
  )
}
