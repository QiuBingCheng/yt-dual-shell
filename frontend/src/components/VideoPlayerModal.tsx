import type { Video, VideoPatch } from '../types'
import Dialog from './Dialog'

interface Props {
  video: Video
  onClose: () => void
  onUpdate: (video: Video, patch: VideoPatch) => void
}

export default function VideoPlayerModal({ video, onClose, onUpdate }: Props) {
  return (
    <Dialog
      label={video.title}
      onClose={onClose}
      className="m-auto w-[min(64rem,95vw)] overflow-hidden rounded-xl"
    >
      <iframe
        className="aspect-video w-full bg-black"
        src={`https://www.youtube-nocookie.com/embed/${encodeURIComponent(video.id)}?rel=0&autoplay=1`}
        title={video.title}
        // 不給 allow-popups / allow-top-navigation：播放器內的連結無法帶使用者回到 YouTube
        sandbox="allow-scripts allow-same-origin allow-presentation"
        allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
        // YouTube 嵌入播放器需要 Referer，否則會出現「錯誤 153」
        referrerPolicy="strict-origin-when-cross-origin"
        allowFullScreen
      />
      <div className="p-4">
        <h2 className="font-semibold">{video.title}</h2>
        <p className="text-sm text-muted">{video.channel_title}</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => onUpdate(video, { is_watched: !video.is_watched })}
            className={video.is_watched ? 'btn btn-on' : 'btn-primary'}
          >
            {video.is_watched ? '✓ 已看（點擊取消）' : '標記為已看'}
          </button>
          <button
            type="button"
            onClick={() => onUpdate(video, { is_saved: !video.is_saved })}
            className={`btn ${video.is_saved ? 'btn-on' : ''}`}
          >
            {video.is_saved ? '★ 已收藏' : '收藏／稍後觀看'}
          </button>
          <button type="button" onClick={onClose} className="btn ml-auto">
            關閉
          </button>
        </div>
      </div>
    </Dialog>
  )
}
