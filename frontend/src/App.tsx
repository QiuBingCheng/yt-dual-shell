import { useCallback, useEffect, useRef, useState } from 'react'
import { api, errorMessage } from './api/client'
import ChannelManager from './components/ChannelManager'
import ModeSwitch from './components/ModeSwitch'
import VideoCard from './components/VideoCard'
import VideoPlayerModal from './components/VideoPlayerModal'
import {
  MODE_LABEL,
  type Channel,
  type Mode,
  type SyncStatus,
  type Video,
  type VideoPatch,
} from './types'

const PAGE_SIZE = 60
const MAX_LIMIT = 1000

const initialMode = (): Mode =>
  localStorage.getItem('mode') === 'entertainment' ? 'entertainment' : 'learning'

function summarize(status: SyncStatus) {
  if (status.total === 0) return '還沒有可同步的頻道。'
  let text = `同步完成，新增 ${status.new_videos} 支影片。`
  const failed = status.channels.filter((c) => c.error)
  if (failed.length)
    text += ` ${failed.length} 個頻道失敗：${failed.map((c) => `${c.title}（${c.error}）`).join('、')}`
  if (status.done < status.total) text += ` 同步中斷，只完成 ${status.done} / ${status.total} 個頻道。`
  return text
}

export default function App() {
  const [mode, setMode] = useState<Mode>(initialMode)
  // 各模式分開記憶：學習模式預設隱藏 Shorts
  const [hideShorts, setHideShorts] = useState({ learning: true, entertainment: false })
  const [hideWatched, setHideWatched] = useState(false)
  const [savedOnly, setSavedOnly] = useState(false)
  const [limit, setLimit] = useState(PAGE_SIZE)

  const [videos, setVideos] = useState<Video[]>([])
  const [channels, setChannels] = useState<Channel[]>([])
  const [playing, setPlaying] = useState<Video | null>(null)
  const [managing, setManaging] = useState(false)
  const [loading, setLoading] = useState(true)
  const [starting, setStarting] = useState(false)
  const [progress, setProgress] = useState<SyncStatus | null>(null)
  const syncing = starting || progress?.running === true
  const [notice, setNotice] = useState<string | null>(null)
  const latestRequest = useRef(0)

  const load = useCallback(async () => {
    const id = ++latestRequest.current
    try {
      const [nextVideos, nextChannels] = await Promise.all([
        api.listVideos({ mode, hideShorts: hideShorts[mode], hideWatched, savedOnly, limit }),
        api.listChannels(),
      ])
      // 快速切換模式時，丟棄過期的回應
      if (id !== latestRequest.current) return
      setVideos(nextVideos)
      setChannels(nextChannels)
    } catch (error) {
      if (id === latestRequest.current) setNotice(errorMessage(error))
    } finally {
      if (id === latestRequest.current) setLoading(false)
    }
  }, [mode, hideShorts, hideWatched, savedOnly, limit])

  // 同步或頻道操作完成時，要用「當下」的篩選條件重新讀取
  const loadRef = useRef(load)

  useEffect(() => {
    loadRef.current = load
    void load()
  }, [load])

  useEffect(() => {
    document.documentElement.dataset.mode = mode
    localStorage.setItem('mode', mode)
  }, [mode])

  const reload = useCallback(() => loadRef.current(), [])

  function changeMode(next: Mode) {
    if (next === mode) return
    setMode(next)
    setLimit(PAGE_SIZE)
    setVideos([])
    setLoading(true)
    setNotice(null)
  }

  // 重新整理頁面時，接回仍在進行的同步
  useEffect(() => {
    api
      .syncStatus()
      .then((status) => status.running && setProgress(status))
      .catch(() => {}) // 後端未啟動的錯誤由 load() 顯示
  }, [])

  // 同步進行中每秒查一次進度；每完成一個頻道就更新列表
  useEffect(() => {
    if (!progress?.running) return
    let cancelled = false
    const timer = setTimeout(async () => {
      try {
        const next = await api.syncStatus()
        if (cancelled) return
        // total 變成 0 代表後端重啟過，進度已遺失
        if (!next.running && next.total === 0) {
          setProgress(null)
          setNotice('後端已重新啟動，同步中斷。請再按一次同步。')
          return
        }
        setProgress(next)
        if (next.done !== progress.done) void reload()
        if (!next.running) setNotice(summarize(next))
      } catch (error) {
        if (cancelled) return
        setNotice(errorMessage(error))
        setProgress({ ...progress }) // 稍後重試
      }
    }, 1000)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [progress, reload])

  async function sync() {
    setStarting(true)
    setNotice(null)
    try {
      const status = await api.startSync()
      setProgress(status)
      if (!status.running) setNotice(summarize(status))
    } catch (error) {
      setNotice(errorMessage(error))
    } finally {
      setStarting(false)
    }
  }

  async function updateVideo(video: Video, patch: VideoPatch) {
    try {
      const updated = await api.updateVideo(video.id, patch)
      setVideos((list) => list.map((v) => (v.id === updated.id ? updated : v)))
      setPlaying((current) => (current?.id === updated.id ? updated : current))
    } catch (error) {
      setNotice(errorMessage(error))
    }
  }

  const visible = videos.filter(
    (v) => !(hideWatched && v.is_watched) && !(savedOnly && !v.is_saved),
  )
  const modeChannels = channels.filter((c) => c.mode === mode)

  const toggles = [
    { label: '隱藏已看', on: hideWatched, toggle: () => setHideWatched((v) => !v) },
    { label: '僅看收藏', on: savedOnly, toggle: () => setSavedOnly((v) => !v) },
    {
      label: '隱藏 Shorts',
      on: hideShorts[mode],
      toggle: () => setHideShorts((v) => ({ ...v, [mode]: !v[mode] })),
    },
  ]

  return (
    <div className="min-h-dvh">
      <header className="sticky top-0 z-10 border-b border-line bg-surface">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-3 px-4 py-3">
          <h1 className="text-lg font-bold text-accent">YT Dual Shell</h1>
          <ModeSwitch mode={mode} onChange={changeMode} />
          <div className="ml-auto flex gap-2">
            <button type="button" onClick={sync} disabled={syncing} className="btn-primary">
              {!syncing
                ? '同步最新影片'
                : progress?.running
                  ? `同步中 ${progress.done} / ${progress.total}`
                  : '同步中…'}
            </button>
            <button type="button" onClick={() => setManaging(true)} className="btn">
              頻道管理
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-4">
        <div className="flex flex-wrap items-center gap-2">
          {toggles.map(({ label, on, toggle }) => (
            <button
              key={label}
              type="button"
              role="switch"
              aria-checked={on}
              onClick={toggle}
              className={`btn ${on ? 'btn-on' : ''}`}
            >
              {on ? '✓ ' : ''}
              {label}
            </button>
          ))}
          <span className="ml-auto text-sm text-muted">
            {MODE_LABEL[mode]}模式 · {modeChannels.length} 個頻道
          </span>
        </div>

        {progress?.running && (
          <div className="mt-3 rounded-lg border border-line bg-surface p-3 text-sm">
            <p role="status">
              已完成 {progress.done} / {progress.total} 個頻道
              {progress.current && `，正在抓「${progress.current}」`}
            </p>
            <progress
              value={progress.done}
              max={progress.total}
              aria-label="同步進度"
              className="mt-2 h-2 w-full accent-accent"
            />
          </div>
        )}

        {notice && (
          <div role="status" className="mt-3 flex items-start gap-3 rounded-lg bg-accent-soft p-3 text-sm">
            <p className="flex-1">{notice}</p>
            <button type="button" onClick={() => setNotice(null)} aria-label="關閉訊息">
              ✕
            </button>
          </div>
        )}

        {visible.length > 0 ? (
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {visible.map((video) => (
              <VideoCard key={video.id} video={video} onPlay={setPlaying} onUpdate={updateVideo} />
            ))}
          </div>
        ) : (
          <p className="py-24 text-center text-muted">
            {loading
              ? '載入中…'
              : modeChannels.length === 0
                ? '這個模式還沒有頻道，請從「頻道管理」新增。'
                : '沒有符合條件的影片。'}
          </p>
        )}

        {videos.length === limit && limit < MAX_LIMIT && (
          <div className="mt-6 text-center">
            <button
              type="button"
              onClick={() => setLimit((n) => Math.min(n + PAGE_SIZE, MAX_LIMIT))}
              className="btn"
            >
              載入更多
            </button>
          </div>
        )}
      </main>

      {playing && (
        <VideoPlayerModal video={playing} onClose={() => setPlaying(null)} onUpdate={updateVideo} />
      )}
      {managing && (
        <ChannelManager
          channels={channels}
          currentMode={mode}
          onChanged={reload}
          onClose={() => setManaging(false)}
        />
      )}
    </div>
  )
}
