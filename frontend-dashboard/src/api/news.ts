import { apiGet } from './client'

export interface NewsStatusResponse {
  available: boolean
}

export interface NewsHeadlineResponse {
  title: string
  link: string
  published_at: string | null
  source: string | null
  summary: string | null
}

export interface NewsHeadlineListResponse {
  headlines: NewsHeadlineResponse[]
}

export function fetchNewsStatus(): Promise<NewsStatusResponse> {
  return apiGet<NewsStatusResponse>('/api/v1/news/status')
}

export function fetchNewsHeadlines(): Promise<NewsHeadlineListResponse> {
  return apiGet<NewsHeadlineListResponse>('/api/v1/news/headlines')
}
