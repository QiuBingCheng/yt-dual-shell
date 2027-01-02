import type {
  Channel,
  ChannelSyncResult,
  Mode,
  ResolvedChannel,
  SyncStatus,
  Video,
  VideoPatch,
} from '../types'

async function request<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new Error('無法連線到後端')
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    const detail = typeof data?.detail === 'string' ? data.detail : null
    throw new Error(detail ?? `請求失敗（HTTP ${response.status}），請確認後端是否啟動`)
  }
  return (response.status === 204 ? undefined : await response.json()) as T
}

export interface VideoQuery {
  mode: Mode
  hideShorts: boolean
  hideWatched: boolean
  savedOnly: boolean
  limit: number
}

export const api = {
  listVideos: (q: VideoQuery) => {
    const params = new URLSearchParams({
      mode: q.mode,
      hide_shorts: String(q.hideShorts),
      saved_only: String(q.savedOnly),
      limit: String(q.limit),
    })
    if (q.hideWatched) params.set('watched', 'false')
    return request<Video[]>(`/videos?${params}`)
  },
  updateVideo: (id: string, patch: VideoPatch) =>
    request<Video>(`/videos/${id}`, 'PATCH', patch),

  listChannels: () => request<Channel[]>('/channels'),
  resolveChannel: (input: string) =>
    request<ResolvedChannel>('/channels/resolve', 'POST', { input }),
  createChannel: (data: ResolvedChannel & { mode: Mode }) =>
    request<{ channel: Channel; sync: ChannelSyncResult }>('/channels', 'POST', data),
  updateChannel: (id: string, patch: Partial<Pick<Channel, 'mode' | 'filter_shorts'>>) =>
    request<Channel>(`/channels/${id}`, 'PATCH', patch),
  deleteChannel: (id: string) => request<void>(`/channels/${id}`, 'DELETE'),

  startSync: () => request<SyncStatus>('/sync', 'POST'),
  syncStatus: () => request<SyncStatus>('/sync'),
}

export const errorMessage = (error: unknown) =>
  error instanceof Error ? error.message : String(error)
