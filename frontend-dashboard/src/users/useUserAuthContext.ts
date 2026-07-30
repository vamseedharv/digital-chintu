import { useContext } from 'react'
import { UserAuthContext } from './UserAuthContext'

export function useUserAuthContext() {
  const context = useContext(UserAuthContext)
  if (!context) {
    throw new Error('useUserAuthContext must be used within a UserAuthProvider')
  }
  return context
}
