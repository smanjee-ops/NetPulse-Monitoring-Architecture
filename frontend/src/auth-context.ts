import { createContext, useContext } from 'react'
import { type User } from './api'

interface AuthState { user: User | null; signIn: (username: string, password: string) => Promise<void>; signOut: () => void }
export const AuthContext = createContext<AuthState | null>(null)

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('AuthProvider is required')
  return context
}