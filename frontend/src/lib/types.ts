export type Label = 'positive' | 'negative' | 'neutral' | 'mixed'

export interface Stats {
  total: number; positive: number; negative: number; neutral: number; mixed: number
  percent: Record<Label, number>; ratio: number | null; average_rating: number | null
  rated: number; sample: number; external: number; latest: string | null
}

export interface ProductCard {
  id: number; name: string; brand: string; category: string; price: number | null; currency: string
  image_url: string; description: string; is_synthetic: boolean; stats: Stats; evidence: string; recent?: number
}

export interface Point { aspect: string; count: number; review_ids: number[] }
export interface AspectRow { aspect: string; positive: number; negative: number; neutral: number; mentions: number }
export interface Bucket { period: string; positive: number; negative: number; neutral: number; mixed: number; total: number }

export interface Product extends ProductCard {
  description: string; variants: string[]
  specs: { name: string; value: string; origin: string }[]
  sources: { url: string; domain: string; method: string }[]
  ratings: { rating: number; count: number }[]
  aspects: AspectRow[]; timeline: Bucket[]; undated: number; ticks: Label[]
  recent_positive: Brief[]; recent_negative: Brief[]
  complaint_topics: { terms: string[]; size: number }[]
  verdict: {
    evidence: string; review_count: number; summary: string; written_by: string; note: string; cited_ids: number[]
    complaints: { written_by: string; note: string; items: { theme: string; count: number; review_ids: number[] }[] } | null
    loved: Point[]; disliked: Point[]; consider: string[]; insufficient: string[]
  }
}

export interface Brief { id: number; body: string; date: string | null; rating: number | null; author: string; is_synthetic: boolean; source: string }

export interface Review {
  id: number; product_id: number; product_name?: string; author: string; rating: number | null
  body: string; pros: string; cons: string; date: string | null; source: string; source_name: string
  source_url: string; verification: string; status: string; helpful: number; is_synthetic: boolean; mine: boolean
  sentiment: { label: Label; score: number; confidence: number | null; model: string } | null
  aspects: { aspect: string; polarity: string; snippet: string }[]
  images: string[]
  ratings: { quality: number | null; value: number | null; packaging: number | null; performance: number | null }
  analysis?: {
    key_phrases: string[]; flags: string[]; mentions: string[]
    statements: { positive: string[]; negative: string[] }
    quality: { word_count: number; detail: string; aspects_covered: number; rating_matches_text: boolean }
  }
  received_at: string; flags?: string[]; reports?: string[]; product_image?: string; product_category?: string; moderator_note?: string
  product?: { id: number; name: string; category: string; image_url: string }
}

export interface User {
  id: number; name: string; email: string; role: 'admin' | 'customer'; avatar_url: string; created_at: string
  categories?: string[]; saved_ids?: number[]; notifications?: { id: number; message: string; read: boolean; at: string }[]
}
