import { useState, type ReactNode } from 'react'
import { login, setSession, type User } from './api'
import { AuthContext } from './auth-context'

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