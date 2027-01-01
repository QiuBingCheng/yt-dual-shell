import type { Video, VideoPatch } from '../types'

interface Props {
  video: Video
  onPlay: (video: Video) => void
  onUpdate: (video: Video, patch: VideoPatch) => void
}

const dateFormat = new Intl.DateTimeFormat('zh-TW', { dateStyle: 'medium' })

export default function VideoCard({ video, onPlay, onUpdate }: Props) {
  return (
    <article className="flex flex-col overflow-hidden rounded-xl border border-line bg-surface">
      <button type="button" onClick={() => onPlay(video)} className="group text-left">
        <div className="relative aspect-video overflow-hidden bg-line">
          <img
            src={video.thumbnail_url}
            alt=""
            loading="lazy"
            className={`h-full w-full object-cover transition group-hover:scale-105 ${
              video.is_watched ? 'opacity-40' : ''
            }`}
          />
          <div className="absolute bottom-2 left-2 flex gap-1 text-xs font-medium text-white">
            {video.is_short && <span className="rounded bg-black/75 px-1.5 py-0.5">Shorts</span>}
            {video.is_watched && <span className="rounded bg-black/75 px-1.5 py-0.5">已看</span>}
          </div>
        </div>
        <h2 className="line-clamp-2 px-3 pt-3 font-semibold group-hover:text-accent">
          {video.title}
        </h2>
      </button>
      <div className="mt-auto px-3 pt-1 pb-3">
        <p className="truncate text-sm text-muted">
          {video.channel_title} · {dateFormat.format(new Date(video.published_at))}
        </p>
        <div className="mt-2 flex gap-2">
          <button
            type="button"
            aria-pressed={video.is_watched}
            onClick={() => onUpdate(video, { is_watched: !video.is_watched })}
            className={`btn ${video.is_watched ? 'btn-on' : ''}`}
          >
            {video.is_watched ? '✓ 已看' : '標記已看'}
          </button>
          <button
            type="button"
            aria-pressed={video.is_saved}
            onClick={() => onUpdate(video, { is_saved: !video.is_saved })}
            className={`btn ${video.is_saved ? 'btn-on' : ''}`}
          >
            {video.is_saved ? '★ 已收藏' : '☆ 收藏'}
          </button>
        </div>
      </div>
    </article>
  )
}
