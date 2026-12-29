// Mirrors movie-recommender-backend/app/schemas/user.py
import type { Genre } from './title'

export interface User {
  id: number
  email: string
  username: string
  is_admin: boolean
  created_at: string
}

export interface ProfileUpdate {
  email: string
  username: string
}

export interface UserCreate extends ProfileUpdate {
  password: string
}

export interface Token {
  access_token: string
  token_type: string
}

export interface Preferences {
  genres: Genre[]
}
