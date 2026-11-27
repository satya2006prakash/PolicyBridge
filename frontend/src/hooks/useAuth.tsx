import { createContext, useContext, useState, useEffect, type ReactNode } from 'react'
import { authApi } from '../services/api'
import type { User } from '../types'

interface AuthContextType {
  user: User | null
  token: string | null
  isAuthenticated: boolean
  isLoading: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => void
  refreshUser: () => Promise<void>
}

const AuthContext = createContext<AuthContextType | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [token, setToken] = useState<string | null>(localStorage.getItem('pb_token'))
  const [isLoading, setIsLoading] = useState<boolean>(() => !!localStorage.getItem('pb_token'))

  const refreshUser = async () => {
    const res = await authApi.me()
    setUser(res.data)
  }

  useEffect(() => {
    const storedToken = localStorage.getItem('pb_token')
    if (!storedToken) return

    authApi.me()
      .then((res) => {
        setUser(res.data)
        setToken(storedToken)
      })
      .catch(() => {
        localStorage.removeItem('pb_token')
        localStorage.removeItem('pb_user')
        setToken(null)
        setUser(null)
      })
      .finally(() => setIsLoading(false))
  }, [])

  const login = async (email: string, password: string) => {
    const res = await authApi.login(email, password)
    const { access_token } = res.data
    localStorage.setItem('pb_token', access_token)
    setToken(access_token)
    const meRes = await authApi.me()
    setUser(meRes.data)
  }

  const logout = () => {
    authApi.logout().catch(() => {})
    localStorage.removeItem('pb_token')
    localStorage.removeItem('pb_user')
    setToken(null)
    setUser(null)
    window.location.href = '/login'
  }

  return (
    <AuthContext.Provider value={{
      user,
      token,
      isAuthenticated: !!token && !!user,
      isLoading,
      login,
      logout,
      refreshUser,
    }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextType {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
