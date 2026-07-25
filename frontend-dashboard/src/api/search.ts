import { apiGet, apiPost } from './client'

export interface SearchStatusResponse {
  available: boolean
}

export interface SearchResultItem {
  title: string
  url: string
  snippet: string
}

export interface SearchResponse {
  query: string
  results: SearchResultItem[]
}

export function fetchSearchStatus(): Promise<SearchStatusResponse> {
  return apiGet<SearchStatusResponse>('/api/v1/search/status')
}

export function runSearch(query: string): Promise<SearchResponse> {
  return apiPost<SearchResponse>('/api/v1/search', { query })
}
