import { useState, type FormEvent } from 'react'
import { api, errorMessage } from '../api/client'
import { MODE_LABEL, type Channel, type Mode, type ResolvedChannel } from '../types'
import Dialog from './Dialog'

interface Props {
  channels: Channel[]
  currentMode: Mode
  onChanged: () => Promise<void>
  onClose: () => void
}

const other = (mode: Mode): Mode => (mode === 'learning' ? 'entertainment' : 'learning')

export default function ChannelManager({ channels, currentMode, onChanged, onClose }: Props) {
  const [input, setInput] = useState('')
  const [preview, setPreview] = useState<ResolvedChannel | null>(null)
  const [mode, setMode] = useState<Mode>(currentMode)
  const [busy, setBusy] = useState<string | null>(null)
  const [message, setMessage] = useState<{ text: string; error: boolean } | null>(null)

  async function run(label: string, action: () => Promise<string | void>) {
    setBusy(label)
    setMessage(null)
    try {
      const text = await action()
      if (text) setMessage({ text, error: false })
    } catch (error) {
      setMessage({ text: errorMessage(error), error: true })
    } finally {
      setBusy(null)
    }
  }

  function resolve(event: FormEvent) {
    event.preventDefault()
    setPreview(null)
    void run('resolve', async () => {
      setPreview(await api.resolveChannel(input.trim()))
    })
  }

  function add(channel: ResolvedChannel) {
    void run('add', async () => {
      const { sync } = await api.createChannel({ ...channel, mode })
      setPreview(null)
      setInput('')
      await onChanged()
      return sync.error
        ? `已新增「${channel.title}」，但影片抓取失敗（${sync.error}）。稍後按「同步最新影片」即可。`
        : `已新增「${channel.title}」，抓到 ${sync.new_videos} 支影片。`
    })
  }

  function change(channel: Channel, action: () => Promise<unknown>) {
    void run(channel.id, async () => {
      await action()
      await onChanged()
    })
  }

  return (
    <Dialog
      label="頻道管理"
      onClose={onClose}
      className="mr-0 ml-auto h-dvh max-h-dvh w-[min(28rem,100vw)] overflow-y-auto"
    >
      <div className="p-5">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold">頻道管理</h2>
          <button type="button" onClick={onClose} className="btn">
            關閉
          </button>
        </div>

        <form onSubmit={resolve} className="mt-4 flex gap-2">
          <input
            value={input}
            onChange={(e) => {
              setInput(e.target.value)
              setPreview(null)
            }}
            placeholder="頻道網址、@handle 或影片網址"
            aria-label="頻道網址、@handle 或影片網址"
            className="min-w-0 flex-1 rounded-lg border border-line px-3 py-1.5 text-sm"
          />
          <button type="submit" disabled={!input.trim() || busy !== null} className="btn-primary">
            {busy === 'resolve' ? '解析中…' : '解析'}
          </button>
        </form>

        {preview && (
          <div className="mt-3 rounded-xl border border-accent bg-accent-soft p-3">
            <p className="font-semibold">{preview.title}</p>
            <p className="text-xs break-all text-muted">{preview.handle ?? preview.channel_id}</p>
            <div className="mt-2 flex items-center gap-4 text-sm">
              {(Object.keys(MODE_LABEL) as Mode[]).map((value) => (
                <label key={value} className="flex items-center gap-1">
                  <input
                    type="radio"
                    name="mode"
                    checked={mode === value}
                    onChange={() => setMode(value)}
                  />
                  {MODE_LABEL[value]}
                </label>
              ))}
              <button
                type="button"
                disabled={busy !== null}
                onClick={() => add(preview)}
                className="btn-primary ml-auto"
              >
                {busy === 'add' ? '新增並抓取中…' : '新增'}
              </button>
            </div>
          </div>
        )}

        {message && (
          <p role="status" className={`mt-3 text-sm ${message.error ? 'text-red-700' : ''}`}>
            {message.text}
          </p>
        )}

        <h3 className="mt-6 text-sm font-semibold text-muted">追蹤中（{channels.length}）</h3>
        <ul className="mt-2 divide-y divide-line">
          {channels.map((channel) => (
            <li key={channel.id} className="py-3">
              <div className="flex items-baseline justify-between gap-2">
                <p className="min-w-0 truncate font-medium">{channel.title}</p>
                <span className="shrink-0 text-xs text-muted">{MODE_LABEL[channel.mode]}</span>
              </div>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={() =>
                    change(channel, () =>
                      api.updateChannel(channel.id, { mode: other(channel.mode) }),
                    )
                  }
                  className="btn"
                >
                  移到{MODE_LABEL[other(channel.mode)]}
                </button>
                <label className="flex items-center gap-1 text-sm">
                  <input
                    type="checkbox"
                    checked={channel.filter_shorts}
                    disabled={busy !== null}
                    onChange={(e) =>
                      change(channel, () =>
                        api.updateChannel(channel.id, { filter_shorts: e.target.checked }),
                      )
                    }
                  />
                  過濾 Shorts
                </label>
                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={() => {
                    if (confirm(`刪除「${channel.title}」？其影片、已看與收藏紀錄會一併刪除。`))
                      change(channel, () => api.deleteChannel(channel.id))
                  }}
                  className="btn ml-auto text-red-700"
                >
                  刪除
                </button>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </Dialog>
  )
}
