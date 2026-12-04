import { createContext, useContext, useState, type ReactNode } from 'react'
import { login, setSession, type User } from './api'

interface AuthState { user: User | null; signIn: (username: string, password: string) => Promise<void>; signOut: () => void }
const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  function signOut() { setSession(null); setUser(null) }
  async function signIn(username: string, password: string) {
    const result = await login(username, password)
    setSession(result.token, signOut)
    setUser(result.user)
  }
  return <AuthContext.Provider value={{ user, signIn, signOut }}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('AuthProvider is required')
  return context
}