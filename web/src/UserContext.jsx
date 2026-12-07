import { createContext, useContext, useEffect, useState } from 'react'
import { useAuth0 } from '@auth0/auth0-react'
import { requestProfile } from './api/profile.js'

const UserContext = createContext(null)

export function useCurrentUser() {
  return useContext(UserContext)
}

export function UserProvider({ children }) {
  const { isAuthenticated, user } = useAuth0()
  const subject = isAuthenticated ? user?.sub : null
  return (
    <UserSession key={subject} subject={subject}>
      {children}
    </UserSession>
  )
}

function UserSession({ subject, children }) {
  const { getAccessTokenSilently } = useAuth0()
  const [user, setUser] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!subject) return
    const controller = new AbortController()
    const { signal } = controller
    async function load() {
      try {
        const token = await getAccessTokenSilently()
        if (signal.aborted) return
        const profile = await requestProfile(token, { signal })
        if (!signal.aborted) setUser(profile)
      } catch {
        if (!signal.aborted) setError('Could not load your profile. Refresh to try again.')
      }
    }
    load()
    return () => controller.abort()
  }, [subject, getAccessTokenSilently])

  const isLoading = Boolean(subject && !user && !error)
  const isAdmin = user?.role === 'admin'
  return (
    <UserContext.Provider value={{ user, setUser, isAdmin, isLoading, error }}>
      {children}
    </UserContext.Provider>
  )
}
