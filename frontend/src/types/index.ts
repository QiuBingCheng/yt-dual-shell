export type Mode = 'learning' | 'entertainment'

export const MODE_LABEL: Record<Mode, string> = {
  learning: '學習',
  entertainment: '娛樂',
}

export interface ResolvedChannel {
  channel_id: string
  title: string
  handle: string | null
}

export interface Channel {
  id: string
  title: string
  handle: string | null
  mode: Mode
  filter_shorts: boolean
  last_synced_at: string | null
  created_at: string
}

export interface Video {
  id: string
  channel_id: string
  channel_title: string
  title: string
  thumbnail_url: string
  published_at: string
  is_short: boolean
  is_watched: boolean
  is_saved: boolean
}

export type VideoPatch = Partial<Pick<Video, 'is_watched' | 'is_saved'>>

export interface ChannelSyncResult {
  channel_id: string
  title: string
  new_videos: number
  error: string | null
}

export interface SyncStatus {
  running: boolean
  total: number
  done: number
  current: string | null
  new_videos: number
  channels: ChannelSyncResult[]
}
